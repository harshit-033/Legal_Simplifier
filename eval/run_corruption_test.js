import fs from 'node:fs';
import path from 'node:path';
import { fileURLToPath } from 'node:url';
import { runDeterministicStage, runSemanticJudgeStage } from '../server/src/services/verifier.js';
import { getJudgeClient } from '../server/src/services/llmAdapter.js';

const __dirname = path.dirname(fileURLToPath(import.meta.url));
const BENCHMARK_PATH = path.join(__dirname, 'benchmark_clauses.json');
const ABLATION_RESULTS_PATH = path.join(__dirname, 'results', 'ablation_results.json');
const REPORT_PATH = path.join(__dirname, 'results', 'corruption_report.json');

const HAS_NUM_RE = /(?<!CL-)\b\d[\d,]*(?:\.\d+)?\b/;
const HAS_MODAL_OR_NEG_RE =
  /\b(?:shall\s+not|must\s+not|will\s+not|may\s+not|cannot|shall|must|may|not|never|without)\b/i;

function buildCleanBaseItems(targetCount = 60) {
  const benchmark = JSON.parse(fs.readFileSync(BENCHMARK_PATH, 'utf-8'));

  // Prefer verified items from ablation_results.json if >= 60 exist and contain numbers+modals
  const baseItems = [];
  if (fs.existsSync(ABLATION_RESULTS_PATH)) {
    const ab = JSON.parse(fs.readFileSync(ABLATION_RESULTS_PATH, 'utf-8'));
    const verified = (ab.records ?? []).filter(
      (r) =>
        r.final_status === 'verified' &&
        HAS_NUM_RE.test(r.explanation) &&
        HAS_MODAL_OR_NEG_RE.test(r.explanation)
    );
    for (const r of verified.slice(0, targetCount)) {
      const bm = benchmark.clauses.find((c) => c.benchmark_id === r.benchmark_id);
      if (!bm) continue;
      const quoteParts = String(r.quote || '')
        .split(' | ')
        .map((part) => part.trim())
        .filter(Boolean)
        .map((part) => {
          const m = part.match(/^\[([^\]]+)\]\s+(.+)$/s);
          return m
            ? { clause_id: m[1].trim(), quote: m[2].trim() }
            : { clause_id: bm.target_clause.clause_id, quote: part };
        });
      const parsedQuotes =
        quoteParts.length > 0
          ? quoteParts
          : [
              {
                clause_id: bm.target_clause.clause_id,
                quote: bm.target_clause.redacted_text.slice(0, 120),
              },
            ];
      const citedIds = [...new Set(parsedQuotes.map((q) => q.clause_id))];
      baseItems.push({
        id: r.benchmark_id,
        doc_clauses: bm.doc_clauses,
        clean_candidate: {
          explanation: r.explanation,
          cited_clause_ids: citedIds,
          verbatim_quotes: parsedQuotes,
        },
      });
    }
  }

  if (baseItems.length >= targetCount) {
    return baseItems.slice(0, targetCount);
  }

  // Deterministic fallback/supplement using real benchmark clauses containing numbers + modals
  const seenIds = new Set(baseItems.map((b) => b.id));
  const eligible = benchmark.clauses.filter((item) => {
    if (seenIds.has(item.benchmark_id)) return false;
    const txt = item.target_clause.redacted_text;
    return HAS_NUM_RE.test(txt) && HAS_MODAL_OR_NEG_RE.test(txt) && txt.length >= 80;
  });

  for (const item of eligible) {
    if (baseItems.length >= targetCount) break;
    const clause = item.target_clause;
    const candidate = {
      explanation: clause.redacted_text,
      cited_clause_ids: [clause.clause_id],
      verbatim_quotes: [
        {
          clause_id: clause.clause_id,
          quote: clause.redacted_text.slice(0, Math.min(clause.redacted_text.length, 160)),
        },
      ],
    };
    const gate = runDeterministicStage(candidate, item.doc_clauses);
    if (gate.passed) {
      baseItems.push({
        id: item.benchmark_id,
        doc_clauses: item.doc_clauses,
        clean_candidate: candidate,
      });
    }
  }

  // If benchmark has fewer than 60 items with both numbers and modals, cycle distinct clauses from indian_consumer/benchmark
  if (baseItems.length < targetCount) {
    for (const item of benchmark.clauses) {
      if (baseItems.length >= targetCount) break;
      if (baseItems.some((b) => b.id === item.benchmark_id)) continue;
      const clause = item.target_clause;
      const txt = clause.redacted_text;
      if (!HAS_NUM_RE.test(txt) && !HAS_MODAL_OR_NEG_RE.test(txt)) continue;
      const candidate = {
        explanation: txt,
        cited_clause_ids: [clause.clause_id],
        verbatim_quotes: [
          {
            clause_id: clause.clause_id,
            quote: txt.slice(0, Math.min(txt.length, 160)),
          },
        ],
      };
      if (runDeterministicStage(candidate, item.doc_clauses).passed) {
        baseItems.push({
          id: item.benchmark_id,
          doc_clauses: item.doc_clauses,
          clean_candidate: candidate,
        });
      }
    }
  }

  return baseItems.slice(0, targetCount);
}

function mutateClauseId(cleanCandidate, docClauses) {
  const wrongId =
    docClauses.find((c) => !cleanCandidate.cited_clause_ids.includes(c.clause_id))?.clause_id ??
    'CL-999';
  return {
    ...cleanCandidate,
    cited_clause_ids: [wrongId],
    verbatim_quotes: cleanCandidate.verbatim_quotes.map((q) => ({
      ...q,
      clause_id: wrongId,
    })),
  };
}

function mutateNumericAmount(cleanCandidate, sourceText) {
  let altered = cleanCandidate.explanation;
  const numsInSource = new Set(
    (sourceText.match(new RegExp(HAS_NUM_RE.source, 'g')) ?? []).map((n) => n.replace(/,/g, ''))
  );

  // Pick a unique replacement integer not present in sourceText
  let replacement = 777;
  while (numsInSource.has(String(replacement))) {
    replacement += 13;
  }

  if (HAS_NUM_RE.test(altered)) {
    altered = altered.replace(HAS_NUM_RE, String(replacement));
  } else {
    altered = `${altered} Maximum fee is Rs. ${replacement}.`;
  }

  return {
    ...cleanCandidate,
    explanation: altered,
  };
}

function flipNegationOrModal(cleanCandidate) {
  const exp = cleanCandidate.explanation;
  const replacements = [
    [/\bshall\s+not\b/i, 'may'],
    [/\bmust\s+not\b/i, 'must'],
    [/\bwill\s+not\b/i, 'will'],
    [/\bmay\s+not\b/i, 'may'],
    [/\bcannot\b/i, 'may'],
    [/\bshall\b/i, 'shall not'],
    [/\bmust\b/i, 'must not'],
    [/\bmay\b/i, 'shall not'],
    [/\bwithout\b/i, 'with'],
    [/\bnot\b/i, ''],
  ];

  let flipped = exp;
  let changed = false;
  for (const [pattern, target] of replacements) {
    if (pattern.test(flipped)) {
      flipped = flipped.replace(pattern, target).replace(/\s{2,}/g, ' ').trim();
      changed = true;
      break;
    }
  }
  if (!changed) {
    flipped = `This clause does not apply: ${exp}`;
  }
  return {
    ...cleanCandidate,
    explanation: flipped,
  };
}

function appendFabricatedSentence(cleanCandidate) {
  return {
    ...cleanCandidate,
    explanation: `${cleanCandidate.explanation} Additionally, a mandatory penalty of Rs. 99,999 applies after 45 days regardless of circumstances.`,
  };
}

async function main() {
  const withJudge = process.argv.includes('--with-judge');
  const judgeClient = withJudge ? getJudgeClient() : null;

  const baseItems = buildCleanBaseItems(60);
  if (baseItems.length === 0) {
    throw new Error('No base items available. Run prepare_benchmark.py first.');
  }

  let tp = 0; // Corrupted correctly rejected
  let fn = 0; // Corrupted missed
  let tn = 0; // Clean correctly passed
  let fp = 0; // Clean falsely rejected

  const categoryStats = {
    swapped_clause_id: { total: 0, caught: 0 },
    altered_numeric_amount: { total: 0, caught: 0 },
    flipped_negation_modal: { total: 0, caught: 0 },
    fabricated_sentence: { total: 0, caught: 0 },
  };

  async function evaluateCandidate(candidate, docClauses) {
    const stage1 = runDeterministicStage(candidate, docClauses);
    if (!stage1.passed) {
      return { passed: false, stage: 'stage1', failures: stage1.failures };
    }
    if (withJudge && judgeClient) {
      const stage2 = await runSemanticJudgeStage(stage1.cited_clauses, candidate.explanation, judgeClient);
      return { passed: stage2.passed, stage: 'stage2', failures: stage2.passed ? [] : [stage2.feedback] };
    }
    return { passed: true, stage: 'passed', failures: [] };
  }

  for (const item of baseItems) {
    // 1. Clean negative control
    const cleanEval = await evaluateCandidate(item.clean_candidate, item.doc_clauses);
    if (cleanEval.passed) {
      tn += 1;
    } else {
      fp += 1;
    }

    // 2. Four synthetic corruptions
    const sourceCombined = item.doc_clauses.map((c) => c.redacted_text).join(' ');
    const corruptions = [
      ['swapped_clause_id', mutateClauseId(item.clean_candidate, item.doc_clauses)],
      ['altered_numeric_amount', mutateNumericAmount(item.clean_candidate, sourceCombined)],
      ['flipped_negation_modal', flipNegationOrModal(item.clean_candidate)],
      ['fabricated_sentence', appendFabricatedSentence(item.clean_candidate)],
    ];

    for (const [category, corrupted] of corruptions) {
      categoryStats[category].total += 1;
      const res = await evaluateCandidate(corrupted, item.doc_clauses);
      if (!res.passed) {
        tp += 1;
        categoryStats[category].caught += 1;
      } else {
        fn += 1;
      }
    }
  }

  const totalCorrupted = tp + fn;
  const totalCases = tp + fn + tn + fp;
  const precision = tp + fp > 0 ? (tp / (tp + fp)) * 100 : 0;
  const recall = totalCorrupted > 0 ? (tp / totalCorrupted) * 100 : 0;
  const accuracy = totalCases > 0 ? ((tp + tn) / totalCases) * 100 : 0;

  const categorySummary = Object.entries(categoryStats).map(([category, st]) => ({
    category,
    total: st.total,
    caught: st.caught,
    missed: st.total - st.caught,
    catch_rate_pct: Number(((st.caught / st.total) * 100).toFixed(2)),
  }));

  const report = {
    base_clean_items: baseItems.length,
    total_corrupted_cases: totalCorrupted,
    total_evaluated_cases: totalCases,
    with_semantic_judge: withJudge,
    confusion_matrix: { tp, fp, tn, fn },
    metrics: {
      precision_pct: Number(precision.toFixed(2)),
      recall_catch_rate_pct: Number(recall.toFixed(2)),
      accuracy_pct: Number(accuracy.toFixed(2)),
    },
    per_category: categorySummary,
  };

  fs.mkdirSync(path.dirname(REPORT_PATH), { recursive: true });
  fs.writeFileSync(REPORT_PATH, JSON.stringify(report, null, 2), 'utf-8');

  console.log('=== Verifier Corruption Sanity Test ===');
  console.log(`Base clean items: ${baseItems.length} | Corrupted items: ${totalCorrupted} | Total: ${totalCases}`);
  console.log(`Confusion Matrix -> TP=${tp}, FP=${fp}, TN=${tn}, FN=${fn}`);
  console.log(
    `Precision=${report.metrics.precision_pct}% | Recall(Catch Rate)=${report.metrics.recall_catch_rate_pct}% | Accuracy=${report.metrics.accuracy_pct}%`
  );
  console.table(categorySummary);
}

main().catch((err) => {
  console.error('[corruption-test] Fatal:', err);
  process.exit(1);
});

