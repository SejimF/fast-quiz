import { useQueryClient } from '@tanstack/react-query'
import { useEffect, useState } from 'react'

import { fetchRoomToken } from '../../api/rooms'
import { useCentrifuge } from '../../realtime/centrifugeContext'
import type { RealtimeEvent } from '../../realtime/events'
import { syncServerTime } from '../../realtime/useServerClock'

export function useRoomChannel(roomId: string | undefined) {
  const client = useCentrifuge()
  const queryClient = useQueryClient()
  const [presence, setPresence] = useState<{ roomId: string; users: Set<string> }>()

  useEffect(() => {
    if (!roomId) return
    const channel = `room:${roomId}`
    const subscription = client.newSubscription(channel, { getToken: () => fetchRoomToken(roomId) })
    let request = 0

    function reloadRoom() {
      void queryClient.invalidateQueries({ queryKey: ['room', roomId] })
    }

    async function refreshPresence() {
      const current = ++request
      try {
        const { clients } = await subscription.presence()
        if (current === request && roomId) {
          setPresence({ roomId, users: new Set(Object.values(clients).map((entry) => entry.user)) })
        }
      } catch {
        if (current === request) setPresence(undefined)
      }
    }

    subscription.on('publication', ({ data }) => {
      const event = data as RealtimeEvent
      syncServerTime(event.server_time)
      reloadRoom()
    })
    subscription.on('subscribed', () => {
      reloadRoom()
      void refreshPresence()
    })
    subscription.on('join', () => void refreshPresence())
    subscription.on('leave', () => void refreshPresence())
    subscription.on('subscribing', () => {
      request += 1
      setPresence(undefined)
    })
    subscription.subscribe()
    return () => {
      request += 1
      subscription.removeAllListeners()
      client.removeSubscription(subscription)
    }
  }, [client, queryClient, roomId])

  return presence?.roomId === roomId ? presence?.users : undefined
}
