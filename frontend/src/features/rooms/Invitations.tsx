import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query'
import { useNavigate } from 'react-router'

import { acceptInvite, declineInvite, listInvites } from '../../api/rooms'
import { Button } from '../../components/ui/button'
import { usePersonalChannel } from '../../realtime/usePersonalChannel'
import { useSession } from '../../stores/session'

export function Invitations() {
  const queryClient = useQueryClient()
  const navigate = useNavigate()
  const userId = useSession((state) => state.user?.id)
  const queryKey = ['room-invites', userId]
  const invites = useQuery({ queryKey, queryFn: listInvites, enabled: Boolean(userId) })
  function refreshInvites() {
    void queryClient.invalidateQueries({ queryKey })
  }
  usePersonalChannel((event) => {
    if (event.type === 'invite.received') refreshInvites()
  }, refreshInvites)
  const respond = useMutation({
    mutationFn: async ({ id, accept }: { id: string; accept: boolean }) => {
      if (accept) return (await acceptInvite(id)).id
      await declineInvite(id)
    },
    onSuccess: async (roomId) => {
      await queryClient.invalidateQueries({ queryKey })
      if (roomId) await navigate(`/rooms/${roomId}`)
    },
    onError: () => queryClient.invalidateQueries({ queryKey }),
  })

  if (!invites.data?.length && !respond.isError) return null
  return (
    <aside aria-label="Приглашения в комнаты" className="mx-auto max-w-2xl space-y-2 p-4">
      <div aria-live="polite">
        {invites.data?.map((invite) => (
          <div className="flex flex-wrap items-center gap-2 rounded border bg-white p-3" key={invite.id}>
            <span>{invite.host.display_name} приглашает в «{invite.quiz_title}»</span>
            <Button type="button" size="sm" disabled={respond.isPending}
              onClick={() => {
                respond.mutate({ id: invite.id, accept: true })
              }}>Принять</Button>
            <Button type="button" size="sm" variant="outline" disabled={respond.isPending}
              onClick={() => {
                respond.mutate({ id: invite.id, accept: false })
              }}>Отклонить</Button>
          </div>
        ))}
      </div>
      {respond.isError && <p role="alert">{respond.error.message}</p>}
    </aside>
  )
}
