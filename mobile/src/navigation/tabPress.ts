// The tab press the classic bar sends (React Navigation's tabPress event): a screen's useScrollToTop listens for it,
// so tapping the tab you are on scrolls back to the top. Routes that aren't screens of this tab navigator are opened directly.
export function pressTab(state: any, navigation: any, route: string, open: () => void) {
  const r = state?.routes?.find((x: any) => x.name === route);
  if (!r) return open();
  const focused = state.routes[state.index]?.key === r.key;
  const ev = navigation.emit({ type: 'tabPress', target: r.key, canPreventDefault: true });
  if (!focused && !ev?.defaultPrevented) open();
}
