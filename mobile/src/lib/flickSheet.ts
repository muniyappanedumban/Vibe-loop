// R171 (features.flicksMoreSheet): which rows the Flick "..." sheet shows, in order.
/** The order of the rows; which of them shows depends on what the Flick and the switches allow. */
export function sheetRows(o: { video: boolean; duetOk: boolean; templateOn: boolean; mine: boolean }): string[] {
  return ['why', ...(o.mine ? [] : ['interested', 'not']), ...(o.video && o.duetOk && !o.mine ? ['remix'] : []), ...(o.video && o.templateOn ? ['template'] : []), 'speed', ...(o.mine ? [] : ['report'])];
}
