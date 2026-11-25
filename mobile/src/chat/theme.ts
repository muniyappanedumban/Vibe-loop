// "Aqua Pulse" — the Chat module's own palette (Social keeps "Prism Pulse"). Same ink family so switching feels like one app.
export const CC = {
  // "Lagoon" (server preset mono): deep teal-navy, same card + dock language as Glow's Harbor.
  bg: '#F1F5F7', surface: '#FFFFFF', ink: '#0C1E28', ink2: '#16303D', inkSoft: '#63737C', line: '#DFE7EB',
  teal: '#126A7A', tealSoft: '#E2EFF1', aqua: '#0B4F63', aquaSoft: '#DEEBEE', coral: '#FF7A59', coralSoft: '#FFEAE3', sun: '#FF7A59', sunSoft: '#FFEFE9',
  me: '#0C2A35', them: '#FFFFFF',
};
export const AQUA = ['#1A7E90', '#0B4F63'] as const;
export const BUBBLE_THEMES: Record<string, [string, string]> = {
  aqua: ['#1A7E90', '#0B4F63'], ink: ['#0B1416', '#24363A'], sunset: ['#FF8A5B', '#FF5A8A'], night: ['#0B1F24', '#244E57'], lime: ['#7BD85E', '#14B88D'], grape: ['#7B5CFF', '#14A8E6'],
};
