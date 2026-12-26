// RAJI Outreach leads inside the Ads Manager Leads screen. Read from GET /rji/outreach/leads;
// the server answers 404 while rjiOutreach is OFF, and then nothing shows here.
import { t as $t } from '../lib/config';
import React, { useEffect, useState } from 'react';
import { Text } from 'react-native';
import { S, T } from '../theme/tokens';
import {  } from '../components/UI';
import { Card } from '../components/CompactCard';
import { moduleCall } from '../lib/api';
const call = moduleCall('ads');   // X-Module: ads on every Ads Manager call (adsManagerApp)
import { dayText } from './readModel';

export type OutreachLead = { id: string; name: string; handle: string; sentAt: number; stage: 'replied' | 'waiting' | 'stopped' };
export const OUTREACH_STAGE: Record<OutreachLead['stage'], string> = { replied: 'Replied', waiting: 'Waiting', stopped: 'Stopped offers' };
export const loadOutreachLeads = () => call<{ items: OutreachLead[] }>('GET', '/rji/outreach/leads');

export function OutreachLeads() {
  const [items, setItems] = useState<OutreachLead[] | null>(null);
  useEffect(() => { let live = true; loadOutreachLeads().then(r => { if (live) setItems(r.items); }).catch(() => { if (live) setItems(null); }); return () => { live = false; }; }, []);
  if (!items) return null;
  return <Card style={{ marginBottom: S.md }}>
    <Text style={T.h3}>{$t("app.ads.outreachLeads.raji_outreach", "RAJI Outreach")}</Text>
    {!items.length ? <Text style={T.small}>{$t("app.ads.outreachLeads.nobody_reached_yet", "Nobody reached yet.")}</Text> : items.map(l =>
      <Text key={l.id} style={T.body}>{l.name} {l.handle} · {dayText(l.sentAt)} · {OUTREACH_STAGE[l.stage] ?? l.stage}</Text>)}
  </Card>;
}
