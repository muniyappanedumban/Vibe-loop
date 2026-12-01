// R44 #10 chatbot = the existing Saathi (backend/app/assistant.py: rule-based over help pages; no paid AI).
// The app shows it only when features.chatbot is exactly true (new master switch, OFF by default); the server also refuses while off.
export const chatbotOn = (features: Record<string, unknown>) => features.chatbot === true;
export type SaathiReply = { text: string; articles?: { slug: string; title: string }[]; actions?: { label: string; route: string }[]; offerHandover?: boolean; label?: string };
export type Line = { from: 'user' | 'saathi'; text: string; articles?: SaathiReply['articles']; actions?: SaathiReply['actions']; offerHandover?: boolean; notSent?: boolean };
/** Only routes the app knows may be followed from a reply (no free navigation from server text). */
export const SAFE_ROUTES = new Set(['SpeakUp', 'ContactSupport', 'HelpArticle']);
export const followable = (a: { route: string }) => SAFE_ROUTES.has(a.route);
