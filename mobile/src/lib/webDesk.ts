/** Owner 15 Dec: the WhatsApp-Web layout rules (features.webDesk, OFF). Plain logic, used by chat/WebDesk.tsx. */
export const DESK_MIN = 1000;
export function isDesk(os: string, width: number, on: boolean) { return os === 'web' && on && width >= DESK_MIN; }
/** The list keeps its own navigation, except opening a chat: that fills the right side instead of a new page. */
export function deskNav(navigation: any, open: (id: string | null) => void) {
  const nav = Object.create(navigation);
  nav.navigate = (name: any, params?: any) => (name === 'ChatRoom' && params?.id ? open(params.id) : navigation.navigate(name, params));
  nav.goBack = () => open(null);   // the back arrow in the right side closes the chat, it doesn't leave the page
  return nav;
}

