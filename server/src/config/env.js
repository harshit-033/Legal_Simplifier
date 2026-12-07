import path from 'node:path';
import { fileURLToPath } from 'node:url';
import dotenv from 'dotenv';

const __dirname = path.dirname(fileURLToPath(import.meta.url));
dotenv.config({ path: path.resolve(__dirname, '../../../.env') });

export const env = {
  port: Number(process.env.PORT ?? 4000),
  nodeEnv: process.env.NODE_ENV ?? 'development',
  allowedOrigin: process.env.ALLOWED_ORIGIN ?? 'http://localhost:5173',
  mongodbUri: process.env.MONGODB_URI ?? 'mongodb://127.0.0.1:27017/legal_simplifier',
  nlpServiceUrl: process.env.NLP_SERVICE_URL ?? 'http://127.0.0.1:8000',
  maxUploadBytes: 10 * 1024 * 1024,
  llmTimeoutMs: Number(process.env.LLM_TIMEOUT_MS ?? 30000),

  generator: {
    provider: process.env.GEN_PROVIDER ?? process.env.LLM_PROVIDER ?? 'openai',
    model: process.env.GEN_MODEL ?? process.env.OPENAI_MODEL ?? 'gpt-4o-mini',
    apiKey: process.env.GEN_API_KEY ?? process.env.OPENAI_API_KEY ?? '',
    baseUrl: process.env.GEN_BASE_URL ?? 'https://api.openai.com/v1',
  },

  judge: {
    provider: process.env.JUDGE_PROVIDER ?? 'openai_compatible',
    model: process.env.JUDGE_MODEL ?? process.env.GROQ_MODEL ?? 'llama-3.3-70b-versatile',
    apiKey: process.env.JUDGE_API_KEY ?? process.env.GROQ_API_KEY ?? '',
    baseUrl: process.env.JUDGE_BASE_URL ?? 'https://api.groq.com/openai/v1',
  },
};

