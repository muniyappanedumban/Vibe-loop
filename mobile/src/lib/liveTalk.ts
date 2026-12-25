// The comments of a live, without React, so that the rules can be tested.
/** New words after the ones there; the same comment never twice, and only the newest are kept. */
export const addNew = <M extends { id: number | string }>(have: readonly M[], came: readonly M[], most = 200): M[] => [...have, ...came.filter((x, i) => !have.some(y => y.id === x.id) && came.findIndex(y => y.id === x.id) === i)].slice(-most);
/** Is the newest comment in view? Then the list goes on by itself; somebody who scrolled up to read is left alone. */
export const atEnd = (n: { contentOffset: { y: number }; layoutMeasurement: { height: number }; contentSize: { height: number } }): boolean => n.contentOffset.y + n.layoutMeasurement.height >= n.contentSize.height - 40;
