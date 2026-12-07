import mongoose, { Schema } from 'mongoose';

const AttemptSchema = new Schema(
  {
    attempt_number: { type: Number, required: true },
    generator_output: { type: Schema.Types.Mixed, default: null },
    deterministic_report: { type: Schema.Types.Mixed, default: null },
    semantic_judge_report: { type: Schema.Types.Mixed, default: null },
    feedback_sent: { type: String, default: '' },
  },
  { _id: false }
);

const ClauseRunSchema = new Schema(
  {
    document_id: { type: String, required: true, index: true },
    clause_id: { type: String, required: true },
    config_mode: {
      type: String,
      enum: ['plain', 'verify_only', 'full'],
      required: true,
    },
    attempts: { type: [AttemptSchema], default: [] },
    final_status: {
      type: String,
      enum: ['verified', 'unverified'],
      required: true,
    },
    final_english: { type: String, default: null },
    final_hinglish: { type: String, default: null },
    hinglish_check_passed: { type: Boolean, default: null },
    latency_ms: { type: Number, required: true },
    total_llm_calls: { type: Number, required: true },
  },
  { timestamps: { createdAt: 'created_at', updatedAt: false } }
);

export const ClauseRunModel =
  mongoose.models.ClauseRun ?? mongoose.model('ClauseRun', ClauseRunSchema);

