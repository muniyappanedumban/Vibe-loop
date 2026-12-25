// While the keyboard is open, a React Native list keeps the first tap for itself, only to close the keyboard: a filter chip, a result or a button in it had to be tapped twice
// (152 lists in 104 files). Every ScrollView of the app now gives a tap to what was tapped; a tap on an empty place still closes the keyboard, and a list that says otherwise is left alone.
type RN = { ScrollView: any };
export function letTapsThrough(rn: RN, make: (type: any, props: any) => any): void {
  const List = rn.ScrollView;
  const ScrollView = (p: any) => make(List, p.keyboardShouldPersistTaps === undefined ? { ...p, keyboardShouldPersistTaps: 'handled' } : p);
  Object.assign(ScrollView, { displayName: 'ScrollView', Context: List.Context });
  Object.defineProperty(rn, 'ScrollView', { configurable: true, enumerable: true, get: () => ScrollView });
}
