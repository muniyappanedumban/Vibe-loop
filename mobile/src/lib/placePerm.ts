// Owner's phone, 14 Dec: on Android, asking for a permission opens a window of the phone's own even when the answer is already yes,
// so the app pauses and resumes (it looked like the app blinking). Look first; ask only when there is something to answer.
type Perm = { granted: boolean; status?: string; canAskAgain?: boolean };
type Api = { getForegroundPermissionsAsync: () => Promise<Perm>; requestForegroundPermissionsAsync: () => Promise<Perm> };
/** The location permission as it stands, asked for only if it is not given yet. Call it from a tap, never from an "app is active" effect. */
export async function askPlace(api: Api): Promise<Perm> {
  const now = await api.getForegroundPermissionsAsync().catch(() => null);
  return now?.granted ? now : api.requestForegroundPermissionsAsync();
}
