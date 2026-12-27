// Tabs side by side: may they stay in one row? On a narrow phone a long word (Tamil, Malayalam) would be broken or cut, so they stand two in a row instead. Pure (tested).
export const tabRows = (labels: readonly string[], width: number, scale = 1): boolean => {
  const each = (width - 56) / Math.max(1, labels.length) - 20;      // the page's edge and the track; the space inside a tab
  return labels.length > 1 && labels.some(l => l.split(/\s+/).some(w => [...w].length * 7 * Math.min(1.4, Math.max(1, scale)) > each));
};
