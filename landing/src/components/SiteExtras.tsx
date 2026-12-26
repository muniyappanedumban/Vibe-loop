/* Owner 22 Dec, "admin control based": a language picker (landingLanguages) and a people count (landingCounter). Both OFF.
   The picker lists only languages staff marked as native-reviewed. The count is rounded down to thousands and hidden below 1,000. */
import { useEffect, useState } from 'react';
import { config } from '../config';
import { LANG_KEY, reviewedLangs, siteLang, type SiteLook } from '../lib/siteLook';

const NAMES: Record<string, string> = { en: 'English', ta: 'தமிழ்', hi: 'हिन्दी', te: 'తెలుగు', kn: 'ಕನ್ನಡ', ml: 'മലയാളം', bn: 'বাংলা', mr: 'मराठी', gu: 'ગુજરાતી', pa: 'ਪੰਜਾਬੀ', or: 'ଓଡ଼ିଆ' };

export function LangPicker({ look }: { look: SiteLook | null }) {
  const langs = reviewedLangs(look);
  if (!langs.length) return null;
  const pick = (c: string) => { try { localStorage.setItem(LANG_KEY, c); } catch { /* private mode */ } location.reload(); };
  return <label className="lang-pick">Website language{' '}
    <select value={siteLang(look)} onChange={e => pick(e.target.value)}>
      {['en', ...langs].map(c => <option key={c} value={c} lang={c}>{NAMES[c] || c}</option>)}
    </select>
  </label>;
}

export function PeopleCount({ look }: { look: SiteLook | null }) {
  const on = look?.live?.landingCounter === true;
  const [n, setN] = useState<number | null>(null);
  useEffect(() => { if (!on || !config.apiBaseUrl) return; let live = true;
    fetch(`${config.apiBaseUrl}/public/member-count`, { credentials: 'omit' }).then(r => (r.ok ? r.json() : null)).then(j => { if (live && typeof j?.members === 'number') setN(j.members); }).catch(() => undefined);
    return () => { live = false; }; }, [on]);
  if (!on || !n) return null;
  return <p className="people-count">{n.toLocaleString('en-IN')}+ people on LoopVib</p>;
}
