// R138 Emergency info (owner confirmed with the legal/store changes, R139). Optional, the person's own, deletable. No ID document, ever.
export type Contact = { name: string; relation: string; phone: string };
export type EmergencyInfo = { contacts: Contact[]; bloodGroup?: string | null; medicalNotes?: string | null; city?: string | null; consentVersion?: string; updatedAt?: number };
export const BLOOD = ['A+', 'A-', 'B+', 'B-', 'AB+', 'AB-', 'O+', 'O-'];
export const CALL_112 = 'In danger now? Call 112. VibeLoop is not an emergency service.';
export const NOTICE = 'This is optional. We keep only what you type here, encrypted and apart from everything else. No one at VibeLoop can see it, except two senior staff together in a real emergency (risk to life, a missing person, child safety or a medical emergency), for 15 minutes. Every time it is opened you are told who opened it, when and why. You can delete it at any time.';
/** Checks before sending; the server checks again. Returns the first problem or null. */
export function infoProblem(i: EmergencyInfo): string | null {
  if (i.contacts.length > 2) return 'Add up to 2 emergency contacts.';
  for (const c of i.contacts) { if (c.name.trim().length < 2) return 'Add the contact’s name.'; if (!c.relation.trim()) return 'Add how you know this contact, for example father or friend.'; if (!/^\+?\d{10,13}$/.test(c.phone.replace(/[\s-]/g, ''))) return 'Add the contact’s 10-digit mobile number.'; }
  if (i.bloodGroup && !BLOOD.includes(i.bloodGroup)) return 'Choose a blood group from the list.';
  if ((i.medicalNotes ?? '').length > 300) return 'Medical notes can be up to 300 letters.';
  if (!i.contacts.length && !i.bloodGroup && !(i.medicalNotes ?? '').trim()) return 'Add at least one emergency contact, or your blood group, or a medical note.';
  return null;
}
export type Opening = { id: string; by: string; reason: string; at: number; minutes: number };
/** The staff role, never a name and never the info itself. */
export const openingLine = (o: Opening) => `By VibeLoop staff${o.by === 'staff' ? '' : ` (${o.by.replace(/_/g, ' ')})`}. Reason: ${o.reason.replace(/_/g, ' ')}. For up to ${o.minutes} minutes.`;
export const isInfo = (x: any): x is EmergencyInfo => !!x && Array.isArray(x.contacts) && x.contacts.length <= 2 && !('idDocument' in x) && !('passport' in x);
