// Home, Work and other places of one person (server my_places.py, switch myPlaces OFF) and the background for the movable pin (pinMove OFF). Asked when a picker opens, kept in memory only.
import { create } from 'zustand';
import { call, useSession } from './api';

export type Kind = 'home' | 'work' | 'other';
export type MyPlace = { id: string; kind: Kind; name: string; lat: number; lng: number; from: 'mine' | 'shop' };
export type MyPlaces = { open: boolean; max: number; items: MyPlace[]; map: { url: string; credit?: string } | null };
export const useMyPlaces = create<{ of: string | null; d: MyPlaces | null }>(() => ({ of: null, d: null }));
const put = (of: string | null, d: MyPlaces) => { if (useSession.getState().activeId === of) useMyPlaces.setState({ of, d }); };
export const loadPlaces = async () => { const of = useSession.getState().activeId; const d = await call<MyPlaces>('GET', '/me/places').catch(() => null); if (d) put(of, d); };
export const keepPlace = async (b: { kind: Kind; name: string; lat: number; lng: number }) => { const of = useSession.getState().activeId; put(of, await call<MyPlaces>('PUT', '/me/places', b)); };
export const dropPlace = async (id: string) => { const of = useSession.getState().activeId; put(of, await call<MyPlaces>('DELETE', `/me/places/${encodeURIComponent(id)}`)); };
