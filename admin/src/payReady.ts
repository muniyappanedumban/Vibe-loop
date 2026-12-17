/* What the Payments card needs for each payment company. Field names are those of the server's key store (routes_integrations.SPEC). */
export type Gateway = { name: string; set: boolean; webhookSet: boolean; mode: string | null; source: string | null; on: boolean; active: boolean; first: boolean; newKeys: boolean; missing: string[] };
type Spec = { label: string; fields: [string, string, boolean][]; needs: string[]; hook: string };
export const GATEWAYS: Record<string, Spec> = {
  razorpay: { label: 'Razorpay', fields: [['keyId', 'Key ID', false], ['keySecret', 'Key secret', true], ['webhookSecret', 'Webhook secret (optional)', true]], needs: ['keyId', 'keySecret'], hook: 'Event: payment_link.paid. The webhook secret you choose there goes into the field above.' },
  cashfree: { label: 'Cashfree', fields: [['appId', 'App ID', false], ['secretKey', 'Secret key', true]], needs: ['appId', 'secretKey'], hook: 'Choose the payment link events.' },
  phonepe: { label: 'PhonePe', fields: [['clientId', 'Client ID', false], ['clientVersion', 'Client version', false], ['clientSecret', 'Client secret', true], ['webhookSecret', 'Webhook username:password (optional)', true]], needs: ['clientId', 'clientSecret'], hook: 'Choose SHA and enter the same username:password above.' },
  paytm: { label: 'Paytm', fields: [['mid', 'Merchant ID (MID)', false], ['merchantKey', 'Merchant key', true], ['website', 'Website name (optional)', false]], needs: ['mid', 'merchantKey'], hook: '' },
  payu: { label: 'PayU', fields: [['merchantKey', 'Merchant key', false], ['salt', 'Salt (v2)', true]], needs: ['merchantKey', 'salt'], hook: '' },
};

/** What was typed, ready to save; null when nothing was. Empty fields keep what is saved. */
export function keysBody(name: string, v: Record<string, string>, test: boolean): Record<string, string> | null {
  const typed = Object.fromEntries(Object.entries(v).map(([k, x]) => [k, x.trim()]).filter(([, x]) => x));
  if (!Object.keys(typed).length) return null;
  return { ...typed, mode: name === 'razorpay' ? (typed.keyId?.startsWith('rzp_test_') ? 'test' : 'live') : test ? 'test' : 'live' };
}

export const stateOf = (g: Gateway): string => g.first ? '· on' : g.active ? '· second' : g.newKeys ? '· new keys' : g.set ? (g.mode === 'test' ? '· test keys' : '· keys saved') : '';
