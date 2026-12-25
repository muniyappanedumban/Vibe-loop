/** Which language a person speaks to RAJI in, and what to do when this phone can't hear it yet. Rules only (test/speechLang.test.ts); the questions are in lib/hearHelp.ts. */
/** The languages RAJI can be spoken to in, each in its own letters. RAJI settings, "Talk to RAJI" and "Hold to talk" share this one list. */
export const RAJI_LANGS: [string, string][] = [['en-IN', 'English'], ['hi-IN', 'हिन्दी'], ['ta-IN', 'தமிழ்'], ['te-IN', 'తెలుగు'], ['kn-IN', 'ಕನ್ನಡ'], ['ml-IN', 'മലയാളം'], ['mr-IN', 'मराठी'], ['bn-IN', 'বাংলা'], ['gu-IN', 'ગુજરાતી'], ['pa-IN', 'ਪੰਜਾਬੀ'], ['or-IN', 'ଓଡ଼ିଆ']];
const known = (lang: string) => RAJI_LANGS.find(([c]) => c === lang);
/** What the person chose in RAJI settings comes first. English is only what everybody starts with, so it gives way to the language the app is shown in. */
export const speakLang = (mine: string | null | undefined, shown: string): string => mine && mine !== 'en-IN' ? mine : known(`${shown}-IN`) ? `${shown}-IN` : 'en-IN';
export const langName = (lang: string): string | null => known(lang)?.[1] ?? null;

export type Deaf = 'language' | 'microphone';
/** Why the phone gave up listening. Null: a pause, a noise or a busy microphone, after which listening simply goes on. */
export const deafOf = (code: unknown): Deaf | null => code === 'not-allowed' ? 'microphone' : code === 'language-not-supported' || code === 'service-not-allowed' ? 'language' : null;
/** Android 13 and newer gets a language by itself, an iPhone has a page for it, an older Android has neither. */
export const wayOn = (os: string, version: number): 'get' | 'settings' | 'type' => os === 'android' && version >= 33 ? 'get' : os === 'ios' ? 'settings' : 'type';
export const gotLang = (status: unknown): 'ready' | 'soon' | 'no' => status === 'download_success' ? 'ready' : status === 'opened_dialog' || status === 'download_scheduled' ? 'soon' : 'no';
