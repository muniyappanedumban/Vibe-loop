// R113: a refund request's progress as ordered steps, from the statuses /me/refund-requests really returns
// (backend refund_requests.rj): requested (finance reviewing) | approved | rejected | refunded | failed. Nothing else is invented;
// an unknown status shows as the current step after "Requested".
export type StepState = 'done' | 'current' | 'todo' | 'stopped';
export interface Step { key: string; label: string; state: StepState }

/** amount: what goes back, when the team has decided it (it can be a part). */
export function refundSteps(status: string, amount?: string): Step[] {
  const s = (k: string, label: string, state: StepState): Step => ({ key: k, label, state });
  switch (status) {
    case 'requested': return [s('requested', 'Requested, our team is looking at it', 'current'), s('decision', 'Approved or not', 'todo'), s('refunded', 'Refunded', 'todo')];
    case 'approved': return [s('requested', 'Requested', 'done'), s('approved', 'Approved', 'done'), s('refunded', amount ? `${amount} on its way back to you` : 'On its way back to you', 'current')];
    case 'refunded': return [s('requested', 'Requested', 'done'), s('approved', 'Approved', 'done'), s('refunded', 'Refunded', 'done')];
    case 'rejected': return [s('requested', 'Requested', 'done'), s('rejected', 'Not approved', 'stopped')];
    case 'failed': return [s('requested', 'Requested', 'done'), s('approved', 'Approved', 'done'), s('failed', 'Sending it back didn’t work. Our team is on it', 'stopped')];
    default: return [s('requested', 'Requested', 'done'), s(status, status.replace(/_/g, ' '), 'current')];
  }
}
