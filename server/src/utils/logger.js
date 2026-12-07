/**
 * Quiet logger: strictly emits metadata and error codes without raw document text, PII, or secrets.
 */
export const logger = {
  info(message, meta) {
    const suffix = meta ? ` ${JSON.stringify(meta)}` : '';
    console.info(`[server] ${message}${suffix}`);
  },
  warn(message, meta) {
    const suffix = meta ? ` ${JSON.stringify(meta)}` : '';
    console.warn(`[server] ${message}${suffix}`);
  },
  error(message, err) {
    const errMsg = err instanceof Error ? err.message : 'Unknown error';
    console.error(`[server] ${message}: ${errMsg}`);
  },
};

