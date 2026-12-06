import { keepPreviousData, useMutation, useQuery, useQueryClient } from '@tanstack/react-query'
import { useEffect, useState } from 'react'
import { Link, useNavigate, useParams } from 'react-router'

import { getRoom, invitePlayer, kickPlayer, searchRecipients, updateRoom, type RoomState } from '../../api/rooms'
import { Button } from '../../components/ui/button'
import { useServerClock } from '../../realtime/useServerClock'
import { useSession } from '../../stores/session'
import { ResultsPage } from '../results/ResultsPage'
import { GameRound } from './GameRound'
import { useRoomChannel } from './useRoomChannel'

function Countdown({ startsAt }: { startsAt: string }) {
  const { remainingMs } = useServerClock()
  const [seconds, setSeconds] = useState(() => Math.ceil(remainingMs(startsAt) / 1000))
  useEffect(() => {
    const timer = window.setInterval(() => {
      const remaining = Math.ceil(remainingMs(startsAt) / 1000)
      setSeconds(remaining)
      if (remaining === 0) window.clearInterval(timer)
    }, 100)
    return () => {
      window.clearInterval(timer)
    }
  }, [remainingMs, startsAt])
  return <p role="status">{seconds > 0 ? `Старт через ${seconds} с` : 'Обратный отсчёт завершён'}</p>
}

function InvitePlayers({ roomId }: { roomId: string }) {
  const [input, setInput] = useState('')
  const [query, setQuery] = useState('')
  const results = useQuery({
    queryKey: ['invite-recipients', query],
    queryFn: () => searchRecipients(query),
    enabled: query.length > 0,
    placeholderData: keepPreviousData,
  })
  const invite = useMutation({ mutationFn: (id: string) => invitePlayer(roomId, id) })
  return (
    <section className="space-y-3">
      <h2 className="text-lg font-semibold">Пригласить игроков</h2>
      <form className="flex flex-wrap items-end gap-2" onSubmit={(event) => {
        event.preventDefault()
        setQuery(input.trim())
      }}>
        <label className="flex flex-col gap-1">
          Имя пользователя
          <input className="rounded border border-slate-400 px-3 py-2" value={input} maxLength={50}
            onChange={(event) => {
              setInput(event.target.value)
            }} />
        </label>
        <Button type="submit" disabled={!input.trim()}>Найти</Button>
      </form>
      {results.isError && <p role="alert">Поиск не удался</p>}
      {query && results.data?.length === 0 && <p>Пользователи не найдены</p>}
      <ul className="space-y-2">
        {results.data?.map((person) => (
          <li key={person.id} className="flex items-center justify-between gap-2">
            {person.display_name} (@{person.username})
            <Button type="button" variant="outline" disabled={invite.isPending}
              onClick={() => {
                invite.mutate(person.id)
              }}>Пригласить</Button>
          </li>
        ))}
      </ul>
      {invite.isSuccess && (
        <p role="status">{invite.data.length ? 'Приглашение отправлено' : 'Приглашение уже существует'}</p>
      )}
      {invite.isError && <p role="alert">Не удалось пригласить игрока</p>}
    </section>
  )
}

export function LobbyPage() {
  const { id = '' } = useParams()
  const userId = useSession((state) => state.user?.id)
  const navigate = useNavigate()
  const queryClient = useQueryClient()
  const key = ['room', id, userId]
  const roomQuery = useQuery({ queryKey: key, queryFn: () => getRoom(id) })
  const room = roomQuery.data
  const player = room?.players.find((item) => item.id === userId)
  const online = useRoomChannel(player && room?.status !== 'cancelled' && room?.status !== 'finished' ? id : undefined)
  const action = useMutation({
    mutationFn: ({ name, target, ready }: { name: string; target?: string; ready?: boolean }) =>
      target ? kickPlayer(id, target) : updateRoom(id, name, ready === undefined ? undefined : { ready }),
    onSuccess: async (state, { name }) => {
      queryClient.setQueryData<RoomState>(key, (previous) =>
        previous && previous.seq > state.seq ? previous : state,
      )
      if (name === 'leave') await navigate('/')
      else await queryClient.invalidateQueries({ queryKey: key })
    },
  })
  const [copyStatus, setCopyStatus] = useState('')
  if (roomQuery.isPending) return <p role="status" className="p-8">Загрузка комнаты…</p>
  if (!room) return <p role="alert" className="p-8">Комната недоступна. <Link to="/">На главную</Link></p>
  if (room.status === 'finished') return <ResultsPage roomId={id} />
  const isHost = room.host_id === userId
  const inLobby = room.status === 'lobby'
  const canStart = room.players.length > 0 && room.players.every((item) => item.is_ready)
  const joinPath = `/join/${room.code}`

  return (
    <main className="mx-auto max-w-2xl space-y-6 p-6">
      <Link to="/" className="underline">Мои тесты</Link>
      <h1 className="text-2xl font-semibold">{room.settings.title}</h1>
      {inLobby && (
        <div className="flex flex-wrap items-center gap-3">
          <span>Код комнаты <strong className="font-mono">{room.code}</strong></span>
          <Link className="underline" to={joinPath}>Ссылка для входа</Link>
          <Button type="button" variant="outline" disabled={!navigator.clipboard} onClick={() => {
            const link = new URL(joinPath, window.location.origin).href
            void navigator.clipboard.writeText(link).then(
              () => {
                setCopyStatus('Ссылка скопирована')
              },
              () => {
                setCopyStatus('Не удалось скопировать ссылку')
              },
            )
          }}>Скопировать</Button>
          <span role="status">{copyStatus}</span>
        </div>
      )}
      {room.current_round && room.status !== 'cancelled' && (
        <GameRound key={`${id}:${room.current_round.index}`} room={room} round={room.current_round}
          active={room.status === 'in_progress' && Boolean(player)} />
      )}
      {room.status === 'cancelled' && <p role="status">Комната отменена</p>}
      {inLobby && !player && <p role="status">Вы больше не участвуете в комнате</p>}
      {room.status === 'countdown' && room.countdown_starts_at && (
        <Countdown startsAt={room.countdown_starts_at} />
      )}
      <section>
        <h2 className="mb-2 text-lg font-semibold">Игроки</h2>
        <ul className="divide-y rounded border border-slate-300 bg-white">
          {room.players.map((item) => (
            <li key={item.id} className="flex flex-wrap items-center gap-x-3 gap-y-1 px-4 py-3">
              <strong>{item.display_name}</strong>
              {item.id === room.host_id && <span>Хост</span>}
              <span>{item.is_ready ? 'Готов' : 'Не готов'}</span>
              {online && <span className="text-slate-600">{online.has(item.id) ? 'В сети' : 'Не в сети'}</span>}
              {inLobby && isHost && item.id !== userId && (
                <Button type="button" variant="outline" size="sm" disabled={action.isPending}
                  onClick={() => {
                    action.mutate({ name: 'kick', target: item.id })
                  }}>
                  Исключить {item.display_name}
                </Button>
              )}
            </li>
          ))}
        </ul>
      </section>
      {inLobby && player && (
        <div className="flex flex-wrap gap-2">
          <Button type="button" variant="outline" aria-pressed={player.is_ready} disabled={action.isPending}
            onClick={() => {
              action.mutate({ name: 'ready', ready: !player.is_ready })
            }}>
            {player.is_ready ? 'Снять готовность' : 'Готов'}
          </Button>
          {isHost && <Button type="button" disabled={!canStart || action.isPending}
            onClick={() => {
              action.mutate({ name: 'start' })
            }}>Старт</Button>}
          <Button type="button" variant="outline" disabled={action.isPending}
            onClick={() => {
              action.mutate({ name: 'leave' })
            }}>Выйти</Button>
        </div>
      )}
      {(room.status === 'in_progress' || room.status === 'countdown') && player && (
        <Button type="button" variant="outline" disabled={action.isPending}
          onClick={() => {
            action.mutate({ name: 'leave' })
          }}>Выйти</Button>
      )}
      {isHost && (inLobby || room.status === 'countdown') && (
        <Button type="button" variant="destructive" disabled={action.isPending}
          onClick={() => {
            action.mutate({ name: 'cancel' })
          }}>Отменить комнату</Button>
      )}
      {action.isError && <p role="alert">{action.error.message}</p>}
      {isHost && inLobby && <InvitePlayers roomId={id} />}
    </main>
  )
}
