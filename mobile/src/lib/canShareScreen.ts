/** Where a screen can be shared today. Android 10 and newer refuse it without a special service, and an iPhone needs an app extension: the app has neither. Pure. */
export const canShareScreen = (os: string, version: number | string) => os === 'web' || (os === 'android' && Number(version) < 29);
