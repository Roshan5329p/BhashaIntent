import {
  MAX_TEXT_CHARS,
  checkRateLimit,
  jsonResponse,
  logOp,
  makeRequestId,
  optionsResponse,
  readBoundedJson,
  runPublicServiceNLU,
} from "../_shared/bhasha.js";

export function onRequestOptions() {
  return optionsResponse();
}

export async function onRequestPost({ request, env }) {
  const tStart = Date.now();
  const reqId = makeRequestId("pt");

  const rl = checkRateLimit(request, 30);
  if (!rl.allowed) {
    logOp("rate_limited", { route: "/api/predict-text", status: 429, ms: Date.now() - tStart, error_code: "RATE_LIMITED" });
    return jsonResponse({
      schema_version: "1.0",
      request_id: reqId,
      input_type: "text",
      status: "error",
      language_pair: { value: "hi-en", source: "default" },
      error: { code: "INTERNAL", message: `Too many requests. Please wait ${rl.retryAfterSec}s and try again.` },
    }, 429, { "Retry-After": String(rl.retryAfterSec) });
  }

  if (!env || !env.AI) {
    return jsonResponse({
      schema_version: "1.0",
      request_id: reqId,
      input_type: "text",
      status: "error",
      language_pair: { value: "hi-en", source: "default" },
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
      language_pair: { value: "hi-en", source: "default" },
      error: { code: "INTERNAL", message: parsed.error },
    }, parsed.status);
  }

  const body = parsed.data || {};
  const text = typeof body.text === "string" ? body.text.trim() : "";
  const languagePair = body.language_pair === "te-en" ? "te-en" : "hi-en";
  const referenceDate = typeof body.reference_date === "string" ? body.reference_date : null;
  const context = body.context && typeof body.context === "object" ? body.context : null;

  if (!text) {
    return jsonResponse({
      schema_version: "1.0",
      request_id: reqId,
      input_type: "text",
      status: "error",
      language_pair: { value: languagePair, source: "supplied" },
      error: { code: "INTERNAL", message: "Text input is required." },
    }, 400);
  }
  if (text.length > MAX_TEXT_CHARS) {
    return jsonResponse({
      schema_version: "1.0",
      request_id: reqId,
      input_type: "text",
      status: "error",
      language_pair: { value: languagePair, source: "supplied" },
      error: { code: "INTERNAL", message: `Text exceeds the ${MAX_TEXT_CHARS}-character free-tier limit.` },
    }, 400);
  }

  const response = await runPublicServiceNLU(env.AI, {
    text,
    languagePair,
    referenceDate,
    context,
    inputType: "text",
    requestId: reqId,
  });
  logOp("predict_text", { route: "/api/predict-text", status: response.status, source_lang: languagePair, ms: Date.now() - tStart, error_code: response.error?.code });
  return jsonResponse(response);
}
