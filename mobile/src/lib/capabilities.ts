/** What the server says it can do (app-config.capabilities). Unknown, missing or older server = no. */
export type Capability = 'deactivate';
export const canServer = (cfg: unknown, k: Capability): boolean => {
  const c = (cfg as any)?.capabilities;
  return !!c && typeof c === 'object' && Object.prototype.hasOwnProperty.call(c, k) && c[k] === true;
};
