import type { Centrifuge } from 'centrifuge'
import { createContext, useContext } from 'react'

export type RealtimeClient = Pick<
  Centrifuge,
  'newSubscription' | 'getSubscription' | 'removeSubscription'
>

export const CentrifugeContext = createContext<RealtimeClient | null>(null)

export function useCentrifuge(): RealtimeClient {
  const client = useContext(CentrifugeContext)
  if (!client) throw new Error('useCentrifuge must be used inside <CentrifugeProvider>')
  return client
}
