import fs from 'node:fs';
import path from 'node:path';
import { fileURLToPath } from 'node:url';
import { getGeneratorClient, getJudgeClient } from '../server/src/services/llmAdapter.js';
import { translateToHinglishWithGuard } from '../server/src/services/hinglish.js';
import { processClause } from '../server/src/services/pipeline.js';

const __dirname = path.dirname(fileURLToPath(import.meta.url));
const BENCHMARK_PATH = path.join(__dirname, 'benchmark_clauses.json');
const RESULTS_DIR = path.join(__dirname, 'results');
const CHECKPOINT_PATH = path.join(RESULTS_DIR, 'ablation_checkpoint.jsonl');
const RESULTS_JSON_PATH = path.join(RESULTS_DIR, 'ablation_results.json');
const SUMMARY_CSV_PATH = path.join(RESULTS_DIR, 'ablation_summary.csv');

const ALL_CONFIGS = ['plain', 'verify_only', 'full_same_model', 'full_cross_model'];

function parseArgs(argv) {
  const opts = {
    limit: Infinity,
    delayMs: 1500,
    configs: [...ALL_CONFIGS],
    includeHinglish: true,
    reset: false,
  };
  for (let i = 2; i < argv.length; i += 1) {
    const arg = argv[i];
    if (arg === '--limit' && argv[i + 1]) {
      opts.limit = Number(argv[++i]);
    } else if (arg === '--delay-ms' && argv[i + 1]) {
      opts.delayMs = Number(argv[++i]);
    } else if (arg === '--configs' && argv[i + 1]) {
      opts.configs = argv[++i].split(',').map((s) => s.trim()).filter(Boolean);
    } else if (arg === '--no-hinglish') {
      opts.includeHinglish = false;
    } else if (arg === '--reset') {
      opts.reset = true;
    }
  }
  return opts;
}

function sleep(ms) {
  return new Promise((resolve) => setTimeout(resolve, ms));
}

async function runPlainBaseline(clause, generatorClient, includeHinglish) {
  const startedAt = Date.now();
  let llmCalls = 0;
  let explanation = '';
  let hinglish = null;
  let hinglishPassed = null;

  try {
    llmCalls += 1;
    const { parsed } = await generatorClient.completeJson([
      {
        role: 'system',
        content:
          'Simplify the following legal clause into clear plain English. Return ONLY JSON: {"explanation":"..."}',
      },
      {
        role: 'user',
        content: JSON.stringify({ clause_text: clause.redacted_text }),
      },
    ]);
    explanation = String(parsed?.explanation ?? '').trim();

    if (includeHinglish && explanation) {
      const hRes = await translateToHinglishWithGuard(
        explanation,
        [clause.clause_id],
        generatorClient
      );
      llmCalls += hRes.llmCalls;
      hinglish = hRes.hinglish;
      hinglishPassed = hRes.passed;
    }
  } catch (err) {
    explanation = '';
  }

  return {
    clause_id: clause.clause_id,
    config_mode: 'plain',
    attempts: [
      {
        attempt_number: 1,
        generator_output: {
          explanation,
          cited_clause_ids: [],
          verbatim_quotes: [],
        },
      },
    ],
    final_status: 'unverified',
    final_english: explanation || null,
    final_hinglish: hinglish,
    hinglish_check_passed: hinglishPassed,
    latency_ms: Date.now() - startedAt,
    total_llm_calls: llmCalls,
  };
}

async function runConfigOnItem(configName, item, { generatorClient, judgeClient, includeHinglish }) {
  const target = item.target_clause;
  const isolatedClause = { ...target, cross_references: [] };

  let runResult;
  if (configName === 'plain') {
    runResult = await runPlainBaseline(isolatedClause, generatorClient, includeHinglish);
  } else if (configName === 'verify_only') {
    runResult = await processClause(isolatedClause, [isolatedClause], 'verify_only', {
      generatorClient,
      judgeClient,
      includeHinglish,
    });
  } else if (configName === 'full_same_model') {
    runResult = await processClause(isolatedClause, [isolatedClause], 'full', {
      generatorClient,
      judgeClient: generatorClient,
      includeHinglish,
    });
  } else if (configName === 'full_cross_model') {
    runResult = await processClause(target, item.doc_clauses, 'full', {
      generatorClient,
      judgeClient,
      includeHinglish,
    });
  } else {
    throw new Error(`Unknown config: ${configName}`);
  }

  const lastAttempt = runResult.attempts?.[runResult.attempts.length - 1];
  const genOut = lastAttempt?.generator_output ?? {};

  return {
    config: configName,
    benchmark_id: item.benchmark_id,
    dataset: item.dataset,
    source_doc: item.source_doc,
    source_clause: target.redacted_text,
    explanation:
      configName === 'plain'
        ? runResult.final_english ?? ''
        : runResult.final_english ?? genOut.explanation ?? '',
    cited_id: (genOut.cited_clause_ids ?? []).join(', '),
    quote: (genOut.verbatim_quotes ?? []).map((q) => `[${q.clause_id}] ${q.quote}`).join(' | '),
    hinglish_output: runResult.final_hinglish ?? '',
    hinglish_check_passed: runResult.hinglish_check_passed,
    final_status: runResult.final_status,
    attempt_count: runResult.attempts?.length ?? 1,
    retries_used: Math.max(0, (runResult.attempts?.length ?? 1) - 1),
    llm_calls: runResult.total_llm_calls,
    latency_ms: runResult.latency_ms,
  };
}

export function computeSummaryMetrics(records, configs = ALL_CONFIGS) {
  const summaries = [];

  for (const cfg of configs) {
    const rows = records.filter((r) => r.config === cfg);
    const n = rows.length;
    if (n === 0) continue;

    const verifiedRows = rows.filter((r) => r.final_status === 'verified');
    const firstTry = verifiedRows.filter((r) => r.retries_used === 0).length;
    const regen1 = verifiedRows.filter((r) => r.retries_used === 1).length;
    const regen2 = verifiedRows.filter((r) => r.retries_used === 2).length;
    const regen3 = verifiedRows.filter((r) => r.retries_used === 3).length;
    const neverPassed = rows.filter((r) => r.final_status !== 'verified').length;

    const totalCalls = rows.reduce((s, r) => s + (r.llm_calls ?? 0), 0);
    const totalLatency = rows.reduce((s, r) => s + (r.latency_ms ?? 0), 0);

    const hinglishRows = rows.filter((r) => r.hinglish_check_passed !== null && r.hinglish_check_passed !== undefined);
    const hinglishPassed = hinglishRows.filter((r) => r.hinglish_check_passed === true).length;

    summaries.push({
      config: cfg,
      total_clauses: n,
      verified_count: verifiedRows.length,
      verified_rate_pct: Number(((verifiedRows.length / n) * 100).toFixed(2)),
      attempt_distribution: {
        first_try: firstTry,
        regen_1: regen1,
        regen_2: regen2,
        regen_3: regen3,
        never_passed: neverPassed,
      },
      avg_llm_calls: Number((totalCalls / n).toFixed(2)),
      avg_latency_ms: Number((totalLatency / n).toFixed(1)),
      hinglish_tested: hinglishRows.length,
      hinglish_pass_rate_pct:
        hinglishRows.length > 0
          ? Number(((hinglishPassed / hinglishRows.length) * 100).toFixed(2))
          : 0,
    });
  }

  return summaries;
}

function writeOutputs(records, configs) {
  const summary = computeSummaryMetrics(records, configs);
  fs.writeFileSync(
    RESULTS_JSON_PATH,
    JSON.stringify({ generated_at: new Date().toISOString(), summary, records }, null, 2),
    'utf-8'
  );

  const csvHeader = [
    'config',
    'total_clauses',
    'verified_count',
    'verified_rate_pct',
    'first_try',
    'regen_1',
    'regen_2',
    'regen_3',
    'never_passed',
    'avg_llm_calls',
    'avg_latency_ms',
    'hinglish_tested',
    'hinglish_pass_rate_pct',
  ].join(',');

  const csvLines = [csvHeader];
  for (const s of summary) {
    csvLines.push(
      [
        s.config,
        s.total_clauses,
        s.verified_count,
        s.verified_rate_pct,
        s.attempt_distribution.first_try,
        s.attempt_distribution.regen_1,
        s.attempt_distribution.regen_2,
        s.attempt_distribution.regen_3,
        s.attempt_distribution.never_passed,
        s.avg_llm_calls,
        s.avg_latency_ms,
        s.hinglish_tested,
        s.hinglish_pass_rate_pct,
      ].join(',')
    );
  }
  fs.writeFileSync(SUMMARY_CSV_PATH, csvLines.join('\n') + '\n', 'utf-8');
  return summary;
}

async function main() {
  const opts = parseArgs(process.argv);
  fs.mkdirSync(RESULTS_DIR, { recursive: true });

  if (opts.reset && fs.existsSync(CHECKPOINT_PATH)) {
    fs.unlinkSync(CHECKPOINT_PATH);
  }

  const benchmark = JSON.parse(fs.readFileSync(BENCHMARK_PATH, 'utf-8'));
  const clauses = benchmark.clauses.slice(0, opts.limit);

  const completedMap = new Map();
  if (fs.existsSync(CHECKPOINT_PATH)) {
    const lines = fs.readFileSync(CHECKPOINT_PATH, 'utf-8').split('\n').filter(Boolean);
    for (const line of lines) {
      const rec = JSON.parse(line);
      completedMap.set(`${rec.config}::${rec.benchmark_id}`, rec);
    }
  }

  const generatorClient = getGeneratorClient();
  const judgeClient = getJudgeClient();
  console.log(
    `[ablation] clauses=${clauses.length} configs=${opts.configs.join(',')} resumed=${completedMap.size}`
  );

  for (const cfg of opts.configs) {
    for (const item of clauses) {
      const key = `${cfg}::${item.benchmark_id}`;
      if (completedMap.has(key)) continue;

      const rec = await runConfigOnItem(cfg, item, {
        generatorClient,
        judgeClient,
        includeHinglish: opts.includeHinglish,
      });
      completedMap.set(key, rec);
      fs.appendFileSync(CHECKPOINT_PATH, JSON.stringify(rec) + '\n', 'utf-8');
      console.log(
        `[${cfg}] ${item.benchmark_id} status=${rec.final_status} retries=${rec.retries_used} calls=${rec.llm_calls}`
      );

      if (opts.delayMs > 0) {
        await sleep(opts.delayMs);
      }
    }
  }

  const allRecords = [...completedMap.values()];
  const summary = writeOutputs(allRecords, opts.configs);
  console.log('\n=== Ablation Summary ===');
  console.table(
    summary.map((s) => ({
      config: s.config,
      n: s.total_clauses,
      verified_pct: s.verified_rate_pct,
      '1st': s.attempt_distribution.first_try,
      r1: s.attempt_distribution.regen_1,
      r2: s.attempt_distribution.regen_2,
      r3: s.attempt_distribution.regen_3,
      fail: s.attempt_distribution.never_passed,
      avg_calls: s.avg_llm_calls,
      avg_ms: s.avg_latency_ms,
      hinglish_pct: s.hinglish_pass_rate_pct,
    }))
  );
}

if (process.argv[1] && path.resolve(process.argv[1]) === fileURLToPath(import.meta.url)) {
  main().catch((err) => {
    console.error('[ablation] Fatal error:', err);
    process.exit(1);
  });
}

