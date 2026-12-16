// Ad view limits (owner 15 Dec): field checks shared by AdViewDesk.
export const whole = (s: string, lo: number, hi: number) => /^\d+$/.test(s.trim()) && Number(s) >= lo && Number(s) <= hi;
