import {
  LLM_PROVIDER,
  MAX_AUDIO_BYTES,
  VALID_SOURCES,
  VALID_TARGETS,
  formatAiError,
  jsonResponse,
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
    return jsonResponse({
      schema_version: "1.0",
      request_id: reqId,
      input_type: inputType,
      status: "error",
      source_lang: src,
      target_lang: tgt,
      timings_ms: { decode: 0, asr: asr.asr_ms || null, total: Date.now() - tStart },
      error: asr.error,
    });
  }

  const effectiveSrc =
    src === "auto" && (asr.language === "hi" || asr.language === "te" || asr.language === "en")
      ? asr.language
      : src;

  try {
    const tr = await translateTextWithAI(env.AI, asr.text, effectiveSrc, tgt);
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
        total: Date.now() - tStart,
      },
      error: null,
    });
  } catch (err) {
    const info = formatAiError(err, "Translation failed after speech transcription.");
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
      timings_ms: { decode: 0, asr: asr.asr_ms, total: Date.now() - tStart },
      error: { code: info.code, message: info.message },
    });
  }
}
