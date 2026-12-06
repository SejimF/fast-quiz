import { useMutation, useQueryClient } from '@tanstack/react-query'
import { useEffect, useState } from 'react'

import { ApiError } from '../../api/client'
import { submitAnswer, type CurrentRound, type RoomState } from '../../api/rooms'
import { Button } from '../../components/ui/button'
import { useServerClock } from '../../realtime/useServerClock'

export function GameRound({
  room, round, active,
}: { room: RoomState; round: CurrentRound; active: boolean }) {
  const { remainingMs } = useServerClock()
  const [remaining, setRemaining] = useState(() => remainingMs(round.deadline_at))
  const [options, setOptions] = useState<string[]>([])
  const [text, setText] = useState('')
  const queryClient = useQueryClient()
  const deadline = round.review?.next_at ?? round.deadline_at
  const send = useMutation({
    mutationFn: () => submitAnswer(
      room.id, round.index, round.question.type === 'text' ? { text } : { option_ids: options },
    ),
    onSettled: () => queryClient.invalidateQueries({ queryKey: ['room', room.id] }),
  })

  useEffect(() => {
    function refresh() {
      setRemaining(remainingMs(deadline))
    }
    const timer = window.setInterval(refresh, 100)
    return () => {
      window.clearInterval(timer)
    }
  }, [deadline, remainingMs])

  const accepted = send.data ?? room.my_answer
  const answered = Boolean(accepted) ||
    (send.error instanceof ApiError && send.error.code === 'ALREADY_ANSWERED')
  const blocked = answered || send.isPending || !active || Boolean(round.review) || remaining <= 0
  const isText = round.question.type === 'text'
  const isSingle = round.question.type === 'single'

  return (
    <section className="space-y-4 rounded-lg border border-slate-300 bg-white p-5">
      <div className="flex flex-wrap justify-between gap-2 text-sm text-slate-700">
        <span>Вопрос {round.index + 1} из {round.total}</span>
        {!round.review && <span aria-label="Осталось времени">{Math.ceil(remaining / 1000)} с</span>}
        {round.review?.next_at && <span>Следующий вопрос через {Math.ceil(remaining / 1000)} с</span>}
        <span>Ответили {round.answered_count} из {round.player_total}</span>
      </div>
      <h2 className="text-xl font-semibold">{round.question.text}</h2>
      <form className="space-y-4" onSubmit={(event) => {
        event.preventDefault()
        if (!blocked && (isText ? text.trim().length > 0 : options.length > 0)) send.mutate()
      }}>
        <fieldset disabled={blocked} className="space-y-2">
          <legend className="sr-only">Ваш ответ</legend>
          {isText ? (
            <label className="flex flex-col gap-1">
              Ответ
              <input className="rounded border border-slate-400 px-3 py-2" value={text} maxLength={2000}
                onChange={(event) => {
                  setText(event.target.value)
                }} />
            </label>
          ) : round.question.options.map((option) => {
            const correct = round.review?.correct.includes(option.id)
            return (
              <label key={option.id} className={correct
                ? 'flex items-center gap-2 rounded border border-green-600 bg-green-50 p-3'
                : 'flex items-center gap-2 rounded border border-slate-300 p-3'}>
                <input type={isSingle ? 'radio' : 'checkbox'} name="round-option"
                  checked={options.includes(option.id)}
                  onChange={(event) => {
                    const checked = event.target.checked
                    setOptions((previous) => {
                      if (isSingle) return [option.id]
                      return checked ? [...previous, option.id] : previous.filter((id) => id !== option.id)
                    })
                  }} />
                {option.text}
                {correct && <span className="ml-auto text-green-800">Верный ответ</span>}
              </label>
            )
          })}
        </fieldset>
        {!round.review && active && (
          <Button type="submit" disabled={blocked || (isText ? !text.trim() : options.length === 0)}>
            Ответить
          </Button>
        )}
      </form>
      {accepted && <p role="status">Ответ принят за {(accepted.response_time_ms / 1000).toFixed(2)} с</p>}
      {send.isError && !answered && (
        <p role="alert">{send.error instanceof ApiError && send.error.code === 'ROUND_CLOSED'
          ? 'Время на ответ истекло' : 'Не удалось отправить ответ'}</p>
      )}
      {round.review && (
        <div className="space-y-2">
          {isText && <p>Допустимые ответы: {round.review.correct.join(', ')}</p>}
          {round.review.explanation && <p>{round.review.explanation}</p>}
          {room.my_result && <p role="status">
            {room.my_result.is_correct ? 'Верно' : room.my_result.score > 0 ? 'Частично верно' : '0 очков за ответ'}
            {' · '}{room.my_result.score} очков за раунд · {room.my_result.total_score} всего
          </p>}
        </div>
      )}
    </section>
  )
}
