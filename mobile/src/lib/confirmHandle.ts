/** A typed @ID confirms, by the server's own rule (POST /me/delete): spaces around it, the @ and capitals don't matter. */
const plain = (s: string) => s.trim().replace(/^@+/, '').toLowerCase();
export const confirmsHandle = (typed: string, handle: string): boolean => plain(handle) !== '' && plain(typed) === plain(handle);
