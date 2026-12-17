/** Opens the one page every payment ends on (PaymentResult) for an order that was just made. */
export function openPaymentResult(orderId: string) {
  try { require('../../App').navRef?.navigate?.('PaymentResult', { orderId }); } catch { /* navigator not mounted */ }
}
