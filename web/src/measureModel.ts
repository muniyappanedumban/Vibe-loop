// Website tracking code and the Ad Library (owner docs: "pixel", "Ad Library"). Both switches OFF unless the server says true. Pure; test/measure.test.ts.
type F = Record<string, unknown> | null | undefined;
export const measureOn = (f: F) => f?.['adworks.measure'] === true;
export const adLibraryOn = (f: F) => f?.['adworks.adLibrary'] === true;
export type Setup = { hasKey: boolean; pixelId?: string | null; events: string[]; attribution: { clickDays: number; viewDays: number; /** goals with a shorter time, set by LoopVib */ goals?: Record<string, { clickDays: number; viewDays: number }> }; /** only while adworks.testEvents is on */ tests?: TestEvent[] };
export type TestEvent = { event: string; eventId: string; value: number; source: string; click: boolean | null; problem: string | null; at: number };
/** What to tell the advertiser about one test event. click: null = it carried no click ID. */
export const testResult = (t: TestEvent) => t.problem ? `Not accepted: ${t.problem}.` : t.click === false ? 'Arrived, but its ad click ID is wrong or too old.'
  : t.click ? 'Arrived, with a working ad click ID.' : 'Arrived, without an ad click ID. That is normal if you didn’t come from an ad.';
export type LibraryAd = { campaignId: string; sponsor: string; verified: boolean; running: boolean; startAt: number | null; endAt: number | null; spendRange: string; impressionsRange: string;
  creatives: { id: string; title?: string; body?: string; media?: { url?: string; kind?: string }[] }[]; targeting: { countries: string[]; adultsOnly: boolean; interests: boolean } };

/** The code for the advertiser's own website. It keeps the click ID from the ad's link for that visit only (sessionStorage) and sends nothing until vibeloopEvent is called. */
export function siteCode(apiUrl: string, pixelId: string): string {
  if (!/^px_[\w-]{4,40}$/.test(pixelId)) return '';      // it goes into a script: nothing but a real ID
  return `<script>
(function () {
  var c = new URLSearchParams(location.search).get('vlclid');
  try { if (c) sessionStorage.setItem('vlclid', c); else c = sessionStorage.getItem('vlclid'); } catch (e) {}
  window.vibeloopEvent = function (event, id, paise) {
    if (id == null || !String(id).trim()) return;
    var i = new Image(); i.referrerPolicy = 'no-referrer';
    i.src = ${JSON.stringify(apiUrl.replace(/\/$/, '') + '/measure/px.gif?p=' + pixelId)} + '&e=' + encodeURIComponent(event) +
      '&eid=' + encodeURIComponent(id) + '&v=' + Math.round(Number(paise) || 0) + (c ? '&vlclid=' + encodeURIComponent(c) : '');
  };
})();
</script>`;
}
/** Who an ad in the library was shown to, in words. */
export const shownTo = (t: LibraryAd['targeting']) => [t.countries.length ? t.countries.map(c => c === 'IN' ? 'India' : c).join(', ') : 'All of India', t.adultsOnly ? 'adults only' : '', t.interests ? 'by interest' : ''].filter(Boolean).join(', ');
