// Areas of the app (backend/app/areas.py): pure helpers of the first card on Screen switches and of Scheduled switches.
export type Area = { id: string; name: string; note: string; pages: string[]; always: boolean };
export type AreaSet = Record<string, boolean> | undefined;
export const isOpen = (set: AreaSet, id: string) => set?.[id] !== false;
/** May this one be closed now? The words why not, or ''. */
export const whyNot = (list: Area[], set: AreaSet, id: string, least: number): string => {
  if (list.find(a => a.id === id)?.always) return 'Help, blocks and people’s rights are always there';
  return isOpen(set, id) && list.filter(a => isOpen(set, a.id)).length <= least ? `${least} parts have to stay open` : '';
};
export const areaOfPage = (list: Area[], page: string) => list.find(a => a.pages.includes(page));
export const areaSchedule = (id: string) => 'area:' + id;
