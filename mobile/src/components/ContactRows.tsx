// The checked ways to reach LoopVib (GET /support/contacts: only what an admin filled in and marked as verified). One row each; a tap opens mail, the phone or the page.
// Help (Hub.tsx) and "Help by RAJI" (RjiAi.tsx) show the same rows.
import React from 'react';
import { Linking } from 'react-native';
import { t as $t } from '../lib/config';
import { Row } from './UI';

const K = 'app.components.ContactRows.';
export type Channels = Record<string, { email?: string; phone?: string; url?: string; hours?: string }>;
const named = (k: string): string => ({
  hush: 'Hush', glow: 'Glow', professional: $t(K + 'professional', 'Professional'), grievance: $t(K + 'grievance', 'Grievance'), general: $t(K + 'general', 'General'), privacy: $t(K + 'privacy', 'Privacy'),
  business: $t(K + 'business', 'Business'), messaging_calls: $t(K + 'calls', 'Messages and calls'), account_privacy: $t(K + 'account', 'Account privacy'), content_creator: $t(K + 'creators', 'Creators'),
  moderation: $t(K + 'moderation', 'Moderation'), website: $t(K + 'website', 'Website') } as Record<string, string>)[k] ?? k;

export function ContactRows({ channels }: { channels: Channels }) {
  return <>{Object.entries(channels).map(([k, c]) => {
    const open = c.email ? `mailto:${c.email}` : c.phone ? `tel:${c.phone.replace(/\s/g, '')}` : c.url;
    return <Row key={k} icon="send" title={named(k)} sub={[c.email, c.phone, c.hours].filter(Boolean).join(' · ')} onPress={open ? () => { Linking.openURL(open).catch(() => {}); } : undefined} />;
  })}</>;
}
