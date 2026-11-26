/// <reference types="vite/client" />
interface ImportMetaEnv {
  readonly VITE_SITE_URL?: string;
  readonly VITE_DEPLOY_ENV?: string;
  readonly VITE_API_BASE_URL?: string;
  readonly VITE_CONTACT_ENDPOINT?: string;
  readonly VITE_ANNOUNCEMENT?: string;
  readonly VITE_ANNOUNCEMENT_HREF?: string;
  readonly VITE_ANALYTICS_ENDPOINT?: string;
  readonly VITE_SUPPORT_EMAIL?: string;
}
