import {
  LLM_PROVIDER,
  MAX_AUDIO_BYTES,
  VALID_SOURCES,
  VALID_TARGETS,
  checkRateLimit,
  formatAiError,
  jsonResponse,
  logOp,
  makeRequestId,
  optionsResponse,
  transcribeAudioWithAI,
  translateTextWithAI,
} from "../_shared/bhasha.js";

export function onRequestOptions() {
  return optionsResponse();
}

export async function onRequestPost({ request, env }) {
  const tStart = Date.now();
  const reqId = makeRequestId("tra");

  const rl = checkRateLimit(request, 20);
  if (!rl.allowed) {
    logOp("rate_limited", { route: "/api/translate-audio", status: 429, ms: Date.now() - tStart, error_code: "RATE_LIMITED" });
    return jsonResponse({
      schema_version: "1.0",
      request_id: reqId,
      input_type: "upload",
      status: "error",
      timings_ms: { total: Date.now() - tStart },
      error: { code: "INTERNAL", message: `Too many audio requests. Please wait ${rl.retryAfterSec}s and try again.` },
    }, 429, { "Retry-After": String(rl.retryAfterSec) });
  }

  if (!env || !env.AI) {
    return jsonResponse({
      schema_version: "1.0",
      request_id: reqId,
      input_type: "upload",
      status: "error",
      source_lang: "auto",
      target_lang: "en",
      timings_ms: { total: Date.now() - tStart },
      error: { code: "INTERNAL", message: "Cloudflare Workers AI binding (AI) is not configured." },
    }, 503);
  }

  let formData;
  try {
    formData = await request.formData();
  } catch {
    return jsonResponse({
      schema_version: "1.0",
      request_id: reqId,
      input_type: "upload",
      status: "error",
      timings_ms: { total: Date.now() - tStart },
      error: { code: "INVALID_AUDIO", message: "Expected multipart/form-data with an 'audio' file." },
    }, 400);
  }

  const audioFile = formData.get("audio");
  const rawSrc = String(formData.get("source_lang") || "auto").trim().toLowerCase();
  const rawTgt = String(formData.get("target_lang") || "en").trim().toLowerCase();
  const rawInputType = String(formData.get("input_type") || "upload").trim().toLowerCase();
  const src = VALID_SOURCES.has(rawSrc) ? rawSrc : "auto";
  const tgt = VALID_TARGETS.has(rawTgt) ? rawTgt : "en";
  const inputType = rawInputType === "microphone" ? "microphone" : "upload";

  if (!audioFile || typeof audioFile.arrayBuffer !== "function") {
    return jsonResponse({
      schema_version: "1.0",
      request_id: reqId,
      input_type: inputType,
      status: "error",
      source_lang: src,
      target_lang: tgt,
      timings_ms: { total: Date.now() - tStart },
      error: { code: "INVALID_AUDIO", message: "Missing audio file." },
    }, 400);
  }

  if (audioFile.size > MAX_AUDIO_BYTES) {
    return jsonResponse({
      schema_version: "1.0",
      request_id: reqId,
      input_type: inputType,
      status: "error",
      source_lang: src,
      target_lang: tgt,
      timings_ms: { total: Date.now() - tStart },
      error: { code: "INVALID_AUDIO", message: "Audio file exceeds the 3 MB free-tier cloud limit (~20s recording)." },
    });
  }

  const audioBytes = new Uint8Array(await audioFile.arrayBuffer());
  const asr = await transcribeAudioWithAI(env.AI, audioBytes, src);
  if (asr.error) {
    const totalMs = Date.now() - tStart;
    const isQuota = String(asr.error.message || "").toLowerCase().includes("quota");
    logOp("translate_audio_asr_error", { route: "/api/translate-audio", status: "error", source_lang: src, target_lang: tgt, ms: totalMs, error_code: isQuota ? "QUOTA_EXHAUSTED" : asr.error.code });
    return jsonResponse({
      schema_version: "1.0",
      request_id: reqId,
      input_type: inputType,
      status: "error",
      source_lang: src,
      target_lang: tgt,
      timings_ms: { decode: 0, asr: asr.asr_ms || null, total: totalMs },
      error: asr.error,
    }, isQuota ? 429 : 200);
  }

  const effectiveSrc =
    src === "auto" && (asr.language === "hi" || asr.language === "te" || asr.language === "en")
      ? asr.language
      : src;

  try {
    const tr = await translateTextWithAI(env.AI, asr.text, effectiveSrc, tgt);
    const totalMs = Date.now() - tStart;
    logOp("translate_audio", { route: "/api/translate-audio", status: "ok", source_lang: tr.detected_source_lang || asr.language, target_lang: tgt, ms: totalMs });
    return jsonResponse({
      schema_version: "1.0",
      request_id: reqId,
      input_type: inputType,
      status: "ok",
      original_text: asr.text,
      translated_text: tr.translated_text,
      source_lang: src,
      detected_source_lang: tr.detected_source_lang || asr.language,
      target_lang: tgt,
      provider: `${asr.model} + ${tr.provider}`,
      timings_ms: {
        decode: 0,
        asr: asr.asr_ms,
        nlu: null,
        translation: tr.latency_ms,
        total: totalMs,
      },
      error: null,
    });
  } catch (err) {
    const info = formatAiError(err, "Translation failed after speech transcription.");
    const totalMs = Date.now() - tStart;
    logOp("translate_audio_mt_error", { route: "/api/translate-audio", status: "error", source_lang: src, target_lang: tgt, ms: totalMs, error_code: info.status === 429 ? "QUOTA_EXHAUSTED" : "INTERNAL" });
    return jsonResponse({
      schema_version: "1.0",
      request_id: reqId,
      input_type: inputType,
      status: "error",
      original_text: asr.text,
      source_lang: src,
      detected_source_lang: asr.language,
      target_lang: tgt,
      provider: LLM_PROVIDER,
      timings_ms: { decode: 0, asr: asr.asr_ms, total: totalMs },
      error: { code: info.code, message: info.message },
    }, info.status === 429 ? 429 : 200);
  }
}
