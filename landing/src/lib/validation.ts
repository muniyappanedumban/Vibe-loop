// Shared validation rules. Mirror the LoopVib API's own rules (backend/app/security.py password_ok,
// SignUp/SignIn field limits in backend/app/main.py) so users see the same message before and after submit.
export type Errors<K extends string> = Partial<Record<K, string>>;

const EMAIL = /^[^\s@]+@[^\s@]+\.[^\s@]{2,}$/;
export const isEmail = (v: string) => EMAIL.test(v.trim()) && v.trim().length <= 200;

export function passwordProblem(pw: string): string | null {
  if (pw.length < 8) return 'Password must be at least 8 characters.';
  if (pw.length > 200) return 'Password must be 200 characters or fewer.';
  if (pw.toLowerCase() === pw || pw.toUpperCase() === pw || !/\d/.test(pw)) return 'Use upper- and lower-case letters and a number.';
  return null;
}

export const TOPICS = [
  { value: 'support', label: 'Help with LoopVib' },
  { value: 'creators', label: 'Creators' },
  { value: 'business', label: 'Business' },
  { value: 'advertising', label: 'Advertising' },
  { value: 'safety', label: 'Safety or privacy concern' },
  { value: 'press', label: 'Press' },
  { value: 'partners', label: 'Partnership' },
  { value: 'other', label: 'Something else' },
] as const;
export type Topic = (typeof TOPICS)[number]['value'];
export const isTopic = (v: string): v is Topic => TOPICS.some(t => t.value === v);

export type ContactInput = { name: string; email: string; topic: string; message: string };
export function validateContact(v: ContactInput): Errors<keyof ContactInput> {
  const e: Errors<keyof ContactInput> = {};
  if (!v.name.trim()) e.name = 'Enter your name.';
  else if (v.name.trim().length > 80) e.name = 'Name must be 80 characters or fewer.';
  if (!v.email.trim()) e.email = 'Enter your email address.';
  else if (!isEmail(v.email)) e.email = 'Enter an email address like name@example.com.';
  if (!isTopic(v.topic)) e.topic = 'Choose what your message is about.';
  if (v.message.trim().length < 10) e.message = 'Write at least 10 characters so we can help.';
  else if (v.message.length > 2000) e.message = 'Keep your message under 2,000 characters.';
  return e;
}

export type SignupInput = { name: string; handle: string; email: string; password: string; agree: boolean };
export function normaliseHandle(h: string) { return h.trim().replace(/^@+/, '').toLowerCase(); }
export function validateSignup(v: SignupInput): Errors<keyof SignupInput> {
  const e: Errors<keyof SignupInput> = {};
  if (!v.name.trim()) e.name = 'Enter your name.';
  else if (v.name.trim().length > 60) e.name = 'Name must be 60 characters or fewer.';
  const h = normaliseHandle(v.handle);
  if (!h) e.handle = 'Choose an @ID.';
  else if (!/^[a-z0-9._]{3,20}$/.test(h)) e.handle = 'Use 3–20 letters, numbers, dots or underscores.';
  if (!isEmail(v.email)) e.email = 'Enter an email address like name@example.com.';
  const p = passwordProblem(v.password); if (p) e.password = p;
  if (!v.agree) e.agree = 'Please confirm you are at least 18 years old.';
  return e;
}

export type LoginInput = { identifier: string; password: string };
export function validateLogin(v: LoginInput): Errors<keyof LoginInput> {
  const e: Errors<keyof LoginInput> = {};
  const id = v.identifier.trim();
  if (!id) e.identifier = 'Enter your email or @ID.';
  else if (!id.startsWith('@') && !isEmail(id)) e.identifier = 'Enter a valid email, or your @ID starting with @.';
  if (!v.password) e.password = 'Enter your password.';
  return e;
}
