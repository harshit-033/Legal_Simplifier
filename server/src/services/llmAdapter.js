import { env } from '../config/env.js';

const RETRYABLE_STATUS_CODES = new Set([429, 500, 502, 503, 504]);

function sleep(ms) {
  return new Promise((resolve) => setTimeout(resolve, ms));
}

function stripJsonFences(text) {
  const trimmed = String(text ?? '').trim();
  if (trimmed.startsWith('```')) {
    return trimmed.replace(/^```(?:json)?\s*/i, '').replace(/\s*```$/, '').trim();
  }
  return trimmed;
}

function parseJsonResponse(rawText) {
  const clean = stripJsonFences(rawText);
  try {
    return { clean, parsed: JSON.parse(clean) };
  } catch (err) {
    const firstBrace = clean.indexOf('{');
    const lastBrace = clean.lastIndexOf('}');
    if (firstBrace !== -1 && lastBrace > firstBrace) {
      const sliced = clean.slice(firstBrace, lastBrace + 1);
      return { clean: sliced, parsed: JSON.parse(sliced) };
    }
    throw err;
  }
}

function parseRetryAfterMs(headerVal) {
  if (!headerVal) return null;
  const secs = Number(headerVal);
  if (Number.isFinite(secs) && secs >= 0) {
    return Math.min(20000, Math.max(500, Math.ceil(secs * 1000)));
  }
  return null;
}

async function callOpenAiStyle({ baseUrl, apiKey, model, messages, timeoutMs }) {
  const cleanBase = baseUrl.replace(/\/+$/, '');
  const endpoint = cleanBase.endsWith('/chat/completions')
    ? cleanBase
    : `${cleanBase}/chat/completions`;

  const response = await fetch(endpoint, {
    method: 'POST',
    signal: AbortSignal.timeout(timeoutMs),
    headers: {
      'Content-Type': 'application/json',
      Authorization: `Bearer ${apiKey}`,
    },
    body: JSON.stringify({
      model,
      temperature: 0,
      response_format: { type: 'json_object' },
      messages,
    }),
  });

  if (!response.ok) {
    const err = new Error(`LLM HTTP ${response.status}`);
    err.status = response.status;
    err.retryAfterMs = parseRetryAfterMs(response.headers?.get?.('retry-after'));
    throw err;
  }

  const data = await response.json();
  return data?.choices?.[0]?.message?.content ?? '';
}

async function callGemini({ apiKey, model, messages, timeoutMs }) {
  const systemText = messages
    .filter((m) => m.role === 'system')
    .map((m) => m.content)
    .join('\n');
  const userText = messages
    .filter((m) => m.role === 'user')
    .map((m) => m.content)
    .join('\n');

  const endpoint = `https://generativelanguage.googleapis.com/v1beta/models/${encodeURIComponent(
    model
  )}:generateContent?key=${encodeURIComponent(apiKey)}`;

  const response = await fetch(endpoint, {
    method: 'POST',
    signal: AbortSignal.timeout(timeoutMs),
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify({
      systemInstruction: { parts: [{ text: systemText }] },
      contents: [{ role: 'user', parts: [{ text: userText }] }],
      generationConfig: {
        temperature: 0,
        responseMimeType: 'application/json',
      },
    }),
  });

  if (!response.ok) {
    const err = new Error(`Gemini HTTP ${response.status}`);
    err.status = response.status;
    err.retryAfterMs = parseRetryAfterMs(response.headers?.get?.('retry-after'));
    throw err;
  }

  const data = await response.json();
  return data?.candidates?.[0]?.content?.parts?.[0]?.text ?? '';
}

/**
 * Provider-independent LLM JSON client supporting openai, openai_compatible (e.g. Groq), and gemini.
 * Includes timeout and bounded exponential backoff retries on HTTP 429 / 5xx.
 */
export function createLlmClient(config) {
  const provider = (config?.provider ?? 'openai').toLowerCase();
  const model = config?.model ?? '';
  const apiKey = config?.apiKey ?? '';
  const baseUrl = config?.baseUrl ?? 'https://api.openai.com/v1';
  const timeoutMs = config?.timeoutMs ?? env.llmTimeoutMs;
  const maxApiRetries = config?.maxApiRetries ?? 4;

  return {
    provider,
    model,
    async completeJson(messages) {
      if (!apiKey) {
        throw new Error(`API key missing for provider "${provider}".`);
      }

      const invoke = async () => {
        if (provider === 'openai' || provider === 'openai_compatible') {
          return callOpenAiStyle({ baseUrl, apiKey, model, messages, timeoutMs });
        }
        if (provider === 'gemini') {
          return callGemini({ apiKey, model, messages, timeoutMs });
        }
        throw new Error(`Unsupported LLM provider: ${provider}`);
      };

      let rawText;
      for (let retryIdx = 0; ; retryIdx += 1) {
        try {
          rawText = await invoke();
          break;
        } catch (err) {
          const canRetry = err && RETRYABLE_STATUS_CODES.has(err.status) && retryIdx < maxApiRetries;
          if (!canRetry) {
            throw err;
          }
          const baseBackoff = Math.min(16000, 1500 * 2 ** retryIdx);
          const jitter = Math.floor(Math.random() * 400);
          const waitMs = Math.max(err.retryAfterMs ?? 0, baseBackoff + jitter);
          await sleep(waitMs);
        }
      }

      const { clean, parsed } = parseJsonResponse(rawText);
      return { raw: clean, parsed };
    },
  };
}

export function getGeneratorClient() {
  return createLlmClient(env.generator);
}

export function getJudgeClient() {
  return createLlmClient(env.judge);
}

