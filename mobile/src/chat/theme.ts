// "Aqua Pulse" — the Chat module's own palette (Social keeps "Prism Pulse"). Same ink family so switching feels like one app.
export const CC = {
  // "Lagoon v6" (server preset mono): calm sea-navy brand, teal/sea accent, softer sea-tinted surfaces.
  bg: '#F1F6F7', surface: '#FFFFFF', ink: '#0C1E28', ink2: '#16303D', inkSoft: '#5C686E', line: '#DEE8EA',
  teal: '#173B66', tealSoft: '#E3EAF2', aqua: '#0E7C86', aquaSoft: '#DDF0F1', coral: '#C8421F', coralSoft: '#FFEAE3', sun: '#19A79B', sunSoft: '#DDF4F1',
  // fixed semantic tokens: money / positive, segmented track
  money: '#0E7A4F', moneySoft: '#E3F4EC', track: '#E5ECEE',
  me: '#0C2A35', them: '#FFFFFF',
  /** Always-dark surface; stays dark in Dark appearance. */
  night: '#0C1E28',
};
export const AQUA = ['#6A4DFF', '#22145E'] as const;   // round D: Hush violet, no teal
/** L1268 Mood Bubble (features.moodBubble, OFF): the colours of the moods a person may pick in one chat (server: mood_bubble.MOODS). */
export const MOOD_BUBBLES: Record<string, [string, string]> = {
  calm: ['#3A7BD5', '#00A3B4'], happy: ['#F7B500', '#FF8A00'], love: ['#FF5A8A', '#C2185B'], focused: ['#5B4BDB', '#7B5CFF'], celebrate: ['#FF6A00', '#EE0979'], low: ['#5D6D7E', '#34495E'],
};
export const BUBBLE_THEMES: Record<string, [string, string]> = {
  aqua: ['#1E4C80', '#0E7C86'], ink: ['#0B1416', '#24363A'], sunset: ['#FF8A5B', '#FF5A8A'], night: ['#0B1F24', '#244E57'], lime: ['#7BD85E', '#14B88D'], grape: ['#7B5CFF', '#14A8E6'],
};
