import {
  LLM_PROVIDER,
  MAX_TEXT_CHARS,
  VALID_SOURCES,
  VALID_TARGETS,
  checkRateLimit,
  formatAiError,
  jsonResponse,
  logOp,
  makeRequestId,
  optionsResponse,
  readBoundedJson,
  translateTextWithAI,
} from "../_shared/bhasha.js";

export function onRequestOptions() {
  return optionsResponse();
}

export async function onRequestPost({ request, env }) {
  const tStart = Date.now();
  const reqId = makeRequestId("tr");

  const rl = checkRateLimit(request, 30);
  if (!rl.allowed) {
    logOp("rate_limited", { route: "/api/translate-text", status: 429, ms: Date.now() - tStart, error_code: "RATE_LIMITED" });
    return jsonResponse({
      schema_version: "1.0",
      request_id: reqId,
      input_type: "text",
      status: "error",
      timings_ms: { total: Date.now() - tStart },
      error: { code: "INTERNAL", message: `Too many requests. Please wait ${rl.retryAfterSec}s and try again.` },
    }, 429, { "Retry-After": String(rl.retryAfterSec) });
  }

  if (!env || !env.AI) {
    return jsonResponse({
      schema_version: "1.0",
      request_id: reqId,
      input_type: "text",
      status: "error",
      source_lang: "auto",
      target_lang: "en",
      timings_ms: { total: Date.now() - tStart },
      error: { code: "INTERNAL", message: "Cloudflare Workers AI binding (AI) is not configured." },
    }, 503);
  }

  const parsed = await readBoundedJson(request);
  if (parsed.error) {
    return jsonResponse({
      schema_version: "1.0",
      request_id: reqId,
      input_type: "text",
      status: "error",
      timings_ms: { total: Date.now() - tStart },
      error: { code: "INTERNAL", message: parsed.error },
    }, parsed.status);
  }

  const body = parsed.data || {};
  const text = typeof body.text === "string" ? body.text.trim() : "";
  const rawSrc = typeof body.source_lang === "string" ? body.source_lang.trim().toLowerCase() : "auto";
  const rawTgt = typeof body.target_lang === "string" ? body.target_lang.trim().toLowerCase() : "en";
  const src = VALID_SOURCES.has(rawSrc) ? rawSrc : "auto";
  const tgt = VALID_TARGETS.has(rawTgt) ? rawTgt : "en";

  if (!text) {
    return jsonResponse({
      schema_version: "1.0",
      request_id: reqId,
      input_type: "text",
      status: "error",
      source_lang: src,
      target_lang: tgt,
      timings_ms: { total: Date.now() - tStart },
      error: { code: "INTERNAL", message: "Please enter text to translate." },
    }, 400);
  }
  if (text.length > MAX_TEXT_CHARS) {
    return jsonResponse({
      schema_version: "1.0",
      request_id: reqId,
      input_type: "text",
      status: "error",
      source_lang: src,
      target_lang: tgt,
      timings_ms: { total: Date.now() - tStart },
      error: { code: "INTERNAL", message: `Text exceeds the ${MAX_TEXT_CHARS}-character free-tier limit.` },
    }, 400);
  }

  try {
    const res = await translateTextWithAI(env.AI, text, src, tgt);
    const totalMs = Date.now() - tStart;
    logOp("translate_text", { route: "/api/translate-text", status: "ok", source_lang: res.detected_source_lang, target_lang: tgt, ms: totalMs });
    return jsonResponse({
      schema_version: "1.0",
      request_id: reqId,
      input_type: "text",
      status: "ok",
      original_text: text,
      translated_text: res.translated_text,
      source_lang: src,
      detected_source_lang: res.detected_source_lang,
      target_lang: tgt,
      provider: res.provider,
      timings_ms: {
        decode: null,
        asr: null,
        nlu: null,
        translation: res.latency_ms,
        total: totalMs,
      },
      error: null,
    });
  } catch (err) {
    const info = formatAiError(err, "Translation failed. Please retry.");
    const totalMs = Date.now() - tStart;
    logOp("translate_text_error", { route: "/api/translate-text", status: "error", source_lang: src, target_lang: tgt, ms: totalMs, error_code: info.status === 429 ? "QUOTA_EXHAUSTED" : "INTERNAL" });
    return jsonResponse({
      schema_version: "1.0",
      request_id: reqId,
      input_type: "text",
      status: "error",
      original_text: text,
      source_lang: src,
      detected_source_lang: src,
      target_lang: tgt,
      provider: LLM_PROVIDER,
      timings_ms: { total: totalMs },
      error: { code: info.code, message: info.message },
    }, info.status === 429 ? 429 : 200);
  }
}
