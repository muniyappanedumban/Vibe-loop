// Web: a link written inside a text has no Enter key of its own (a button has). Spread on the <Text accessibilityRole="link">; phones ignore it.
export const linkKey = (open: () => void): object => ({ onKeyDown: (e: any) => {
  if ((e.key ?? e.nativeEvent?.key) !== 'Enter' || e.repeat) return;
  e.preventDefault?.(); e.stopPropagation?.(); open();      // the message around it must not open too
} });
