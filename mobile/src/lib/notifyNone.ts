// A browser has no phone notifications: every caller already stops on the web before it uses them. On the web these five files get this small
// file in place of expo-notifications (scripts/babel-lazy-pages.js), so the library isn't in the first download. The phone app is unchanged.
const no = async () => ({ granted: false, canAskAgain: false, status: 'denied' });
export const setNotificationHandler = () => {}, addNotificationResponseReceivedListener = () => ({ remove() {} });
export const getPermissionsAsync = no, requestPermissionsAsync = no;
export const getLastNotificationResponseAsync = async () => null, getAllScheduledNotificationsAsync = async () => [];
export const cancelScheduledNotificationAsync = async () => {}, dismissAllNotificationsAsync = async () => {}, setNotificationCategoryAsync = async () => null;
/** Asking for one of these on the web is a mistake: say so, as the library does. */
const cannot = async () => { throw new Error('Notifications are not available in a browser'); };
export const scheduleNotificationAsync = cannot, setNotificationChannelAsync = cannot, getExpoPushTokenAsync = cannot, getDevicePushTokenAsync = cannot;
export const SchedulableTriggerInputTypes = { DATE: 'date', WEEKLY: 'weekly' }, AndroidImportance = { HIGH: 6, DEFAULT: 5 };
