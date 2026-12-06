import { useMutation, useQuery } from '@tanstack/react-query'
import { Link, useNavigate, useParams } from 'react-router'

import { findRoom, updateRoom } from '../../api/rooms'
import { Button } from '../../components/ui/button'

export function JoinPage() {
  const { code = '' } = useParams()
  const navigate = useNavigate()
  const room = useQuery({ queryKey: ['join-room', code], queryFn: () => findRoom(code) })
  const join = useMutation({
    mutationFn: (id: string) => updateRoom(id, 'join', { code }),
    onSuccess: (state) => navigate(`/rooms/${state.id}`, { replace: true }),
  })

  return (
    <main className="mx-auto max-w-lg space-y-4 p-6">
      <Link to="/" className="underline">Мои тесты</Link>
      {room.isPending && <p role="status">Ищем комнату…</p>}
      {room.isError && <p role="alert">Комната с таким кодом недоступна</p>}
      {room.data && (
        <>
          <h1 className="text-xl font-semibold">{room.data.quiz_title}</h1>
          <Button type="button" disabled={join.isPending}
            onClick={() => {
              join.mutate(room.data.id)
            }}>Войти в комнату</Button>
        </>
      )}
      {join.isError && <p role="alert">{join.error.message}</p>}
    </main>
  )
}
