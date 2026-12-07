import crypto from 'node:crypto';
import { Router } from 'express';
import mongoose from 'mongoose';
import multer from 'multer';
import { env } from '../config/env.js';
import { ClauseRunModel } from '../models/ClauseRun.js';
import { buildDocumentRecordPayload, DocumentModel } from '../models/Document.js';
import { ephemeralStore } from '../services/ephemeralStore.js';
import { parseFileWithNlp, processTextWithNlp } from '../services/nlpClient.js';
import { processClause } from '../services/pipeline.js';
import { logger } from '../utils/logger.js';

const upload = multer({
  storage: multer.memoryStorage(),
  limits: { fileSize: env.maxUploadBytes },
});

const VALID_MODES = new Set(['plain', 'verify_only', 'full']);

export const documentsRouter = Router();

function sanitizeUploadClauses(clauses = []) {
  return clauses.map(({ raw_text: _raw, ...rest }) => ({
    ...rest,
    masked_text: rest.masked_text ?? rest.redacted_text ?? '',
  }));
}

function rehydrateText(text, tokenMap) {
  if (!text || !tokenMap) return text;
  let output = text;
  for (const [token, original] of Object.entries(tokenMap)) {
    output = output.split(token).join(original);
  }
  return output;
}

documentsRouter.get('/health', (_req, res) => {
  res.json({
    status: 'ok',
    service: 'server',
    generator: { provider: env.generator.provider, model: env.generator.model },
    judge: { provider: env.judge.provider, model: env.judge.model },
    mongoConnected: mongoose.connection.readyState === 1,
  });
});

async function saveUploadedDocument(nlpResult, zeroRetention) {
  const dbPayload = buildDocumentRecordPayload(nlpResult, { zeroRetention });
  let documentId = crypto.randomUUID();

  if (mongoose.connection.readyState === 1) {
    const created = await DocumentModel.create(dbPayload);
    documentId = String(created._id);
  }

  const sanitizedClauses = sanitizeUploadClauses(nlpResult.clauses ?? []);

  // Retain redacted clauses + token_map in RAM only when zero_retention is true or Mongo is offline
  if (zeroRetention || mongoose.connection.readyState !== 1) {
    ephemeralStore.saveDocument(documentId, {
      ...dbPayload,
      _id: documentId,
      clauses: sanitizedClauses,
      token_map: nlpResult.token_map ?? {},
    });
  } else if (nlpResult.token_map && Object.keys(nlpResult.token_map).length > 0) {
    // Keep token_map strictly in RAM (never MongoDB) for optional client re-hydration
    ephemeralStore.saveDocument(documentId, {
      ...dbPayload,
      _id: documentId,
      clauses: sanitizedClauses,
      token_map: nlpResult.token_map,
    });
  }

  return { documentId, dbPayload, sanitizedClauses };
}

documentsRouter.post('/documents/upload', upload.single('file'), async (req, res) => {
  try {
    const zeroRetention =
      req.body?.zero_retention === true || req.body?.zero_retention === 'true';

    let nlpResult;
    if (req.file) {
      nlpResult = await parseFileWithNlp(
        req.file.originalname,
        req.file.buffer,
        req.file.mimetype
      );
    } else if (typeof req.body?.text === 'string' && req.body.text.trim()) {
      const name =
        typeof req.body.document_name === 'string' && req.body.document_name.trim()
          ? req.body.document_name.trim()
          : 'pasted-document.txt';
      nlpResult = await processTextWithNlp(name, req.body.text);
    } else {
      res.status(400).json({ error: 'Provide a PDF/DOCX file or non-empty "text".' });
      return;
    }

    const { documentId, dbPayload, sanitizedClauses } = await saveUploadedDocument(
      nlpResult,
      zeroRetention
    );
    logger.info('Ingested document', {
      clauses: dbPayload.total_clauses,
      warnings: dbPayload.security_warnings.length,
      zero_retention: zeroRetention,
    });

    res.status(201).json({
      document_id: documentId,
      document_name: dbPayload.document_name,
      file_type: dbPayload.file_type,
      total_pages: dbPayload.total_pages,
      total_clauses: dbPayload.total_clauses,
      zero_retention: zeroRetention,
      security_warnings: nlpResult.security_warnings ?? [],
      pii_redaction_summary: nlpResult.redaction_summary ?? {},
      clauses: sanitizedClauses,
    });
  } catch (err) {
    logger.error('Document upload failed', err);
    const status = err?.status && err.status >= 400 && err.status < 500 ? err.status : 502;
    res.status(status).json({ error: err?.message ?? 'Document upload failed.' });
  }
});

documentsRouter.post('/documents/:id/process', async (req, res) => {
  try {
    const { id } = req.params;
    const mode = VALID_MODES.has(req.body?.mode) ? req.body.mode : 'full';
    const includeHinglish = Boolean(req.body?.include_hinglish);
    const rehydrate = Boolean(req.body?.rehydrate);

    const ephemeral = ephemeralStore.getDocument(id);
    let docRecord = ephemeral;
    if (!docRecord && mongoose.connection.readyState === 1 && mongoose.Types.ObjectId.isValid(id)) {
      docRecord = await DocumentModel.findById(id).lean();
    }

    if (!docRecord) {
      res.status(404).json({ error: 'Document not found.' });
      return;
    }

    const docClauses = docRecord.clauses ?? [];
    const tokenMap = ephemeral?.token_map ?? {};
    const results = [];

    for (const clause of docClauses) {
      const runResult = await processClause(clause, docClauses, mode, { includeHinglish });

      if (mongoose.connection.readyState === 1 && !docRecord.zero_retention) {
        await ClauseRunModel.create({
          document_id: id,
          ...runResult,
        });
      }

      const displayOriginal = rehydrate
        ? rehydrateText(clause.redacted_text, tokenMap)
        : clause.redacted_text;
      const displayEnglish =
        rehydrate && runResult.final_english
          ? rehydrateText(runResult.final_english, tokenMap)
          : runResult.final_english;
      const displayHinglish =
        rehydrate && runResult.final_hinglish
          ? rehydrateText(runResult.final_hinglish, tokenMap)
          : runResult.final_hinglish;

      results.push({
        ...runResult,
        heading: clause.heading ?? null,
        page_number: clause.page_number ?? 1,
        cross_references: clause.cross_references ?? [],
        display_text: displayOriginal,
        final_english: displayEnglish,
        final_hinglish: displayHinglish,
      });
    }

    if (docRecord.zero_retention || mongoose.connection.readyState !== 1) {
      ephemeralStore.saveClauseRuns(id, results);
    }

    logger.info('Processed document clauses', {
      clauses: results.length,
      mode,
      verified: results.filter((r) => r.final_status === 'verified').length,
    });

    res.json({
      document_id: id,
      document_name: docRecord.document_name,
      mode,
      total_clauses: results.length,
      security_warnings: docRecord.security_warnings ?? [],
      pii_redaction_summary: docRecord.pii_redaction_summary ?? {},
      results,
    });
  } catch (err) {
    logger.error('Document processing failed', err);
    res.status(502).json({ error: 'Document processing failed.' });
  }
});

documentsRouter.get('/documents/:id', async (req, res) => {
  try {
    const { id } = req.params;
    let doc = null;
    let runs = [];

    if (mongoose.connection.readyState === 1 && mongoose.Types.ObjectId.isValid(id)) {
      doc = await DocumentModel.findById(id).lean();
      if (doc && !doc.zero_retention) {
        runs = await ClauseRunModel.find({ document_id: id }).sort({ created_at: 1 }).lean();
      }
    }

    if (!doc) {
      doc = ephemeralStore.getDocument(id);
      runs = ephemeralStore.getClauseRuns(id);
    }

    if (!doc) {
      res.status(404).json({ error: 'Document not found.' });
      return;
    }

    res.json({
      document_id: id,
      document_name: doc.document_name,
      file_type: doc.file_type,
      total_pages: doc.total_pages,
      total_clauses: doc.total_clauses,
      zero_retention: doc.zero_retention,
      security_warnings: doc.security_warnings ?? [],
      pii_redaction_summary: doc.pii_redaction_summary ?? {},
      clauses: doc.zero_retention ? [] : sanitizeUploadClauses(doc.clauses ?? []),
      clause_runs: runs,
    });
  } catch (err) {
    logger.error('Failed to fetch document', err);
    res.status(500).json({ error: 'Failed to retrieve document.' });
  }
});

documentsRouter.delete('/documents/:id', async (req, res) => {
  try {
    const { id } = req.params;
    let deleted = Boolean(ephemeralStore.getDocument(id));
    ephemeralStore.deleteDocument(id);

    if (mongoose.connection.readyState === 1 && mongoose.Types.ObjectId.isValid(id)) {
      const resDoc = await DocumentModel.findByIdAndDelete(id);
      await ClauseRunModel.deleteMany({ document_id: id });
      if (resDoc) deleted = true;
    }

    if (!deleted) {
      res.status(404).json({ error: 'Document not found.' });
      return;
    }

    res.json({ deleted: true, document_id: id });
  } catch (err) {
    logger.error('Failed to delete document', err);
    res.status(500).json({ error: 'Failed to delete document.' });
  }
});

