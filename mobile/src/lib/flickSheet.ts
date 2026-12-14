// R171 (features.flicksMoreSheet): which rows the Flick "..." sheet shows, in order.
/** The order of the rows; which of them shows depends on what the Flick and the switches allow. */
/** saveOn (R187 §20, bg vibeloop4): mediaDownloads AND flicksDownloads, both strictly true. A presentation switch only: the same video can
 *  be saved through the Drop's own menu, and the server's /posts/{pid}/download rules (author's choice, watermark) decide either way. */
export function sheetRows(o: { video: boolean; duetOk: boolean; templateOn: boolean; mine: boolean; saveOn?: boolean; algoOn?: boolean }): string[] {
  return ['why', ...(o.mine ? [] : ['interested', 'not']), ...(o.algoOn ? ['algo'] : []), ...(o.video && o.duetOk && !o.mine ? ['remix'] : []), ...(o.video && o.templateOn ? ['template'] : []), ...(o.saveOn ? ['save'] : []), 'speed', ...(o.mine ? [] : ['report'])];
}
