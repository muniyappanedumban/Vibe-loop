// All runtime configuration in one place. Values come from Vite env vars (public — never put secrets here).
const env = import.meta.env;
const clean = (v?: string) => (v ?? '').trim().replace(/\/$/, '');

export const config = {
  siteUrl: clean(env.VITE_SITE_URL),
  deployEnv: (env.VITE_DEPLOY_ENV || 'development') as 'production' | 'staging' | 'development',
  apiBaseUrl: clean(env.VITE_API_BASE_URL),
  contactEndpoint: clean(env.VITE_CONTACT_ENDPOINT),
  announcement: (env.VITE_ANNOUNCEMENT ?? '').trim(),
  announcementHref: (env.VITE_ANNOUNCEMENT_HREF ?? '').trim(),
  analyticsEndpoint: clean(env.VITE_ANALYTICS_ENDPOINT),
  supportEmail: (env.VITE_SUPPORT_EMAIL ?? '').trim(),
  /** The signed-in web app (Expo web build), e.g. https://admin.vibeloop.dendoadd.in/app — empty hides the web links. */
  webAppUrl: clean(env.VITE_WEB_APP_URL),
  /** Adforge (Ads Manager) on the web. Defaults to <web app origin>/ads/ — the portal is served beside the web app; empty hides the link. */
  adsManagerUrl: clean(env.VITE_ADS_MANAGER_URL) || (clean(env.VITE_WEB_APP_URL) ? new URL('/ads/', clean(env.VITE_WEB_APP_URL)).href : ''),
};

export const isAuthConnected = () => Boolean(config.apiBaseUrl);
export const isContactConnected = () => Boolean(config.contactEndpoint);
export const webAppLink = (space: 'hush' | 'glow') => (config.webAppUrl ? `${config.webAppUrl}/?space=${space}` : '');
