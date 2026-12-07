import { generateSpanGroundedExplanation } from './generator.js';
import { translateToHinglishWithGuard } from './hinglish.js';
import { getGeneratorClient, getJudgeClient } from './llmAdapter.js';
import { runDeterministicStage, runSemanticJudgeStage } from './verifier.js';

export const MAX_RETRIES = 3;

/**
 * Orchestrates span-grounded generation, 2-stage hybrid verification, bounded self-correction,
 * and post-verification Hinglish translation for a single clause.
 */
export async function processClause(clause, docClauses, mode = 'full', deps = {}) {
  const startedAt = Date.now();
  const generatorClient = deps.generatorClient ?? getGeneratorClient();
  const judgeClient = deps.judgeClient ?? getJudgeClient();
  const includeHinglish = Boolean(deps.includeHinglish);

  const maxAttempts = mode === 'full' ? 1 + MAX_RETRIES : 1;
  const attempts = [];
  let totalLlmCalls = 0;
  let retryContext = null;

  for (let attemptNum = 1; attemptNum <= maxAttempts; attemptNum += 1) {
    let generatorOutput = null;
    let deterministicReport = null;
    let semanticJudgeReport = null;
    let feedbackForNext = '';

    try {
      totalLlmCalls += 1;
      generatorOutput = await generateSpanGroundedExplanation(
        generatorClient,
        clause,
        docClauses,
        retryContext
      );
    } catch (err) {
      feedbackForNext = err instanceof Error ? err.message : 'Generator failed to return valid JSON.';
      attempts.push({
        attempt_number: attemptNum,
        generator_output: null,
        deterministic_report: { passed: false, failures: [feedbackForNext] },
        semantic_judge_report: null,
        feedback_sent: feedbackForNext,
      });
      retryContext = { previousAttempt: null, feedback: feedbackForNext };
      continue;
    }

    // Ablation baseline: plain mode runs 1 generation without verification gates
    if (mode === 'plain') {
      attempts.push({
        attempt_number: attemptNum,
        generator_output: generatorOutput,
        deterministic_report: null,
        semantic_judge_report: null,
        feedback_sent: '',
      });
      return {
        clause_id: clause.clause_id,
        config_mode: mode,
        attempts,
        final_status: 'unverified',
        final_english: null,
        final_hinglish: null,
        hinglish_check_passed: null,
        latency_ms: Date.now() - startedAt,
        total_llm_calls: totalLlmCalls,
      };
    }

    // Stage 1: Deterministic Gate
    deterministicReport = runDeterministicStage(generatorOutput, docClauses);
    if (!deterministicReport.passed) {
      feedbackForNext = deterministicReport.feedback;
      attempts.push({
        attempt_number: attemptNum,
        generator_output: generatorOutput,
        deterministic_report: {
          passed: false,
          failures: deterministicReport.failures,
        },
        semantic_judge_report: null,
        feedback_sent: feedbackForNext,
      });
      retryContext = { previousAttempt: generatorOutput, feedback: feedbackForNext };
      continue;
    }

    // Stage 2: Cross-Model Claim-Level Semantic Judge
    try {
      totalLlmCalls += 1;
      semanticJudgeReport = await runSemanticJudgeStage(
        deterministicReport.cited_clauses,
        generatorOutput.explanation,
        judgeClient
      );
    } catch (err) {
      const judgeErr = err instanceof Error ? err.message : 'Semantic judge failed.';
      semanticJudgeReport = { passed: false, verdict: 'unsupported', claims: [], feedback: judgeErr };
    }

    attempts.push({
      attempt_number: attemptNum,
      generator_output: generatorOutput,
      deterministic_report: {
        passed: true,
        failures: [],
      },
      semantic_judge_report: semanticJudgeReport,
      feedback_sent: semanticJudgeReport.passed ? '' : semanticJudgeReport.feedback,
    });

    if (semanticJudgeReport.passed) {
      let finalHinglish = null;
      let hinglishPassed = null;

      if (includeHinglish) {
        const hRes = await translateToHinglishWithGuard(
          generatorOutput.explanation,
          generatorOutput.cited_clause_ids,
          generatorClient
        );
        totalLlmCalls += hRes.llmCalls;
        finalHinglish = hRes.hinglish;
        hinglishPassed = hRes.passed;
      }

      return {
        clause_id: clause.clause_id,
        config_mode: mode,
        attempts,
        final_status: 'verified',
        final_english: generatorOutput.explanation,
        final_hinglish: finalHinglish,
        hinglish_check_passed: hinglishPassed,
        latency_ms: Date.now() - startedAt,
        total_llm_calls: totalLlmCalls,
      };
    }

    retryContext = {
      previousAttempt: generatorOutput,
      feedback: semanticJudgeReport.feedback,
    };
  }

  // Honest Abstention: after initial + 3 retries (or verify_only failure), withhold failed explanation
  return {
    clause_id: clause.clause_id,
    config_mode: mode,
    attempts,
    final_status: 'unverified',
    final_english: null,
    final_hinglish: null,
    hinglish_check_passed: null,
    latency_ms: Date.now() - startedAt,
    total_llm_calls: totalLlmCalls,
  };
}

