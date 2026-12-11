// R187 section 19 (bg vibeloop4): replacing a posted Drop's photos or videos keeps the post and makes a new media version
// (server: post_versions.py, features.postVersions, strictly true). Pure: no network, no React.

/** Whether the edit changes the media list: a new file (no url yet), one removed, or another order. */
export function mediaChanged(before: readonly string[], after: readonly ({ url?: string } | null | undefined)[]): boolean {
  if (after.length !== before.length) return true;
  return after.some((x, i) => !x?.url || x.url !== before[i]);
}

/** The words shown next to the time on a Drop whose media was replaced ("" when it never was). */
export const mediaUpdatedLabel = (canvas: { mediaVersion?: { n?: number } } | null | undefined): string =>
  (canvas?.mediaVersion?.n ?? 1) > 1 ? 'Media updated' : '';

export const VERSION_NOTICE = 'Changing the photos or videos makes a new version of this Drop. Its likes, comments and link stay; people will see “Media updated”. You can see earlier versions later.';
