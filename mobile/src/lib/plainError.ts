// R190 (vibeloop2 design check): the server's bare framework words never reach a person. Anything else passes through.
const RAW: Record<string, string> = {
  'not found': "This isn't available right now.",
  'method not allowed': "This can't be done here right now.",
  'not enabled': "This isn't switched on right now.",
  'not available': "This isn't available right now.",
  'internal server error': 'Something went wrong on our side. Try again in a moment.',
};
export const plainError = (msg: string): string => RAW[msg.trim().toLowerCase()] ?? msg;
