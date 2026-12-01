/** Short, screenshot-safe crash code for the error screen: error name + first 120 chars, links and emails masked. */
export const errCode = (e: unknown) => { const x = e as Error | null; return `${x?.name || 'Error'}: ${String(x?.message ?? '').replace(/https?:\/\/\S+/g, '<url>').replace(/[\w.+-]+@[\w-]+\.[\w.]+/g, '<email>').slice(0, 120)}`; };
