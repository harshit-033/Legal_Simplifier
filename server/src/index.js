import mongoose from 'mongoose';
import { createApp } from './app.js';
import { env } from './config/env.js';
import { logger } from './utils/logger.js';

async function bootstrap() {
  try {
    await mongoose.connect(env.mongodbUri, { serverSelectionTimeoutMS: 3000 });
    logger.info('Connected to MongoDB');
  } catch (err) {
    logger.warn('MongoDB unavailable at startup; running with ephemeral in-memory store');
    logger.error('MongoDB connection detail', err);
  }

  const app = createApp();
  app.listen(env.port, () => {
    logger.info('Server listening', {
      port: env.port,
      genProvider: env.generator.provider,
      judgeProvider: env.judge.provider,
    });
  });
}

void bootstrap();

