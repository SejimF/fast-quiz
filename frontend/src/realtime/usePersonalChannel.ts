import { useQueryClient } from '@tanstack/react-query'
import type { PublicationContext, SubscribedContext } from 'centrifuge'
import { useEffect, useRef } from 'react'

import { useSession } from '../stores/session'
import { useCentrifuge } from './centrifugeContext'
import type { RealtimeEvent } from './events'
import { syncServerTime } from './useServerClock'

/** Subscribe to `personal:#<userId>` (user-limited channel, no subscription token). */
export function usePersonalChannel(
  onEvent?: (event: RealtimeEvent) => void,
  onSubscribed?: () => void,
): void {
  const client = useCentrifuge()
  const queryClient = useQueryClient()
  const userId = useSession((state) => state.user?.id)
  const handler = useRef({ onEvent, onSubscribed })
  useEffect(() => {
    handler.current = { onEvent, onSubscribed }
  }, [onEvent, onSubscribed])

  useEffect(() => {
    if (!userId) return
    const channel = `personal:#${userId}`
    const sub = client.getSubscription(channel) ?? client.newSubscription(channel)
    sub.on('publication', (ctx: PublicationContext) => {
      const event = ctx.data as RealtimeEvent
      syncServerTime(event.server_time)
      handler.current.onEvent?.(event)
    })
    sub.on('subscribed', (ctx: SubscribedContext) => {
      // Missed events are lost: reload server state over REST.
      if (ctx.wasRecovering && !ctx.recovered) void queryClient.invalidateQueries()
      handler.current.onSubscribed?.()
    })
    sub.subscribe()
    return () => {
      sub.removeAllListeners()
      sub.unsubscribe()
      client.removeSubscription(sub)
    }
  }, [client, queryClient, userId])
}
