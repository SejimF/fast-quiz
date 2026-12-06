from datetime import datetime, timedelta
from decimal import Decimal
from typing import Annotated
from uuid import UUID

from fastapi import Depends
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core import db
from app.core.cache import invalidate_after_commit
from app.core.cache_keys import round_check
from app.core.errors import AppError
from app.modules.game.checker import check_answer
from app.modules.game.models import Answer, RoomRound
from app.modules.game.repository import GameRepository
from app.modules.game.schemas import AcceptedAnswer, AnswerInput, QuestionSnapshot, RoundCheck
from app.modules.game.scoring import score_answer
from app.modules.game.snapshots import ORDER, PLAN, snapshot_questions
from app.modules.game.views import results, review, standings
from app.modules.questions.models import Question
from app.modules.realtime.service import personal_channel
from app.modules.rooms.models import Room
from app.modules.rooms.schemas import RoomSettings
from app.modules.rooms.service import Rooms, RoomsService
from app.modules.rooms.status import RoomStatus, require_transition

GRACE = timedelta(milliseconds=300)
REVIEW_TIME = timedelta(seconds=5)
PRESENCE_INTERVAL = timedelta(seconds=1)


def round_closed() -> AppError:
    return AppError("ROUND_CLOSED", "The round is closed", status_code=409)


class GameService:
    def __init__(self, rooms: RoomsService) -> None:
        self.rooms = rooms
        self.session: AsyncSession = rooms.session
        self.repo = GameRepository(self.session)
        self.clock = rooms.clock

    async def submit(
        self,
        room_id: UUID,
        index: int,
        user_id: UUID,
        data: AnswerInput,
    ) -> AcceptedAnswer:
        received_at = self.clock.now()
        room = await self.rooms.require_room(room_id, lock=True)
        player = await self.rooms.repo.player(room_id, user_id)
        if player is None or player.left_at is not None:
            raise AppError("FORBIDDEN", "Active room membership required", status_code=403)
        round_ = await self.repo.round(room_id, index, lock=True, include_snapshot=False)
        if round_ is None:
            raise round_closed()
        if await self.repo.answer(round_.id, user_id) is not None:
            raise AppError("ALREADY_ANSWERED", "Answer already accepted", status_code=409)
        if (
            room.status != RoomStatus.IN_PROGRESS
            or room.current_round_index != index
            or round_.ended_at is not None
            or received_at > round_.deadline_at + GRACE
        ):
            raise round_closed()

        async def load_snapshot() -> RoundCheck:
            await self.session.refresh(round_, ["question_snapshot"])
            return RoundCheck(
                snapshot=QuestionSnapshot.model_validate(round_.question_snapshot),
                deadline_at=round_.deadline_at,
            )

        check = await self.rooms.cache.get_or_load(
            round_check(round_.id),
            snapshot_ttl(round_, received_at),
            load_snapshot,
            RoundCheck,
        )
        snapshot = check.snapshot
        ratio = check_answer(snapshot, data)
        elapsed = max(0, (received_at - round_.started_at) // timedelta(milliseconds=1))
        answer = Answer(
            round_id=round_.id,
            room_id=room_id,
            user_id=user_id,
            selected_option_ids=list(dict.fromkeys(data.option_ids)) if data.option_ids else None,
            text_answer=data.text,
            is_correct=ratio == 1,
            partial_ratio=Decimal(ratio.numerator) / Decimal(ratio.denominator),
            score=score_answer(snapshot.points, snapshot.time_limit_sec * 1000, elapsed, ratio),
            response_time_ms=elapsed,
            answered_at=received_at,
        )
        self.session.add(answer)
        await self.session.flush()

        accepted = AcceptedAnswer(round_index=index, response_time_ms=elapsed)
        self._personal(user_id, "answer.accepted", accepted.model_dump(mode="json"))
        answers = await self.repo.round_answers(round_.id)
        active = {
            entry.user_id for entry in await self.repo.players(room_id) if entry.left_at is None
        }
        answered = {entry.user_id for entry in answers}
        self.rooms.event(
            room,
            "round.progress",
            {
                "answered_count": len(answered & active),
                "total": len(active),
            },
        )
        await self._close_if_ready(room, round_, active, answered, responding=user_id)
        await db.commit(self.session)
        return accepted

    async def _close_if_ready(
        self,
        room: Room,
        round_: RoomRound,
        active: set[UUID],
        answered: set[UUID],
        *,
        responding: UUID | None = None,
    ) -> None:
        now = self.clock.now()
        deadline = round_.deadline_at + GRACE + timedelta(microseconds=1)
        if now >= deadline:
            await self._close(room, round_)
            return
        online = await self.rooms.realtime.online_users(f"room:{room.id}")
        required = active if online is None else {item for item in active if str(item) in online}
        if responding is not None:
            required.add(responding)
        if required and required <= answered:
            await self._close(room, round_)
        else:
            room.next_action_at = min(deadline, now + PRESENCE_INTERVAL)

    async def tick(self) -> bool:
        room = await self.repo.due_room(self.clock.now())
        if room is None:
            return False
        if room.status == RoomStatus.COUNTDOWN:
            await self._open(room, 0)
        elif room.current_round_index is not None:
            round_ = await self.repo.round(room.id, room.current_round_index, lock=True)
            if round_ is None:
                self.rooms.cancel_room(room, "round_missing")
            elif round_.ended_at is None:
                if self.clock.now() > round_.deadline_at + GRACE:
                    await self._close(room, round_)
                else:
                    active = {
                        entry.user_id
                        for entry in await self.repo.players(room.id)
                        if entry.left_at is None
                    }
                    answered = {entry.user_id for entry in await self.repo.round_answers(round_.id)}
                    await self._close_if_ready(room, round_, active, answered)
            else:
                await self._open(room, round_.index + 1)
        else:
            self.rooms.cancel_room(room, "round_missing")
        await db.commit(self.session)
        return True

    async def _open(self, room: Room, index: int) -> None:
        plan = PLAN.validate_python(room.settings.get("question_plan", []))
        if not plan:
            # Rooms that entered countdown before the migration contain only their question IDs.
            settings = RoomSettings.model_validate(room.settings)
            plan = await snapshot_questions(
                self.session,
                ORDER.validate_python(room.settings.get("question_ids", [])),
                settings.default_time_limit_sec,
                shuffle_options=settings.shuffle_options,
            )
            room.settings = {
                **room.settings,
                "question_ids": [str(item.id) for item in plan],
                "question_plan": PLAN.dump_python(plan, mode="json"),
            }
        if index >= len(plan):
            self.rooms.cancel_room(room, "questions_unavailable")
            return

        snapshot = plan[index]
        # Hold a key-share lock until the round's foreign key is committed.
        question_id = await self.session.scalar(
            select(Question.id)
            .where(Question.id == snapshot.id)
            .with_for_update(
                read=True,
                key_share=True,
            )
        )
        now = self.clock.now()
        if index == 0:
            require_transition(room.status, RoomStatus.IN_PROGRESS)
            room.status = RoomStatus.IN_PROGRESS
            room.started_at = now
        round_ = RoomRound(
            room_id=room.id,
            index=index,
            question_id=question_id,
            question_snapshot=snapshot.model_dump(mode="json"),
            started_at=now,
            deadline_at=now + timedelta(seconds=snapshot.time_limit_sec),
        )
        self.session.add(round_)
        await self.session.flush()
        room.current_round_index = index

        async def cache_snapshot() -> None:
            await self.rooms.cache.set_many(
                {
                    round_check(round_.id): RoundCheck(
                        snapshot=snapshot, deadline_at=round_.deadline_at
                    )
                },
                snapshot_ttl(round_, now),
            )

        db.on_commit(self.session, cache_snapshot)
        room.next_action_at = round_.deadline_at + GRACE + timedelta(microseconds=1)
        self.rooms.event(
            room,
            "round.started",
            {
                "index": index,
                "total": len(plan),
                "question": snapshot.public().model_dump(mode="json"),
                "started_at": now.isoformat(),
                "deadline_at": round_.deadline_at.isoformat(),
            },
        )

    async def _close(self, room: Room, round_: RoomRound) -> None:
        await self.session.refresh(round_, ["question_snapshot"])
        now = self.clock.now()
        round_.ended_at = now
        order = ORDER.validate_python(room.settings.get("question_ids", []))
        last = round_.index + 1 >= len(order)
        room.next_action_at = None if last else now + REVIEW_TIME
        payload = review(room, round_).model_dump(mode="json", exclude={"next_at"})
        self.rooms.event(room, "round.ended", {"index": round_.index, **payload})

        players = await self.repo.participants(room)
        ranking = standings(players, await self.repo.room_answers(room.id, round_.index))
        by_player = {player.user_id: player for player in players}
        for entry, result in results(ranking, await self.repo.round_answers(round_.id)):
            self._personal(entry.user_id, "round.my_result", result.model_dump(mode="json"))
            if last:
                player = by_player[entry.user_id]
                player.final_rank = result.rank
                player.final_score = result.total_score
        if last:
            require_transition(room.status, RoomStatus.FINISHED)
            room.status = RoomStatus.FINISHED
            room.finished_at = now
            invalidate_after_commit(
                self.session,
                self.rooms.cache,
                *(round_check(round_id) for round_id in await self.repo.round_ids(room.id)),
            )
            self.rooms.event(room, "game.finished", {"room_id": str(room.id)})

    def _personal(self, user_id: UUID, event: str, data: dict[str, object]) -> None:
        self.rooms.realtime.publish_after_commit(
            self.session, personal_channel(user_id), event, data
        )


def snapshot_ttl(round_: RoomRound, now: datetime) -> int:
    return max(1, int((round_.deadline_at - now).total_seconds()) + 600)


def get_game(rooms: Rooms) -> GameService:
    return GameService(rooms)


Game = Annotated[GameService, Depends(get_game)]
