// V10 sign-in (vibeloop5 a8dac4a0): /auth/register returns `signupTicket` for this phone's sign-up; both verify calls
// send it back so the server knows the sign-up was begun here. Kept ONLY in memory, for this one sign-up (never stored,
// never logged), and dropped once signed in or when a new sign-up starts. Pure, tested.
let ticket: string | null = null;
export const rememberTicket = (r: any) => { ticket = typeof r?.signupTicket === 'string' && r.signupTicket.length <= 60 ? r.signupTicket : null; };
export const currentTicket = () => ticket;
export const forgetTicket = () => { ticket = null; };
/** Adds `ticket` to a verify body only when we have one (older servers ignore unknown fields; none sent = unchanged). */
export const withTicket = <T extends object>(body: T): T & { ticket?: string } => (ticket ? { ...body, ticket } : body);
