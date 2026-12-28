// In the place of a travel page that can't be shown: what is open for this person is still being read, could not be read (Try again), or the page is closed.
import React from 'react';
import { online } from '../lib/api';
import { type Side, useTravelRead } from '../lib/travel';
import { OffNote } from './OffNote';
import { Header, LoadState, Screen } from './UI';

export function TravelOff({ of, side, title, words }: { of: string; side: Side; title: string; words: string }) {
  const r = useTravelRead(of, side);
  return <Screen><Header title={title} />{r.wait || r.no ? <LoadState loading={!r.no && online()} err={r.no} offline={!online()} onRetry={r.retry} /> : <OffNote text={words} of={[of]} />}</Screen>;
}
