/** The Blinks the app shows before anything has loaded (store/useSocial) are s1, s2 …; every Blink of a person has a longer id (the server's s_…, the app's own), and its view is reported. */
export const isDemoBlink = (id: string) => /^s\d+$/.test(id);
