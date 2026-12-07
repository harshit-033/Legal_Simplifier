/**
 * Ephemeral in-memory store used for zero_retention documents (and when MongoDB is offline).
 * Never written to disk.
 */
const documentsById = new Map();
const runsByDocId = new Map();

export const ephemeralStore = {
  saveDocument(id, docPayload) {
    documentsById.set(String(id), docPayload);
  },
  getDocument(id) {
    return documentsById.get(String(id)) ?? null;
  },
  saveClauseRuns(docId, runs) {
    runsByDocId.set(String(docId), runs);
  },
  getClauseRuns(docId) {
    return runsByDocId.get(String(docId)) ?? [];
  },
  deleteDocument(id) {
    const key = String(id);
    documentsById.delete(key);
    runsByDocId.delete(key);
  },
  clearAll() {
    documentsById.clear();
    runsByDocId.clear();
  },
};

