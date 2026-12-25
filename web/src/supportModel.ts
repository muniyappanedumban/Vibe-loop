// R67 part 2 (web): Ads Manager support tickets on the existing support desk (support_desk.py + Speak Up list). Pure, tested.
export const CATS = [['ads_billing', 'Ads billing, wallet or invoices'], ['payment', 'A payment'], ['technical', 'Something isn’t working'], ['account', 'My account'], ['feedback', 'Feedback']] as const;
export type Ticket = { id: string; ticket: string; status: string; mergedInto?: string | null; subject?: string; category: string; at: number; updatedAt: number; details?: string;
  updates?: { at: number; status?: string; message?: string }[]; conversation?: { at: number; from?: string; text?: string }[]; /** asked from the page of one ad (ads_help) */ campaign?: { id: string; name: string } };
const LABEL: Record<string, string> = { open: 'Open', reviewing: 'Being looked at', assigned: 'Assigned', waiting: 'Waiting for you', escalated: 'Escalated', actioned: 'Resolved', closed: 'Closed', reopened: 'Reopened' };
export const statusLabel = (s: string) => LABEL[s] ?? s.replace(/_/g, ' ');
export const canReply = (t: Ticket) => t.status !== 'closed' && !t.mergedInto;      // a merged ticket continues in the other one (server 409)
export const canReopen = (t: Ticket) => t.status === 'actioned' || t.status === 'closed';
/** Server limits (support_desk.NewIn): subject 4–120, details 10–2000. Returns the first problem, or null. */
export function ticketProblem(subject: string, details: string): string | null {
  if (subject.trim().length < 4) return 'Give it a short subject (at least 4 characters).';
  if (details.trim().length < 10) return 'Tell us what happened (at least 10 characters).';
  return null;
}
/** One timeline: public status updates and the messages, oldest first. */
export function timeline(t: Ticket): { at: number; who: string; text: string }[] {
  const ups = (t.updates ?? []).filter(u => u.message).map(u => ({ at: u.at, who: 'LoopVib', text: u.message! }));
  const msgs = (t.conversation ?? []).filter(m => m.text).map(m => ({ at: m.at, who: m.from === 'user' ? 'You' : 'LoopVib support', text: m.text! }));
  return [...ups, ...msgs].sort((a, b) => a.at - b.at);
}
