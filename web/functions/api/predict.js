import {
  MAX_AUDIO_BYTES,
  checkRateLimit,
  jsonResponse,
  logOp,
  makeRequestId,
  optionsResponse,
  runPublicServiceNLU,
  transcribeAudioWithAI,
} from "../_shared/bhasha.js";

export function onRequestOptions() {
  return optionsResponse();
}

export async function onRequestPost({ request, env }) {
  const tStart = Date.now();
  const reqId = makeRequestId("pa");

  const rl = checkRateLimit(request, 20);
  if (!rl.allowed) {
    logOp("rate_limited", { route: "/api/predict", status: 429, ms: Date.now() - tStart, error_code: "RATE_LIMITED" });
    return jsonResponse({
      schema_version: "1.0",
      request_id: reqId,
      input_type: "upload",
      status: "error",
      language_pair: { value: "hi-en", source: "default" },
      error: { code: "INTERNAL", message: `Too many audio requests. Please wait ${rl.retryAfterSec}s and try again.` },
    }, 429, { "Retry-After": String(rl.retryAfterSec) });
  }

  if (!env || !env.AI) {
    return jsonResponse({
      schema_version: "1.0",
      request_id: reqId,
      input_type: "upload",
      status: "error",
      language_pair: { value: "hi-en", source: "default" },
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
      language_pair: { value: "hi-en", source: "default" },
      error: { code: "INVALID_AUDIO", message: "Expected multipart/form-data with an 'audio' file." },
    }, 400);
  }

  const audioFile = formData.get("audio");
  const lp = String(formData.get("language_pair") || "hi-en") === "te-en" ? "te-en" : "hi-en";
  const inType = String(formData.get("input_type") || "upload") === "microphone" ? "microphone" : "upload";
  const refDate = formData.get("reference_date") ? String(formData.get("reference_date")) : null;

  let context = null;
  const rawCtx = formData.get("context");
  if (rawCtx) {
    try {
      context = JSON.parse(String(rawCtx));
    } catch {
      context = null;
    }
  }

  if (!audioFile || typeof audioFile.arrayBuffer !== "function") {
    return jsonResponse({
      schema_version: "1.0",
      request_id: reqId,
      input_type: inType,
      status: "error",
      language_pair: { value: lp, source: "supplied" },
      error: { code: "INVALID_AUDIO", message: "Missing audio file." },
    }, 400);
  }

  if (audioFile.size > MAX_AUDIO_BYTES) {
    return jsonResponse({
      schema_version: "1.0",
      request_id: reqId,
      input_type: inType,
      status: "error",
      language_pair: { value: lp, source: "supplied" },
      error: { code: "INVALID_AUDIO", message: "Audio file exceeds the 3 MB free-tier cloud limit (~20s recording)." },
    });
  }

  // Explicitly pass Telugu language conditioning for te-en; keep auto-detect for hi-en code-mixing.
  const audioBytes = new Uint8Array(await audioFile.arrayBuffer());
  const asr = await transcribeAudioWithAI(env.AI, audioBytes, lp === "te-en" ? "te" : "auto");
  if (asr.error) {
    return jsonResponse({
      schema_version: "1.0",
      request_id: reqId,
      input_type: inType,
      status: "error",
      language_pair: { value: lp, source: "supplied" },
      timings_ms: { decode: 0, asr: asr.asr_ms || null, total: asr.asr_ms || 0 },
      error: asr.error,
    });
  }

  const response = await runPublicServiceNLU(env.AI, {
    text: asr.text,
    languagePair: lp,
    referenceDate: refDate,
    context,
    inputType: inType,
    requestId: reqId,
    decodeMs: 0,
    asrMs: asr.asr_ms,
    asrModel: asr.model,
  });
  logOp("predict_audio", { route: "/api/predict", status: response.status, source_lang: lp, ms: Date.now() - tStart, error_code: response.error?.code });
  return jsonResponse(response);
}
