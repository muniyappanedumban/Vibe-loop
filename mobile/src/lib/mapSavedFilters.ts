// Saved map filters kept on this phone (features.mapSavedFilters, 28 Dec). Same pattern as offlineMap: one key, a JSON list, never sent.
import AsyncStorage from '@react-native-async-storage/async-storage';
import { MapFilter, SavedFilter, savedFrom, withSaved, withoutSaved } from './cityMap';
const KEY = 'vibemap.savedFilters.v1';
export const savedFilters = async (): Promise<SavedFilter[]> => savedFrom(await AsyncStorage.getItem(KEY).catch(() => null));
const keep = async (all: SavedFilter[]) => { await AsyncStorage.setItem(KEY, JSON.stringify(all)); return all; };
export const saveFilter = async (layer: string, flt: MapFilter) => keep(withSaved(await savedFilters(), layer, flt, Date.now()));
export const dropFilter = async (layer: string, flt: MapFilter) => keep(withoutSaved(await savedFilters(), layer, flt));
