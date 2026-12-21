// Sun and prayer times for a place (My Day "day times", myDayTimes OFF). astronomy-engine is already in the app (MIT); nothing is fetched.
// Methods named on screen: Fajr 18° and Isha 18° below the horizon (Muslim World League), Asr by the shadow factor (1 standard, 2 Hanafi);
// Rahu kalam from sunrise and sunset (one eighth of the day, by weekday). Times are calculated, not announced by any mosque or temple.
import { Body, Equator, MakeTime, Observer, SearchAltitude, SearchHourAngle, SearchRiseSet } from 'astronomy-engine';

export type DayTimes = { fajr?: Date; sunrise?: Date; dhuhr?: Date; asr?: Date; sunset?: Date; maghrib?: Date; isha?: Date; rahu?: [Date, Date] };
const RAHU_PART = [8, 2, 7, 5, 6, 4, 3];      // Sunday..Saturday: which eighth of the day

/** Midnight-to-midnight search for `day` (local date) at lat/lng. Missing entries: the sun never reaches that angle that day. */
export function dayTimes(day: Date, lat: number, lng: number, asrFactor: 1 | 2 = 1): DayTimes {
  const o = new Observer(lat, lng, 0); const start = MakeTime(new Date(Date.UTC(day.getFullYear(), day.getMonth(), day.getDate()) - lng / 15 * 3_600_000));   // midnight at the place (sun time), whatever the phone's time zone
  const d = (t: any) => (t ? (t.date as Date) : undefined);
  const sunrise = d(SearchRiseSet(Body.Sun, o, +1, start, 1)); const sunset = d(SearchRiseSet(Body.Sun, o, -1, start, 1));
  const noon = d(SearchHourAngle(Body.Sun, o, 0, start, +1)?.time);
  const fajr = d(SearchAltitude(Body.Sun, o, +1, start, 1, -18)); const isha = sunset ? d(SearchAltitude(Body.Sun, o, -1, MakeTime(sunset), 1, -18)) : undefined;
  let asr: Date | undefined;
  if (noon) {      // altitude where shadow = factor × length + noon shadow
    const decl = declinationAt(noon); const z = Math.abs(lat - decl) * Math.PI / 180;
    const alt = Math.atan(1 / (asrFactor + Math.tan(z))) * 180 / Math.PI; asr = d(SearchAltitude(Body.Sun, o, -1, MakeTime(noon), 1, alt));
  }
  const out: DayTimes = { fajr, sunrise, dhuhr: noon ? new Date(noon.getTime() + 60_000) : undefined, asr, sunset, maghrib: sunset, isha };
  if (sunrise && sunset) { const part = (sunset.getTime() - sunrise.getTime()) / 8, k = RAHU_PART[day.getDay()] - 1; out.rahu = [new Date(sunrise.getTime() + part * k), new Date(sunrise.getTime() + part * (k + 1))]; }
  return out;
}

function declinationAt(t: Date): number {
  return Equator(Body.Sun, MakeTime(t), new Observer(0, 0, 0), true, true).dec;
}
