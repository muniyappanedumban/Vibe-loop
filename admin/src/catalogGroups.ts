/* Feature catalogue (owner 13 Dec): the 100 modules shown in sub-sections instead of one flat list. Only the grouping lives here;
   module names and switches come from the server. Every module number 1..100 sits in exactly one group (test/catalogGroups.test.ts). */
export const CATALOG_GROUPS: [string, number[]][] = [
  ['Look and themes', [1, 2, 3, 4, 5, 6, 7, 8, 9, 10, 57]],
  ['Navigation and home', [12, 13, 54, 55, 94]],
  ['Profile and contacts', [14, 15, 95]],
  ['Chats and messages', [16, 17, 18, 19, 20, 21, 22, 28, 29, 31, 53]],
  ['Calls', [33, 34]],
  ['Feed, discovery and creators', [32, 47, 48, 49, 50, 51, 83, 98, 99]],
  ['Privacy, security and safety', [26, 27, 30, 43, 67, 74, 91, 92]],
  ['Notifications and focus', [24, 25, 86, 100]],
  ['Storage, files and backups', [23, 44, 45, 46, 52, 90]],
  ['Everyday tools', [35, 36, 37, 38, 84, 85, 87, 97]],
  ['AI and languages', [39, 40, 71]],
  ['Accessibility', [11, 72, 93]],
  ['Money', [41, 42, 68, 79, 96]],
  ['Admin controls', [56, 58, 59, 60, 61, 62, 63, 64, 65, 66, 69, 70, 73, 75, 76, 77, 78, 80, 81, 82, 88, 89]],
];
const GROUP_OF: Record<number, string> = {};
for (const [g, ns] of CATALOG_GROUPS) for (const n of ns) GROUP_OF[n] = g;
/** "M007" → its group name ('' when the key is not a module key). */
export const catalogGroupOf = (key: string): string => GROUP_OF[Number(key.slice(1))] ?? '';
