// Arriving at a booked visit (server: backend/app/shop_arrive.py; switches arriveSpots and bookingWay, OFF). Pure.
import type { By, Way } from './tripRoute';

export type Spot = { lat: number; lng: number; note: string };
export type SpotKey = 'entrance' | 'parking' | 'pickup';
export const SPOTS: SpotKey[] = ['entrance', 'parking', 'pickup'];
/** What a coming booking shows its customer more; empty while both parts are off. */
export type Visit = { spots?: Partial<Record<SpotKey, Spot>>; goal?: { lat: number; lng: number }; way?: { by: By; min: number; km: number; leaveAt: number } };

/** The way as the booking takes it: whole minutes, at least one, no line and no start. */
export const wayBody = (w: Pick<Way, 'min' | 'km'>, by: By) => ({ by, min: Math.min(1440, Math.max(1, Math.ceil(w.min))), km: Math.min(2000, Math.max(0, w.km)) });
/** Is it time already? Said instead of an hour that has passed. */
export const leaveNow = (leaveAt: number, now: number): boolean => leaveAt <= now;
