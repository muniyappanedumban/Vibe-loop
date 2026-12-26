/* The words for the numbers that decide the order of posts (backend/app/ranking.py, DEFAULTS["weights"]): one list for every page that shows them. */
import { keyInWords } from './plainWords';

/** What each number does, in words: [name, what a higher number means]. */
export const WEIGHT: Record<string, [string, string]> = { recency: ['New posts', 'Higher: fresh posts come first.'], relationship: ['People they know', 'Higher: more posts from friends and people they follow.'], interaction: ['Authors they like', 'Higher: more from authors whose posts they like or answer.'], engagement: ['Posts with good talk', 'Higher: more posts with many comments and answers.'],
  completion: ['Watched to the end', 'Higher: more videos that people finish.'], category: ['Their interests', 'Higher: more posts about topics they chose.'], search: ['What they searched', 'Higher: more posts about their last searches.'], skip: ['Authors they skip', 'Higher: such authors are shown less.'], language: ['Their language', 'Higher: more posts in the languages they read.'], location: ['Their state', 'Higher: more posts from where they live.'],
  organicReach: ['Shared by people', 'Higher: more posts that others pass on.'], newCreator: ['New creators', 'Higher: new creators are seen more.'], followConversion: ['Posts that win followers', 'Higher: more posts after which people followed the author.'], quality: ['Well-finished posts', 'Higher: more posts with a clear caption, some tags, captions on the video or a description of the picture, and a chosen cover.'], spamBurst: ['Too many posts at once', 'Higher: somebody with more than 5 posts in an hour is shown less.'],
  keyword: ['Clear words', 'Higher: more posts that say early and clearly what they are about. 0 = off. Needs the switch “Keywords for each public post”.'], originality: ['Own work', 'Higher: more posts that are not copied. 0 = off.'], hook: ['Strong start', 'Higher: more posts where people stay past the first 3 seconds, measured against other posts of the same kind. 0 = off.'],
  satisfaction: ['Worth their time', 'Higher: more posts of which people said they were worth their time. 0 = off.'],
  taste: ['Words they like', 'Higher: more posts with words from posts this person finished, liked or saved. 0 = off.'],
  reliability: ['Correct posts', 'Higher: misleading posts are shown less. 0 = off.'] };
export const wName = (k: string) => WEIGHT[k]?.[0] ?? keyInWords(k);
/** The numbers somebody moved, as a sentence for the history: "Strong start 1, New posts 0.8". */
export const moved = (now: Record<string, number>, next: Record<string, number>) => Object.keys(next).filter(k => next[k] !== now[k]).map(k => `${wName(k)} ${next[k]}`).join(', ');
