// My Day admin page: the words and small rules, kept apart from the page so they can be tested.
export type Access = 'free' | 'paid' | 'plan';
export type Part = { access: Access; freeUses: number; price: number; minAge: 13 | 16 | 18 };
export type Plan = { on: boolean; month: number; quarter?: number; year: number; trialDays: number; discountPct: number };
export type MyDayCfg = { parts: Record<string, Part>; plan: Plan; pinHome: boolean; tradition: 'thirukanitha' | 'vakya'; notDoctor: string; switches: Record<string, string>; needs: Record<string, string[]>;
  adultOnly: string[]; ads: boolean; paymentsOpen: boolean; recipes: { all: number; shown: number; waiting: number }; note: string };
export type Recipe = { slug: string; title: string; diet: string; region: string; minutes: number; goals: string[]; servings: number; ingredients: { name: string; qty: number | null; unit: string }[];
  steps: string[]; picture?: string | null; energyLow: number | null; energyHigh: number | null; energySource: string; published: boolean; editedBy?: string; checkedBy: { name: string; role: string; by: string; at: number } | null };

export const PART_NAMES: Record<string, [string, string]> = {
  move: ['Move', 'Steps, distance, active minutes'], workouts: ['Workouts', 'Our own short workouts'], yoga: ['Yoga', 'Gentle to harder, breathing'],
  activities: ['Own activities', 'Gardening, cricket, anything they add'], activityView: ['Activity view', 'Day, week and month in one place'],
  food: ['Food', 'Meals, water, plate guide'], planner: ['Meal planner', 'Meal ideas for the week'], calories: ['Calories', 'Estimated range, adults only'],
  recipes: ['Recipes', 'Checked recipes, servings, share'], habits: ['Habit check', 'Sleep, water, walk, food: tips'], reminders: ['Reminders', 'Water, move, medicine times, doctor'],
  vibe: ['Vibe meter', 'How they feel, private'], calendar: ['Calendar', 'Tamil and other calendars, own dates'], sleep: ['Sleep', 'Bedtime and hours slept'],
  focus: ['Focus', 'Start a focus mode'], quick: ['Quick actions', 'Alarm, timer, open app, call'], raji: ['RAJI', 'Talk or type to plan the day'], nearMe: ['Near me', 'Gyms, pools, play areas, sports'],
  rings: ['Habit rings', 'Rings and days in a row, inside Habit check'], garden: ['Year garden', 'One flower a day, inside Vibe meter'], routines: ['Routines', 'Morning and evening steps'], friend: ['Little friend', 'A plant that grows with self-care'],
  jars: ['Savings jars', 'Notes only, no money held. Two friends together: switch “Savings jars: together”'], timer: ['Focus timer', '10 to 50 quiet minutes'], head: ['Empty my head', 'RAJI sorts thoughts into lists'],
  gratitude: ['Three good things', 'A short note each night, on the phone'], study: ['Study planner', 'Topics a day until the exam'], budget: ['Spend limit', 'What is left for today; notes only'],
  weekend: ['Weekend planner', 'Saturday and Sunday plans'], commute: ['Leave-by time', 'From the trip time the person gives'], times: ['Day times', 'Sunrise, sunset, prayer times, Rahu kalam'], energy: ['Plan by energy', 'RAJI orders the day'], brief: ['Morning brief', 'RAJI reads out the day'],
};
export const ACCESS_WORDS: Record<Access, string> = { free: 'Free', paid: 'Free uses, then a price', plan: 'My Day plan only' };
export const rupeesOf = (paise: number) => `₹${(Math.round(paise) / 100).toLocaleString('en-IN', { maximumFractionDigits: 2 })}`;
/** "49" or "49.50" typed by the admin -> whole paise; null when it is not an amount. */
export const paiseOf = (text: string): number | null => { const t = text.trim().replace(/^₹\s*/, ''); if (!/^\d{1,7}(\.\d{1,2})?$/.test(t)) return null; return Math.round(parseFloat(t) * 100); };
export const yearlyAfterDiscount = (p: Plan) => p.year - Math.floor(p.year * p.discountPct / 100);
/** What people get for one part, in one line. */
export const partLine = (_id: string, p: Part, plan: Plan): string => {
  const age = `${p.minAge}+`;
  if (p.access === 'free') return `Free for everyone aged ${age}.`;
  if (p.access === 'plan') return plan.on ? `Only with the My Day plan, aged ${age}.` : `Only with the My Day plan, aged ${age}. The plan is not offered yet, so nobody but staff can use this.`;
  const free = p.freeUses ? `${p.freeUses} free ${p.freeUses === 1 ? 'use' : 'uses'} a day` : 'No free uses';
  return `${free}, then ${p.price ? `${rupeesOf(p.price)} for a day` : 'a price that is not set yet (nobody can buy it)'}, aged ${age}.`;
};
export type RecipeState = 'shown' | 'checked' | 'waiting';
export const recipeState = (r: Pick<Recipe, 'checkedBy' | 'published'>): RecipeState => r.checkedBy?.name ? (r.published ? 'shown' : 'checked') : 'waiting';
export const RECIPE_WORDS: Record<RecipeState, string> = { shown: 'Shown to people', checked: 'Checked, not shown yet', waiting: 'Waiting for a check' };
/** One ingredient per line: "1 cup Raw rice" or "Pepper". */
export const ingredientsOf = (text: string) => text.split('\n').map(l => l.trim()).filter(Boolean).map(l => {
  const m = l.match(/^(\d+(?:\.\d+)?)\s+(\S+)\s+(.+)$/); return m ? { qty: parseFloat(m[1]), unit: m[2], name: m[3] } : { qty: null, unit: '', name: l };
});
export const ingredientsText = (r: Recipe) => r.ingredients.map(i => i.qty != null ? `${i.qty} ${i.unit} ${i.name}` : i.name).join('\n');
export const slugOf = (title: string) => title.toLowerCase().normalize('NFKD').replace(/[^a-z0-9]+/g, '-').replace(/^-+|-+$/g, '').slice(0, 60);

// Workouts and yoga (myday_moves.py)
export type Move = { slug: string; title: string; level: 'easy' | 'medium' | 'hard'; seated: boolean; care: string; steps: { name: string; how: string; seconds: number }[]; checkedBy: Recipe['checkedBy']; published: boolean };
export type MoveForm = { title: string; level: Move['level']; seated: boolean; care: string; steps: string };
export const EMPTY_MOVE: MoveForm = { title: '', level: 'easy', seated: false, care: '', steps: '' };
export const moveForm = (m: Move): MoveForm => ({ title: m.title, level: m.level, seated: m.seated, care: m.care, steps: m.steps.map(s => `${s.seconds} | ${s.name} | ${s.how}`).join('\n') });
/** The form as the server wants it, or a sentence saying which line is wrong. */
export function moveBody(f: MoveForm): Omit<Move, 'slug' | 'checkedBy' | 'published'> | string {
  const lines = f.steps.split('\n').map(x => x.trim()).filter(Boolean), steps: Move['steps'] = [];
  for (const [i, l] of lines.entries()) {
    const [sec, name, ...how] = l.split('|').map(x => x.trim()), n = Number(sec);
    if (!Number.isInteger(n) || n < 10 || n > 900 || !name || !how.join('')) return `Step ${i + 1}: write seconds (10 to 900), name and how, with | between them.`;
    steps.push({ seconds: n, name, how: how.join(' | ') });
  }
  return steps.length ? { title: f.title.trim(), level: f.level, seated: f.seated, care: f.care.trim(), steps } : 'Write at least one step.';
}
