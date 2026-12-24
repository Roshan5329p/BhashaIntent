import {
  ASR_MODEL,
  INTENT_MODEL_VERSION,
  jsonResponse,
  optionsResponse,
} from "../_shared/bhasha.js";

export function onRequestOptions() {
  return optionsResponse();
}

export function onRequestGet({ env }) {
  const hasAI = Boolean(env && env.AI);
  return jsonResponse({
    status: hasAI ? "ok" : "degraded",
    ready: hasAI,
    asr_backend: "cf-whisper",
    asr_model: ASR_MODEL,
    asr_revision: null,
    intent_model_version: INTENT_MODEL_VERSION,
    two_witness_supported: false,
    device: "cloudflare-edge",
  });
}
