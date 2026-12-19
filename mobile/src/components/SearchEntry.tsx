// R187 §3: the way into search from a place in the app; shown only while features.unifiedSearch is on (nothing at all when off).
import { TourSpot } from './Tour';
import React from 'react';
import { t as $t, useConfig } from '../lib/config';
import { openSearch, type From } from '../lib/searchFrom';
import { IconBtn } from './UI';

export function SearchEntry({ navigation, from, who, dark }: { navigation: any; from: From; who?: { id: string; name?: string }; dark?: boolean }) {
  const on = useConfig(s => (s.cfg.features as any).unifiedSearch === true);
  if (!on) return null;
  const b = <IconBtn name="search" dark={dark} label={$t('app.components.SearchEntry.label', 'Search')} onPress={() => openSearch(navigation, from, who)} />;
  return from === 'home' ? <TourSpot id="glow.search">{b}</TourSpot> : b;
}
