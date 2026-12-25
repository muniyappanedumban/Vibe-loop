// A tap on the tab one is on already goes to the top of its page, as in every other app. The bars have always sent React Navigation's tabPress for it,
// but no page listened any more (seen on the owner's phone, 26 Dec: Home did nothing on a scrolled feed).
type Nav = { addListener?: (e: 'tabPress', f: (e?: { defaultPrevented?: boolean }) => void) => () => void; isFocused?: () => boolean; getState?: () => { type?: string } | undefined } | undefined;
/** Listens on a page that is a tab itself. A page opened on top of the tabs has no tab of its own: nothing to listen to. */
export function listenTab(nav: Nav, go: () => void): (() => void) | undefined {
  if (!nav?.addListener || nav.getState?.()?.type !== 'tab') return undefined;
  return nav.addListener('tabPress', e => { if (nav.isFocused?.() && !e?.defaultPrevented) go(); });      // coming from another tab: the page stays where it was
}
