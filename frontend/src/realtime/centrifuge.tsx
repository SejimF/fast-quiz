import { Centrifuge } from 'centrifuge'
import { useEffect, useState, type ReactNode } from 'react'

import { fetchConnectionToken } from '../api/realtime'
import { useSession } from '../stores/session'
import { CentrifugeContext, type RealtimeClient } from './centrifugeContext'

const CENTRIFUGO_URL: string =
  (import.meta.env.VITE_CENTRIFUGO_URL as string | undefined) ??
  'ws://localhost:8000/connection/websocket'

function createClient(): Centrifuge {
  // The SDK calls getToken again when the connection token expires.
  return new Centrifuge(CENTRIFUGO_URL, { getToken: fetchConnectionToken })
}

/** One Centrifugo client per app; connected while the user is signed in. */
export function CentrifugeProvider({
  client,
  children,
}: {
  client?: RealtimeClient
  children: ReactNode
}) {
  const [owned] = useState(() => (client ? null : createClient()))
  const authenticated = useSession((state) => state.status === 'authenticated')

  useEffect(() => {
    if (!owned || !authenticated) return
    owned.connect()
    return () => {
      owned.disconnect()
    }
  }, [owned, authenticated])

  return (
    <CentrifugeContext.Provider value={client ?? owned}>{children}</CentrifugeContext.Provider>
  )
}
