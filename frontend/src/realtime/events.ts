/** Envelope of every realtime message (docs/SPEC.md, section 5 "События"). */
export interface RealtimeEvent<T = Record<string, unknown>> {
  type: string
  seq: number
  server_time: string
  data: T
}
