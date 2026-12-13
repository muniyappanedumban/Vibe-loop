// M22 albums: the batch's messages share ref {type:'album', id}; the first one draws the grid, the rest fold into it.
const sameAlbum = (a: any, b: any) => a?.ref?.type === 'album' && b?.ref?.type === 'album' && a.ref.id === b.ref.id;
export const inAlbumAfterFirst = (list: any[], i: number) => i > 0 && sameAlbum(list[i], list[i - 1]);
export const albumRun = (list: any[], i: number) => { const out = [list[i]]; for (let k = i + 1; k < list.length && sameAlbum(list[k], list[i]); k++) out.push(list[k]); return out; };
