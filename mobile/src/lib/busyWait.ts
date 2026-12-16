// The server answers 503 { code: 'busy', retryIn } at once when it is full (MAX_INFLIGHT, off by default). A read asks again by itself, twice at
// most, each time later and never all phones together. A write is not repeated: the person sees "LoopVib is busy" and presses again.
export function busyWait(method: string, status: number, data: any, asked: number, chance = Math.random()): number | null {
  if (method !== 'GET' || status !== 503 || data?.code !== 'busy' || asked >= 2) return null;
  const s = Math.min(10, Math.max(1, Number(data.retryIn) || 2));
  return Math.round(s * 1000 * (asked + 1) * (0.75 + chance * 0.75));
}
