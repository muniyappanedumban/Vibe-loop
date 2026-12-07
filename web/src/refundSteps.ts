// R113: a refund request's progress as ordered steps, from the statuses /me/refund-requests really returns
// (backend refund_requests.rj): requested (finance reviewing) | approved | rejected | refunded | failed. Nothing else is invented;
// an unknown status shows as the current step after "Requested".
export type StepState = 'done' | 'current' | 'todo' | 'stopped';
export interface Step { key: string; label: string; state: StepState }

export function refundSteps(status: string): Step[] {
  const s = (k: string, label: string, state: StepState): Step => ({ key: k, label, state });
  switch (status) {
    case 'requested': return [s('requested', 'Requested · finance reviewing', 'current'), s('decision', 'Approved or not', 'todo'), s('refunded', 'Refunded', 'todo')];
    case 'approved': return [s('requested', 'Requested', 'done'), s('approved', 'Approved', 'done'), s('refunded', 'Refund on its way', 'current')];
    case 'refunded': return [s('requested', 'Requested', 'done'), s('approved', 'Approved', 'done'), s('refunded', 'Refunded', 'done')];
    case 'rejected': return [s('requested', 'Requested', 'done'), s('rejected', 'Not approved', 'stopped')];
    case 'failed': return [s('requested', 'Requested', 'done'), s('approved', 'Approved', 'done'), s('failed', 'Refund failed — contact support', 'stopped')];
    default: return [s('requested', 'Requested', 'done'), s(status, status.replace(/_/g, ' '), 'current')];
  }
}
