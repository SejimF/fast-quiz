import type { PublicationContext, SubscribedContext } from 'centrifuge'

import type { RealtimeClient } from './centrifugeContext'

type Listener = (ctx: never) => void

/** In-memory stand-in for the centrifuge-js client (network boundary). */
export class FakeSubscription {
  readonly listeners = new Map<string, Listener[]>()
  subscribed = false

  constructor(readonly channel: string) {}

  on(event: string, listener: Listener) {
    this.listeners.set(event, [...(this.listeners.get(event) ?? []), listener])
    return this
  }

  removeAllListeners() {
    this.listeners.clear()
    return this
  }

  subscribe() {
    this.subscribed = true
  }

  unsubscribe() {
    this.subscribed = false
  }

  emit(event: 'publication', ctx: Partial<PublicationContext>): void
  emit(event: 'subscribed', ctx: Partial<SubscribedContext>): void
  emit(event: string, ctx: object) {
    for (const listener of this.listeners.get(event) ?? []) listener(ctx as never)
  }
}

export class FakeCentrifuge {
  readonly subscriptions = new Map<string, FakeSubscription>()

  newSubscription(channel: string) {
    const sub = new FakeSubscription(channel)
    this.subscriptions.set(channel, sub)
    return sub
  }

  getSubscription(channel: string) {
    return this.subscriptions.get(channel) ?? null
  }

  removeSubscription(sub: FakeSubscription | null) {
    if (sub) this.subscriptions.delete(sub.channel)
  }

  asClient(): RealtimeClient {
    return this as unknown as RealtimeClient
  }
}
