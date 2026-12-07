import request from 'supertest';
import { createApp } from '../src/app.js';
import { buildDocumentRecordPayload } from '../src/models/Document.js';
import { resolveContextClauses } from '../src/services/generator.js';
import {
  translateToHinglishWithGuard,
  verifyHinglishInvariants,
} from '../src/services/hinglish.js';
import { processClause } from '../src/services/pipeline.js';
import { createLlmClient } from '../src/services/llmAdapter.js';
import { runDeterministicStage, runSemanticJudgeStage } from '../src/services/verifier.js';

const SAMPLE_CLAUSES = [
  {
    clause_id: 'CL-1',
    heading: '1. Payment & Notice',
    redacted_text:
      '[PERSON_1] shall not terminate this agreement without 30 days written notice and payment of Rs. 5,000.',
    page_number: 1,
    char_start: 0,
    char_end: 99,
    cross_references: ['Clause 2'],
  },
  {
    clause_id: 'CL-2',
    heading: 'Clause 2 Late Penalty',
    redacted_text: 'Late payment attracts 2% monthly interest after 01/05/2026.',
    page_number: 1,
    char_start: 101,
    char_end: 160,
    cross_references: [],
  },
];

describe('Stage 1 Deterministic Verifier', () => {
  test('passes when clause ID, whitespace-normalized quote, amounts, durations, and negation match', () => {
    const result = runDeterministicStage(
      {
        explanation:
          '[PERSON_1] must not end the contract without giving 30 days written notice and paying Rs. 5,000.',
        cited_clause_ids: ['CL-1'],
        verbatim_quotes: [
          {
            clause_id: 'CL-1',
            quote: 'shall not terminate   this agreement without 30 days written notice',
          },
        ],
      },
      SAMPLE_CLAUSES
    );

    expect(result.passed).toBe(true);
    expect(result.failures).toEqual([]);
  });

  test('catches swapped or nonexistent clause IDs', () => {
    const result = runDeterministicStage(
      {
        explanation: '[PERSON_1] must give 30 days notice.',
        cited_clause_ids: ['CL-99'],
        verbatim_quotes: [{ clause_id: 'CL-99', quote: '30 days written notice' }],
      },
      SAMPLE_CLAUSES
    );

    expect(result.passed).toBe(false);
    expect(result.failures.some((f) => f.includes('Invalid cited_clause_id "CL-99"'))).toBe(true);
  });

  test('catches altered durations and currency amounts (30 days -> 60 days, Rs. 5,000 -> Rs. 9,000)', () => {
    const result = runDeterministicStage(
      {
        explanation:
          '[PERSON_1] cannot terminate without 60 days written notice and paying Rs. 9,000.',
        cited_clause_ids: ['CL-1'],
        verbatim_quotes: [
          {
            clause_id: 'CL-1',
            quote: 'shall not terminate this agreement without 30 days written notice and payment of Rs. 5,000.',
          },
        ],
      },
      SAMPLE_CLAUSES
    );

    expect(result.passed).toBe(false);
    expect(result.failures.some((f) => f.includes('60 day'))).toBe(true);
    expect(result.failures.some((f) => f.includes('9000'))).toBe(true);
  });

  test('catches fake or non-contiguous verbatim quotes', () => {
    const result = runDeterministicStage(
      {
        explanation: '[PERSON_1] cannot terminate without 30 days notice.',
        cited_clause_ids: ['CL-1'],
        verbatim_quotes: [
          {
            clause_id: 'CL-1',
            quote: 'shall not terminate without paying Rs. 5,000',
          },
        ],
      },
      SAMPLE_CLAUSES
    );

    expect(result.passed).toBe(false);
    expect(result.failures.some((f) => f.includes('not an exact contiguous substring'))).toBe(true);
  });

  test('catches negation flips in both directions', () => {
    // Dropped negation from CL-1
    const droppedNeg = runDeterministicStage(
      {
        explanation: '[PERSON_1] may terminate with 30 days notice and Rs. 5,000.',
        cited_clause_ids: ['CL-1'],
        verbatim_quotes: [
          {
            clause_id: 'CL-1',
            quote: 'shall not terminate this agreement without 30 days written notice',
          },
        ],
      },
      SAMPLE_CLAUSES
    );
    expect(droppedNeg.passed).toBe(false);
    expect(droppedNeg.failures.some((f) => f.includes('Negation polarity flip'))).toBe(true);

    // Injected negation into affirmative CL-2
    const injectedNeg = runDeterministicStage(
      {
        explanation: 'Late payment does not attract 2% monthly interest after 01/05/2026.',
        cited_clause_ids: ['CL-2'],
        verbatim_quotes: [
          {
            clause_id: 'CL-2',
            quote: 'Late payment attracts 2% monthly interest after 01/05/2026.',
          },
        ],
      },
      SAMPLE_CLAUSES
    );
    expect(injectedNeg.passed).toBe(false);
    expect(injectedNeg.failures.some((f) => f.includes('Negation polarity flip'))).toBe(true);
  });
});

describe('Stage 2 Semantic Judge & Self-Correction Loop', () => {
  test('resolves cross-referenced clauses for span-grounded generator', () => {
    const context = resolveContextClauses(SAMPLE_CLAUSES[0], SAMPLE_CLAUSES);
    expect(context.map((c) => c.clause_id)).toEqual(['CL-1', 'CL-2']);
  });

  test('Stage 2 rejects partly_supported claims even when Stage 1 passes', async () => {
    const judgeMock = {
      async completeJson() {
        return {
          raw: '{}',
          parsed: {
            verdict: 'partly_supported',
            claims: [
              { claim: 'Notice is 30 days', status: 'supported', issue: '' },
              { claim: 'Fee is waived in winter', status: 'unsupported', issue: 'Not in clause' },
            ],
            feedback: 'Remove unsupported winter waiver claim.',
          },
        };
      },
    };

    const res = await runSemanticJudgeStage(
      [SAMPLE_CLAUSES[0]],
      'Notice is 30 days and fee is waived in winter.',
      judgeMock
    );
    expect(res.passed).toBe(false);
    expect(res.feedback).toContain('winter waiver');
  });

  test('recovers via self-correction feedback in full mode', async () => {
    let genCalls = 0;
    const generatorClient = {
      async completeJson() {
        genCalls += 1;
        if (genCalls === 1) {
          return {
            raw: '{}',
            parsed: {
              explanation: '[PERSON_1] cannot exit without 60 days notice and Rs. 5,000.',
              cited_clause_ids: ['CL-1'],
              verbatim_quotes: [
                {
                  clause_id: 'CL-1',
                  quote: 'shall not terminate this agreement without 30 days written notice and payment of Rs. 5,000.',
                },
              ],
            },
          };
        }
        return {
          raw: '{}',
          parsed: {
            explanation: '[PERSON_1] cannot exit without 30 days written notice and Rs. 5,000.',
            cited_clause_ids: ['CL-1'],
            verbatim_quotes: [
              {
                clause_id: 'CL-1',
                quote: 'shall not terminate this agreement without 30 days written notice and payment of Rs. 5,000.',
              },
            ],
          },
        };
      },
    };

    const judgeClient = {
      async completeJson() {
        return {
          raw: '{}',
          parsed: {
            verdict: 'supported',
            claims: [{ claim: '30 days and Rs. 5,000 required', status: 'supported', issue: '' }],
            feedback: '',
          },
        };
      },
    };

    const run = await processClause(SAMPLE_CLAUSES[0], SAMPLE_CLAUSES, 'full', {
      generatorClient,
      judgeClient,
    });

    expect(run.final_status).toBe('verified');
    expect(run.attempts.length).toBe(2);
    expect(run.attempts[0].feedback_sent).toContain('60 day');
    expect(run.total_llm_calls).toBe(3); // 2 gen + 1 judge
  });

  test('abstains honestly after initial + 3 failed retries (4 attempts)', async () => {
    let genCalls = 0;
    const badGenerator = {
      async completeJson() {
        genCalls += 1;
        return {
          raw: '{}',
          parsed: {
            explanation: 'Pay Rs. 9,999 in 90 days.',
            cited_clause_ids: ['CL-1'],
            verbatim_quotes: [{ clause_id: 'CL-1', quote: 'fake quote' }],
          },
        };
      },
    };
    const unusedJudge = { async completeJson() { throw new Error('Should not run when Stage 1 fails'); } };

    const run = await processClause(SAMPLE_CLAUSES[0], SAMPLE_CLAUSES, 'full', {
      generatorClient: badGenerator,
      judgeClient: unusedJudge,
    });

    expect(genCalls).toBe(4);
    expect(run.attempts.length).toBe(4);
    expect(run.final_status).toBe('unverified');
    expect(run.final_english).toBeNull();
  });
});

describe('Hinglish Guard & Zero-Retention Persistence', () => {
  test('retries once on numeric drift and rejects persistent drift', async () => {
    const checkOk = verifyHinglishInvariants(
      'Under CL-1, pay Rs. 5,000 within 30 days before 01/05/2026.',
      'CL-1 ke mutabik 01/05/2026 se pehle 30 days mein Rs. 5,000 pay karein.',
      ['CL-1']
    );
    expect(checkOk.passed).toBe(true);

    let calls = 0;
    const driftingClient = {
      async completeJson() {
        calls += 1;
        return {
          raw: '{}',
          parsed: { hinglish: 'CL-1 ke mutabik jaldi paise pay karein.' },
        };
      },
    };

    const res = await translateToHinglishWithGuard(
      'Under CL-1, pay Rs. 5,000 within 30 days.',
      ['CL-1'],
      driftingClient
    );
    expect(calls).toBe(2);
    expect(res.passed).toBe(false);
    expect(res.hinglish).toBeNull();
  });

  test('zero_retention strips clauses and quarantined snippets from Document payload', () => {
    const nlpSample = {
      document_name: 'nda.pdf',
      file_type: 'pdf',
      total_pages: 2,
      total_clauses: 1,
      redaction_summary: { PERSON: 1 },
      security_warnings: [
        {
          code: 'WHITE_ON_WHITE_TEXT',
          severity: 'high',
          page_number: 1,
          reason: 'White text detected',
          quarantined_snippet: 'secret prompt injection',
        },
      ],
      clauses: SAMPLE_CLAUSES,
    };

    const zeroRetDoc = buildDocumentRecordPayload(nlpSample, { zeroRetention: true });
    expect(zeroRetDoc.zero_retention).toBe(true);
    expect(zeroRetDoc.clauses).toEqual([]);
    expect(zeroRetDoc.security_warnings[0].quarantined_snippet).toBe('');
    expect(zeroRetDoc.total_clauses).toBe(1);
    expect(zeroRetDoc.pii_redaction_summary).toEqual({ PERSON: 1 });
  });
});

describe('Security Middleware & Health Route', () => {
  test('enforces Origin check, Cache-Control: no-store, and serves /api/health', async () => {
    const app = createApp();

    const okRes = await request(app).get('/api/health');
    expect(okRes.status).toBe(200);
    expect(okRes.body.status).toBe('ok');
    expect(okRes.headers['cache-control']).toBe(
      'no-store, no-cache, must-revalidate, private'
    );
    expect(okRes.headers.pragma).toBe('no-cache');

    const notFoundDocRes = await request(app).get('/api/documents/nonexistent-id');
    expect(notFoundDocRes.status).toBe(404);
    expect(notFoundDocRes.headers['cache-control']).toBe(
      'no-store, no-cache, must-revalidate, private'
    );
    expect(notFoundDocRes.headers.pragma).toBe('no-cache');

    const blockedRes = await request(app)
      .get('/api/health')
      .set('Origin', 'https://evil.example.com');
    expect(blockedRes.status).toBe(403);
  });

  test('upload omits raw_text, returns masked_text, and sets no-store headers on /api/documents/*', async () => {
    const app = createApp();
    const originalFetch = global.fetch;

    global.fetch = async () =>
      new Response(
        JSON.stringify({
          document_name: 'pasted-document.txt',
          file_type: 'txt',
          total_pages: 1,
          total_clauses: 1,
          security_warnings: [],
          redaction_summary: { PERSON: 1, PAN: 1 },
          redacted_text: '[PERSON_1] ([PAN_1]) must pay Rs. 5,000.',
          token_map: { '[PERSON_1]': 'Vikram Rao', '[PAN_1]': 'ABCDE1234F' },
          clauses: [
            {
              clause_id: 'CL-1',
              heading: '1. Payment',
              raw_text: 'Vikram Rao (ABCDE1234F) must pay Rs. 5,000.',
              redacted_text: '[PERSON_1] ([PAN_1]) must pay Rs. 5,000.',
              page_number: 1,
              char_start: 0,
              char_end: 42,
              cross_references: [],
            },
          ],
        }),
        { status: 200, headers: { 'Content-Type': 'application/json' } }
      );

    try {
      const uploadRes = await request(app)
        .post('/api/documents/upload')
        .send({ text: 'Vikram Rao (ABCDE1234F) must pay Rs. 5,000.' });

      expect(uploadRes.status).toBe(201);
      expect(uploadRes.headers['cache-control']).toBe(
        'no-store, no-cache, must-revalidate, private'
      );
      expect(uploadRes.headers.pragma).toBe('no-cache');
      expect(uploadRes.body.clauses[0].raw_text).toBeUndefined();
      expect(uploadRes.body.clauses[0].masked_text).toBe(
        '[PERSON_1] ([PAN_1]) must pay Rs. 5,000.'
      );

      const getRes = await request(app).get(`/api/documents/${uploadRes.body.document_id}`);
      expect(getRes.status).toBe(200);
      expect(getRes.headers['cache-control']).toBe(
        'no-store, no-cache, must-revalidate, private'
      );
      expect(getRes.body.clauses[0].raw_text).toBeUndefined();
      expect(getRes.body.clauses[0].masked_text).toBe(
        '[PERSON_1] ([PAN_1]) must pay Rs. 5,000.'
      );
    } finally {
      global.fetch = originalFetch;
    }
  });

  test('llmAdapter retries on HTTP 429 honoring Retry-After and handles curly quotes in Stage 1', async () => {
    const clause = {
      clause_id: 'CL-1',
      redacted_text: "not less than 60 days' notice applies—unless waived.",
    };
    const stage1 = runDeterministicStage(
      {
        explanation: "At least 60 days' notice applies unless waived.",
        cited_clause_ids: ['CL-1'],
        verbatim_quotes: [
          { clause_id: 'CL-1', quote: 'not less than 60 days’ notice applies-unless waived.' },
        ],
      },
      [clause]
    );
    expect(stage1.passed).toBe(true);

    const originalFetch = global.fetch;
    let calls = 0;
    global.fetch = async () => {
      calls += 1;
      if (calls === 1) {
        return new Response('rate limited', {
          status: 429,
          headers: { 'Retry-After': '0' },
        });
      }
      return new Response(
        JSON.stringify({ choices: [{ message: { content: '{"ok":true}' } }] }),
        { status: 200, headers: { 'Content-Type': 'application/json' } }
      );
    };

    try {
      const client = createLlmClient({
        provider: 'openai_compatible',
        model: 'test-model',
        apiKey: 'test-key',
        baseUrl: 'https://example.invalid/v1',
        maxApiRetries: 2,
      });
      const res = await client.completeJson([{ role: 'user', content: 'hi' }]);
      expect(calls).toBe(2);
      expect(res.parsed).toEqual({ ok: true });
    } finally {
      global.fetch = originalFetch;
    }
  });
});

