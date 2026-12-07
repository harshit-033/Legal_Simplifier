import express from 'express';
import { env } from './config/env.js';
import {
  apiRateLimiter,
  enforceOrigin,
  noStoreCache,
  securityHeaders,
} from './middleware/security.js';
import { documentsRouter } from './routes/documents.js';
import { logger } from './utils/logger.js';

export function createApp() {
  const app = express();

  app.use(securityHeaders);
  app.use(enforceOrigin);
  app.use('/api', noStoreCache);
  app.use('/api', apiRateLimiter);
  app.use(express.json({ limit: env.maxUploadBytes }));

  app.use('/api', documentsRouter);

  app.use((err, _req, res, _next) => {
    logger.error('Unhandled request error', err);
    res.status(400).json({ error: 'Invalid request or payload exceeds 10 MB limit.' });
  });

  return app;
}

