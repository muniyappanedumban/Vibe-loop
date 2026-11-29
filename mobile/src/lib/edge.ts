import { useSession } from './api';
import { setEdgeFor, type EdgeKind } from './edgeCore';
/** Block, restrict, follow …: see lib/edgeCore. */
export const setEdge = (post: Parameters<typeof setEdgeFor>[1], kind: EdgeKind, id: string, want: boolean) => setEdgeFor(() => useSession.getState().activeId, post, kind, id, want);
