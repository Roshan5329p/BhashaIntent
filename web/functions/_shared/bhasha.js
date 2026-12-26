// Shared edge helpers for BhashaIntent Cloudflare Pages Functions.
// Runs entirely on Cloudflare Workers AI Free tier — no laptop, GPU, or tunnel required.

export const LLM_MODEL = "@cf/meta/llama-3.3-70b-instruct-fp8-fast";
export const LLM_PROVIDER = "cf-workers-ai-llama-3.3-70b";
export const ASR_MODEL = "@cf/openai/whisper-large-v3-turbo";
export const ASR_FALLBACK_MODEL = "@cf/openai/whisper";
export const INTENT_MODEL_VERSION = "cf-llama-3.3-70b-structured-v1";

export const MAX_TEXT_CHARS = 800;
export const MAX_BODY_BYTES = 8192;
export const MAX_AUDIO_BYTES = 3 * 1024 * 1024; // 3 MB (~20s compressed audio / ~90s 16kHz mono WAV)
export const MIN_AUDIO_BYTES = 100;

export const VALID_TARGETS = new Set(["en", "hi", "te"]);
export const VALID_SOURCES = new Set(["auto", "en", "hi", "te"]);

const DEVANAGARI_RE = /[\u0900-\u097F]/;
const TELUGU_RE = /[\u0C00-\u0C7F]/;

const LANG_NAMES = {
  en: "English",
  hi: "Hindi (Devanagari script)",
  te: "Telugu (Telugu script)",
};

export const SLOT_ENUMS = {
  service: ["electricity", "water", "property_tax", "gas"],
  complaint_category: [
    "power_outage",
    "water_supply",
    "streetlight",
    "garbage",
    "billing",
    "other",
  ],
};

export const SLOT_PATTERNS = {
  consumer_id: /^[0-9]{4,12}$/,
  application_id: /^[A-Za-z0-9-]{4,16}$/,
  appointment_id: /^[A-Za-z0-9-]{3,16}$/,
  date: /^[0-9]{4}-[0-9]{2}-[0-9]{2}$/,
};

export const ID_SLOTS = new Set(["consumer_id", "application_id", "appointment_id"]);

export const INTENT_SPECS = {
  CHECK_BILL: { required: ["service"], optional: ["consumer_id"], needs_confirmation: false },
  PAY_BILL: { required: ["service", "consumer_id"], optional: [], needs_confirmation: true },
  CHECK_APPLICATION_STATUS: { required: ["application_id"], optional: [], needs_confirmation: false },
  REGISTER_COMPLAINT: { required: ["complaint_category"], optional: ["location"], needs_confirmation: true },
  BOOK_APPOINTMENT: { required: ["date"], optional: ["service"], needs_confirmation: true },
  CANCEL_APPOINTMENT: {
    required: [],
    required_any_of: [["appointment_id"], ["date"]],
    optional: ["service"],
    needs_confirmation: true,
  },
  FIND_OFFICE: { required: ["location"], optional: ["service"], needs_confirmation: false },
  HELP: { required: [], optional: [], needs_confirmation: false },
  UNKNOWN: { required: [], optional: [], needs_confirmation: false },
};

export const CLARIFICATION_TEMPLATES = {
  service: {
    "hi-en": "Kaunsi service ke liye — electricity, water, property tax ya gas?",
    "te-en": "Ee service kosam — electricity, water, property tax leda gas?",
  },
  consumer_id: {
    "hi-en": "Kripya apna 4 se 12 digit ka consumer number batayein.",
    "te-en": "Dayachesi mee 4 nundi 12 digits consumer number cheppandi.",
  },
  application_id: {
    "hi-en": "Kripya apna application ID batayein.",
    "te-en": "Dayachesi mee application ID cheppandi.",
  },
  appointment_id: {
    "hi-en": "Cancel karne ke liye appointment ID ya exact date batayein.",
    "te-en": "Cancel cheyyadaniki mee appointment ID leda exact date cheppandi.",
  },
  complaint_category: {
    "hi-en": "Complaint kis baare mein hai — bijli, paani, streetlight, garbage ya billing?",
    "te-en": "Complaint deni gurinchi — current, neellu, streetlight, garbage leda billing?",
  },
  date: {
    "hi-en": "Appointment kis date ke liye chahiye?",
    "te-en": "Appointment ఏ date ki kavali? Dayachesi exact date cheppandi.",
  },
  location: {
    "hi-en": "Kripya apna area ya locality ka naam batayein.",
    "te-en": "Dayachesi mee area leda locality peru cheppandi.",
  },
  past_date: {
    "hi-en": "Yeh date beet chuki hai. Kripya aane wali koi date batayein.",
    "te-en": "Aa date ayipoyindi. Dayachesi mundu vache date cheppandi.",
  },
  action_negated: {
    "hi-en": "Aapne yeh action mana kiya hai. Kripya batayein aap kya karna chahte hain.",
    "te-en": "Meeru aa pani vaddu annaru. Dayachesi em cheyyalo cheppandi.",
  },
  ambiguous_intent: {
    "hi-en": "Mujhe pakka samajh nahi aaya — kya aap bill check, pay, complaint ya appointment chahte hain?",
    "te-en": "Naaku sarigga ardham kaledu — meeru bill check, pay, complaint leda appointment kavala?",
  },
};

export const SAMPLE_EXAMPLES = [
  {
    id: "sample_hi-en_check_bill_0001",
    language_pair: "hi-en",
    transcript: "Mera bijli bill check karo",
    example_type: "text_example",
    label: "Text example",
    reference_date: "2026-12-23",
  },
  {
    id: "sample_te-en_pay_bill_0002",
    language_pair: "te-en",
    transcript: "Na water bill pay cheyyi consumer number zero zero four five two one",
    example_type: "text_example",
    label: "Text example",
    reference_date: "2026-12-23",
  },
  {
    id: "sample_hi-en_book_appointment_0003",
    language_pair: "hi-en",
    transcript: "Electricity appointment book karo kal—nahi nahi, next Monday ke liye",
    example_type: "text_example",
    label: "Text example",
    reference_date: "2026-12-23",
  },
  {
    id: "sample_hi-en_register_complaint_0004",
    language_pair: "hi-en",
    transcript: "Madhapur mein subah se paani nahi aa raha hai, complaint register karo",
    example_type: "text_example",
    label: "Text example",
    reference_date: "2026-12-23",
  },
  {
    id: "sample_hi-en_check_bill_0005",
    language_pair: "hi-en",
    transcript: "Bill pay mat karna, sirf electricity amount check karo",
    example_type: "text_example",
    label: "Text example",
    reference_date: "2026-12-23",
  },
  {
    id: "sample_te-en_find_office_0006",
    language_pair: "te-en",
    transcript: "Nearest water service office ekkada undi?",
    example_type: "text_example",
    label: "Text example",
    reference_date: "2026-12-23",
  },
  {
    id: "sample_hi-en_unknown_0007",
    language_pair: "hi-en",
    transcript: "Is mahine electricity bill itna zyada kyun aaya aur aaj mausam kaisa hai?",
    example_type: "text_example",
    label: "Text example",
    reference_date: "2026-12-23",
  },
  {
    id: "sample_te-en_check_application_status_0008",
    language_pair: "te-en",
    transcript: "నా application APP-0042 status check చెయ్యి",
    example_type: "text_example",
    label: "Text example",
    reference_date: "2026-12-23",
  },
  {
    id: "sample_te-en_cancel_appointment_0009",
    language_pair: "te-en",
    transcript: "Na appointment APT-009 cancel cheyyi",
    example_type: "text_example",
    label: "Text example",
    reference_date: "2026-12-23",
  },
  {
    id: "sample_hi-en_help_0010",
    language_pair: "hi-en",
    transcript: "Tum kya kya kar sakte ho? Help chahiye",
    example_type: "text_example",
    label: "Text example",
    reference_date: "2026-12-23",
  },
];

export const CORS_HEADERS = {
  "Access-Control-Allow-Origin": "*",
  "Access-Control-Allow-Methods": "GET, POST, OPTIONS",
  "Access-Control-Allow-Headers": "Content-Type",
};

export function jsonResponse(payload, status = 200, extraHeaders = {}) {
  return new Response(JSON.stringify(payload), {
    status,
    headers: {
      "Content-Type": "application/json; charset=utf-8",
      "Cache-Control": "no-store",
      "X-Content-Type-Options": "nosniff",
      "Referrer-Policy": "strict-origin-when-cross-origin",
      ...CORS_HEADERS,
      ...extraHeaders,
    },
  });
}

// Lightweight per-isolate sliding-window rate limiter (no external DB or paid KV needed).
const RATE_BUCKETS = new Map();
const RATE_MAX_KEYS = 500;

export function checkRateLimit(request, maxPerMin = 30) {
  const ip =
    request.headers.get("CF-Connecting-IP") ||
    (request.headers.get("X-Forwarded-For") || "").split(",")[0].trim() ||
    "unknown";
  const now = Date.now();
  const cutoff = now - 60000;

  if (RATE_BUCKETS.size > RATE_MAX_KEYS) {
    for (const [key, tsList] of RATE_BUCKETS.entries()) {
      const kept = tsList.filter((t) => t > cutoff);
      if (kept.length === 0) RATE_BUCKETS.delete(key);
      else RATE_BUCKETS.set(key, kept);
    }
  }

  const hits = (RATE_BUCKETS.get(ip) || []).filter((t) => t > cutoff);
  if (hits.length >= maxPerMin) {
    RATE_BUCKETS.set(ip, hits);
    const retryAfterSec = Math.max(1, Math.ceil((hits[0] + 60000 - now) / 1000));
    return { allowed: false, retryAfterSec };
  }
  hits.push(now);
  RATE_BUCKETS.set(ip, hits);
  return { allowed: true, retryAfterSec: 0 };
}

export function resetRateLimitForTest() {
  RATE_BUCKETS.clear();
}

// Privacy-safe structured operational logger (NEVER logs user text, transcripts, or audio).
export function logOp(event, meta = {}) {
  const safe = {
    event,
    route: meta.route || null,
    status: meta.status || null,
    source_lang: meta.source_lang || null,
    target_lang: meta.target_lang || null,
    ms: typeof meta.ms === "number" ? meta.ms : null,
    error_code: meta.error_code || null,
  };
  console.log(JSON.stringify(safe));
}

export function optionsResponse() {
  return new Response(null, { status: 204, headers: CORS_HEADERS });
}

export function makeRequestId(prefix = "req") {
  return `${prefix}_${crypto.randomUUID().replace(/-/g, "").slice(0, 12)}`;
}

export const QUOTA_MESSAGE =
  "Cloudflare Workers AI daily free-tier quota (10,000 Neurons/day) has been reached. Quota resets daily at 00:00 UTC. Please try again later.";

export function isQuotaError(err) {
  const msg = String(err?.message || err || "").toLowerCase();
  return (
    msg.includes("429") ||
    msg.includes("quota") ||
    msg.includes("neuron") ||
    msg.includes("rate limit") ||
    msg.includes("daily limit") ||
    msg.includes("allocation exceeded") ||
    msg.includes("3036")
  );
}

export function formatAiError(err, fallbackMsg) {
  if (isQuotaError(err)) {
    return { code: "INTERNAL", message: QUOTA_MESSAGE, status: 429 };
  }
  return { code: "INTERNAL", message: fallbackMsg, status: 502 };
}

export async function readBoundedJson(request, maxBytes = MAX_BODY_BYTES) {
  const contentLength = Number(request.headers.get("content-length") || "0");
  if (contentLength > maxBytes) {
    return { error: "Payload too large.", status: 413 };
  }
  let raw;
  try {
    raw = await request.text();
  } catch {
    return { error: "Failed to read request body.", status: 400 };
  }
  if (raw.length > maxBytes) {
    return { error: "Payload too large.", status: 413 };
  }
  try {
    return { data: JSON.parse(raw) };
  } catch {
    return { error: "Invalid JSON body.", status: 400 };
  }
}

export function uint8ToBase64(bytes) {
  const CHUNK = 0x8000;
  let binary = "";
  for (let i = 0; i < bytes.length; i += CHUNK) {
    const slice = bytes.subarray(i, Math.min(i + CHUNK, bytes.length));
    binary += String.fromCharCode(...slice);
  }
  return btoa(binary);
}

export function detectScriptHint(text, sourceLang, languagePair) {
  if (sourceLang && sourceLang !== "auto") return sourceLang;
  if (TELUGU_RE.test(text) && !DEVANAGARI_RE.test(text)) return "te";
  if (DEVANAGARI_RE.test(text) && !TELUGU_RE.test(text)) return "hi";
  if (languagePair === "te-en") return "te";
  if (languagePair === "hi-en") return "hi";
  return "auto";
}

function stripOuterQuotes(text) {
  let out = String(text || "").trim();
  if (
    out.length >= 2 &&
    ((out.startsWith('"') && out.endsWith('"')) ||
      (out.startsWith("'") && out.endsWith("'")))
  ) {
    out = out.slice(1, -1).trim();
  }
  return out;
}

function buildTranslationPrompt(sourceHint, targetLang) {
  const targetLabel = LANG_NAMES[targetLang] || "English";
  const srcHints = [];

  if (sourceHint === "te" || sourceHint === "auto") {
    srcHints.push(
      "If input is Telugu or Roman Telugu (Tenglish), note: 'na'/'naa' = 'my', 'ma'/'maa' = 'our', 'repu' = 'tomorrow', '-oddu'/'cheyyoddu'/'vaddu' or '-aku'/'cheyyaku' = negative imperative ('bill pay cheyyaku' = \"don't pay the bill\"), 'vellanu'/'cheyyanu'/'kadu' = negate that verb ('repu office ki vellanu' = \"I won't go to the office tomorrow\"), 'kakunda' = 'instead of', 'undo' = 'exists/there is' (not English 'undo')."
    );
  }
  if (sourceHint === "hi" || sourceHint === "auto") {
    srcHints.push(
      "If input is Hindi or Roman Hindi (Hinglish), note: 'mera'/'meri' = 'my', 'hamara' = 'our', 'mat'/'nahi' = negate only that clause/verb, 'kal' = 'yesterday' with past/present-perfect continuous verbs or 'tomorrow' with future verbs."
    );
  }

  return [
    "You are a faithful, general-purpose everyday translator between Hindi, Telugu, English, Hinglish, and Tenglish across all topics (education, family, travel, shopping, food, work, casual speech, and public services).",
    ...srcHints,
    `Translate the user's entire input naturally into ${targetLabel}.`,
    targetLang === "hi"
      ? "Write natural Hindi in Devanagari script (do not return Romanized Hindi unless keeping proper names, brands, or IDs)."
      : targetLang === "te"
        ? "Write natural Telugu in Telugu script (do not return Romanized Telugu unless keeping proper names, brands, or IDs)."
        : "Write natural, fluent English.",
    "Only negate the specific clause that contains a negation word; never carry negation into a separate positive clause.",
    "Preserve speaker perspective ('my' vs 'our' vs 'the', 'tell me' vs 'tell them'), tone, dates, proper names, numbers, and exact alphanumeric IDs including leading zeros (e.g., 004521, APP-0042, APT-0089). When spoken digits appear in Telugu/Hindi words (e.g., zero/shunya/sunna ... one/okati), transcribe EVERY spoken digit without dropping trailing digits.",
    "If the input appears to be a slightly noisy speech-recognition transcript (split words, minor vowel-length or retroflex spelling slips), infer the natural spoken meaning from full-sentence context without inventing unrelated details or altering the speaker's intent.",
    `Output ONLY the ${targetLabel} translation with no explanation, labels, or surrounding quotes.`,
  ].join(" ");
}

function hasTargetScript(text, targetLang) {
  if (!text) return false;
  // Skip check if text has no alphabetic letters (pure numbers/IDs/punctuation).
  if (!/\p{L}/u.test(text)) return true;
  if (targetLang === "te") return TELUGU_RE.test(text);
  if (targetLang === "hi") return DEVANAGARI_RE.test(text);
  return true;
}

async function runLlmOnce(ai, systemPrompt, userText) {
  const aiResult = await ai.run(LLM_MODEL, {
    messages: [
      { role: "system", content: systemPrompt },
      { role: "user", content: userText },
    ],
    temperature: 0,
    max_tokens: 240,
  });
  const rawOut =
    typeof aiResult?.response === "string"
      ? aiResult.response
      : aiResult?.choices?.[0]?.message?.content;
  return stripOuterQuotes(rawOut);
}

export async function translateTextWithAI(ai, text, sourceLang = "auto", targetLang = "en", languagePair = undefined) {
  const t0 = Date.now();
  const sourceHint = detectScriptHint(text, sourceLang, languagePair);
  const sysPrompt = buildTranslationPrompt(sourceHint, targetLang);

  let translated = "";
  let lastErr = null;
  for (let attempt = 0; attempt < 2; attempt += 1) {
    try {
      translated = await runLlmOnce(ai, sysPrompt, text);
      if (translated) break;
      lastErr = new Error("Empty translation returned by Workers AI.");
    } catch (err) {
      if (isQuotaError(err)) throw err;
      lastErr = err;
      if (attempt === 0) {
        await new Promise((r) => setTimeout(r, 400));
      }
    }
  }

  if (!translated) {
    throw lastErr || new Error("Empty translation returned by Workers AI.");
  }

  // Ensure proper native script when Hindi (Devanagari) or Telugu script is requested.
  if (!hasTargetScript(translated, targetLang)) {
    const scriptName = targetLang === "te" ? "Telugu script (తెలుగు)" : "Hindi Devanagari script (हिन्दी)";
    try {
      const rewritten = await runLlmOnce(
        ai,
        `Rewrite the following translation into natural ${scriptName}. Preserve proper nouns, numbers, and alphanumeric IDs exactly. Output ONLY the rewritten text.`,
        translated
      );
      if (rewritten && hasTargetScript(rewritten, targetLang)) {
        translated = rewritten;
      }
    } catch (err) {
      if (isQuotaError(err)) throw err;
      // Keep first valid translation if rewrite transiently fails.
    }
  }

  const latency_ms = Date.now() - t0;

  return {
    translated_text: translated,
    detected_source_lang: sourceHint,
    provider: LLM_PROVIDER,
    latency_ms,
  };
}

const SILENCE_HALLUCINATION_RE =
  /^(thank you|thanks for watching|thanks for listening|subscribe|please subscribe|like and subscribe|subtitles by|amara\.org|you|bye|goodbye|music|applause|laughter|silence|oh|uh|um|hm+|mhm+|\[.*\]|\(.*\))[\s.!?…]*$/i;

export function hasSupportedAudioSignature(bytes) {
  if (!bytes || bytes.length < 12) return false;
  // WAV: RIFF....WAVE
  if (
    bytes[0] === 0x52 && bytes[1] === 0x49 && bytes[2] === 0x46 && bytes[3] === 0x46 &&
    bytes[8] === 0x57 && bytes[9] === 0x41 && bytes[10] === 0x56 && bytes[11] === 0x45
  ) return true;
  // OGG: OggS
  if (bytes[0] === 0x4f && bytes[1] === 0x67 && bytes[2] === 0x67 && bytes[3] === 0x53) return true;
  // WebM / Matroska EBML
  if (bytes[0] === 0x1a && bytes[1] === 0x45 && bytes[2] === 0xdf && bytes[3] === 0xa3) return true;
  // FLAC: fLaC
  if (bytes[0] === 0x66 && bytes[1] === 0x4c && bytes[2] === 0x61 && bytes[3] === 0x43) return true;
  // MP3: ID3 tag or MPEG frame sync
  if (bytes[0] === 0x49 && bytes[1] === 0x44 && bytes[2] === 0x33) return true;
  if (bytes[0] === 0xff && (bytes[1] & 0xe0) === 0xe0) return true;
  // MP4 / M4A: ....ftyp
  if (bytes[4] === 0x66 && bytes[5] === 0x74 && bytes[6] === 0x79 && bytes[7] === 0x70) return true;
  return false;
}

function isLikelyHallucination(text, avgLogprob) {
  const clean = String(text || "").trim();
  if (!clean) return true;
  // Punctuation / symbols only
  if (/^[\p{P}\p{S}\s]+$/u.test(clean)) return true;
  // Single character repeated loop (e.g. "అ అ అ అ అ")
  const words = clean.split(/\s+/).filter(Boolean);
  if (words.length >= 4 && new Set(words.map((w) => w.toLowerCase())).size === 1) {
    return true;
  }
  // Known Whisper silence boilerplate when confidence is low or absent
  if (SILENCE_HALLUCINATION_RE.test(clean)) {
    if (avgLogprob === null || avgLogprob === undefined || avgLogprob < -0.6) {
      return true;
    }
  }
  return false;
}

export async function transcribeAudioWithAI(ai, audioBytes, langHint = "auto") {
  if (!audioBytes || audioBytes.length < MIN_AUDIO_BYTES) {
    return { error: { code: "TOO_SHORT", message: "Audio recording is too short or empty. Please speak clearly and try again." } };
  }
  if (audioBytes.length > MAX_AUDIO_BYTES) {
    return { error: { code: "INVALID_AUDIO", message: "Audio file exceeds the 3 MB free-tier cloud limit (~20s recording)." } };
  }
  if (!hasSupportedAudioSignature(audioBytes)) {
    return { error: { code: "INVALID_AUDIO", message: "Unsupported or corrupted audio format. Please upload WAV, MP3, WebM, OGG, M4A, or FLAC." } };
  }

  const t0 = Date.now();
  let result;

  try {
    const input = {
      audio: uint8ToBase64(audioBytes),
      task: "transcribe",
      vad_filter: true,
      condition_on_previous_text: false,
      no_speech_threshold: 0.6,
      compression_ratio_threshold: 2.4,
      log_prob_threshold: -1.0,
      hallucination_silence_threshold: 0.5,
    };
    if (langHint === "hi" || langHint === "te" || langHint === "en") {
      input.language = langHint;
    }
    result = await ai.run(ASR_MODEL, input);
  } catch (primaryErr) {
    if (isQuotaError(primaryErr)) {
      return { error: { code: "ASR_FAILED", message: QUOTA_MESSAGE } };
    }
    // Do NOT silently fall back to legacy @cf/openai/whisper (no language/VAD controls).
    return {
      error: {
        code: "ASR_FAILED",
        message: "Cloud speech recognition failed. No misleading translation was generated — please retry or use Edit transcript / text input.",
      },
      asr_ms: Date.now() - t0,
      model: ASR_MODEL,
    };
  }

  const asr_ms = Date.now() - t0;
  const info = result?.transcription_info || null;
  if (info && typeof info.duration_after_vad === "number" && info.duration_after_vad <= 0.15) {
    return {
      error: {
        code: "SILENCE",
        message: "No speech detected after noise filtering. Please speak clearly closer to the mic and try again.",
      },
      asr_ms,
      model: ASR_MODEL,
    };
  }

  const text = typeof result?.text === "string" ? result.text.trim() : "";
  if (!text) {
    return {
      error: {
        code: "SILENCE",
        message: "No speech detected in the audio. Please speak clearly and try again.",
      },
      asr_ms,
      model: ASR_MODEL,
    };
  }

  const segments = Array.isArray(result?.segments) ? result.segments : [];
  let avgLogprob = null;
  if (segments.length > 0) {
    const allNoSpeech = segments.every(
      (s) => typeof s?.no_speech_prob === "number" && s.no_speech_prob > 0.75
    );
    if (allNoSpeech) {
      return {
        error: {
          code: "SILENCE",
          message: "No clear speech detected in the audio. Please try recording again in a quieter place.",
        },
        asr_ms,
        model: ASR_MODEL,
      };
    }
    const allLowConf = segments.every(
      (s) =>
        (typeof s?.avg_logprob === "number" && s.avg_logprob < -1.3) ||
        (typeof s?.compression_ratio === "number" && s.compression_ratio > 2.4)
    );
    if (allLowConf) {
      return {
        error: {
          code: "ASR_FAILED",
          message: "Speech confidence was too low to translate reliably. Please speak clearly, retry, or type your text.",
        },
        asr_ms,
        model: ASR_MODEL,
      };
    }
    const lpVals = segments
      .map((s) => s?.avg_logprob)
      .filter((v) => typeof v === "number");
    if (lpVals.length > 0) {
      avgLogprob = lpVals.reduce((a, b) => a + b, 0) / lpVals.length;
    }
  }

  if (isLikelyHallucination(text, avgLogprob)) {
    return {
      error: {
        code: "SILENCE",
        message: "Background noise or silence was detected instead of clear speech. Please retry or type your sentence.",
      },
      asr_ms,
      model: ASR_MODEL,
    };
  }

  return {
    text,
    language: typeof info?.language === "string"
      ? info.language
      : (langHint !== "auto" ? langHint : null),
    model: ASR_MODEL,
    asr_ms,
  };
}

export function todayKolkataISO() {
  const fmt = new Intl.DateTimeFormat("en-CA", {
    timeZone: "Asia/Kolkata",
    year: "numeric",
    month: "2-digit",
    day: "2-digit",
  });
  return fmt.format(new Date());
}

export function validateSlotsForSimulate(intent, slots) {
  const spec = INTENT_SPECS[intent];
  if (!spec || intent === "UNKNOWN") {
    return { errorCode: "INVALID_INTENT", message: `Unsupported intent for simulation: ${intent}` };
  }

  const clean = {};
  for (const [k, v] of Object.entries(slots || {})) {
    if (v === null || v === undefined) continue;
    const sv = String(v).trim();
    if (!sv) continue;
    clean[k] = sv;
  }

  for (const [k, sv] of Object.entries(clean)) {
    if (SLOT_ENUMS[k] && !SLOT_ENUMS[k].includes(sv)) {
      return { errorCode: "INVALID_SLOT", message: `Invalid value for ${k}: ${sv}` };
    }
    if (SLOT_PATTERNS[k] && !SLOT_PATTERNS[k].test(sv)) {
      return { errorCode: "INVALID_SLOT", message: `Invalid format for ${k}.` };
    }
  }

  const missing = [];
  for (const req of spec.required) {
    if (!clean[req]) missing.push(req);
  }
  if (spec.required_any_of) {
    const satisfied = spec.required_any_of.some((grp) => grp.every((k) => Boolean(clean[k])));
    if (!satisfied) missing.push("appointment_id");
  }

  return { cleanSlots: clean, missing, needsConfirmation: Boolean(spec.needs_confirmation) };
}

function buildNluPrompt(referenceDate, context) {
  const ctxLine = context?.prior_intent
    ? `Prior turn context: prior_intent="${context.prior_intent}", prior_slots=${JSON.stringify(context.prior_slots || {})}, awaiting_slot=${JSON.stringify(context.awaiting_slot || null)}. Merge new details with prior slots when this is a follow-up reply.`
    : "No prior conversation context.";

  return [
    "You are BhashaIntent, a strict structured NLU parser for a simulated Indian public-service voice assistant supporting Hindi-English (Devanagari/Hinglish) and Telugu-English (Telugu script/Tenglish).",
    `Reference date (Asia/Kolkata): ${referenceDate}. Resolve relative dates ('kal'/tomorrow, 'next Monday', 'Friday', etc.) to ISO YYYY-MM-DD relative to this date. If the user self-corrects (e.g. 'kal—nahi nahi, next Monday'), keep ONLY the corrected value.`,
    ctxLine,
    "Supported intents (choose EXACTLY one):",
    "- CHECK_BILL (required: service; optional: consumer_id)",
    "- PAY_BILL (required: service, consumer_id)",
    "- CHECK_APPLICATION_STATUS (required: application_id)",
    "- REGISTER_COMPLAINT (required: complaint_category; optional: location)",
    "- BOOK_APPOINTMENT (required: date; optional: service)",
    "- CANCEL_APPOINTMENT (required_any_of: appointment_id OR date; optional: service)",
    "- FIND_OFFICE (required: location; optional: service)",
    "- HELP",
    "- UNKNOWN (out-of-scope, mixed unrelated questions like weather, or unsupported requests)",
    "Allowed enums:",
    '- service: "electricity" | "water" | "property_tax" | "gas"',
    '- complaint_category: "power_outage" | "water_supply" | "streetlight" | "garbage" | "billing" | "other"',
    "ID rules:",
    "- consumer_id: 4-12 digits string, ALWAYS preserve leading zeros (convert spoken words like 'zero zero four five two one' -> '004521').",
    "- application_id: e.g. 'APP-0042'.",
    "- appointment_id: e.g. 'APT-009'.",
    "Negation rules:",
    "- If the user says NOT to do an action (e.g. 'pay mat karna', 'cheyyoddu', 'vaddu'), add that action (e.g. 'PAY_BILL') to negated_actions, and select the positive requested intent (e.g. 'CHECK_BILL') if present.",
    "- Fault descriptions ('paani nahi aa raha', 'current ravatledu') are complaint descriptions, NOT negated_actions.",
    'Return ONLY a single valid JSON object with no markdown fences or extra text:',
    '{"intent":"CHECK_BILL","slots":{"service":"electricity"},"negated_actions":[],"confidence":0.95,"reason_codes":[]}',
  ].join("\n");
}

function extractFirstJson(raw) {
  if (typeof raw !== "string") return null;
  const trimmed = raw.trim();
  try {
    return JSON.parse(trimmed);
  } catch {
    const start = trimmed.indexOf("{");
    const end = trimmed.lastIndexOf("}");
    if (start >= 0 && end > start) {
      try {
        return JSON.parse(trimmed.slice(start, end + 1));
      } catch {
        return null;
      }
    }
    return null;
  }
}

const INVALID_LOCATIONS = new Set([
  "nearest",
  "near",
  "nearby",
  "close",
  "closest",
  "local",
  "here",
  "there",
  "paas",
  "daggara",
]);

function sanitizeSlots(rawSlots) {
  const out = {};
  if (!rawSlots || typeof rawSlots !== "object") return out;
  for (const [k, v] of Object.entries(rawSlots)) {
    if (v === null || v === undefined) continue;
    const sv = String(v).trim();
    if (!sv) continue;
    if (SLOT_ENUMS[k] && !SLOT_ENUMS[k].includes(sv)) continue;
    if (SLOT_PATTERNS[k] && !SLOT_PATTERNS[k].test(sv)) continue;
    if (k === "location") {
      if (sv.length < 2 || sv.length > 80) continue;
      if (INVALID_LOCATIONS.has(sv.toLowerCase())) continue;
    }
    if (ID_SLOTS.has(k) || SLOT_ENUMS[k] || k === "date" || k === "location") {
      out[k] = sv;
    }
  }
  return out;
}

function computeEvidenceSpans(text, slots) {
  const spans = [];
  if (!text) return spans;
  const lower = text.toLowerCase();
  for (const [type, val] of Object.entries(slots)) {
    if (!val) continue;
    const needle = String(val).toLowerCase();
    const idx = lower.indexOf(needle);
    if (idx >= 0) {
      spans.push({ type, start: idx, end: idx + needle.length });
    }
  }
  return spans;
}

export async function runPublicServiceNLU(ai, opts) {
  const {
    text,
    languagePair = "hi-en",
    referenceDate = null,
    context = null,
    inputType = "text",
    requestId = makeRequestId("req"),
    decodeMs = null,
    asrMs = null,
    asrModel = null,
  } = opts;

  const tStart = Date.now();
  const refDate = referenceDate && SLOT_PATTERNS.date.test(referenceDate)
    ? referenceDate
    : todayKolkataISO();
  const srcLang = languagePair === "te-en" ? "te" : "hi";

  const tNlu = Date.now();
  const [trRes, nluRes] = await Promise.allSettled([
    translateTextWithAI(ai, text, srcLang, "en", languagePair),
    ai.run(LLM_MODEL, {
      messages: [
        { role: "system", content: buildNluPrompt(refDate, context) },
        { role: "user", content: text },
      ],
      temperature: 0,
      max_tokens: 220,
    }),
  ]);
  const nluMs = Date.now() - tNlu;

  let englishTranslation = null;
  let translationProvider = null;
  let translationError = null;
  if (trRes.status === "fulfilled") {
    englishTranslation = trRes.value.translated_text;
    translationProvider = trRes.value.provider;
  } else {
    translationError = isQuotaError(trRes.reason)
      ? QUOTA_MESSAGE
      : "Translation failed. Please retry.";
  }

  if (nluRes.status === "rejected") {
    const errInfo = formatAiError(nluRes.reason, "Cloud NLU inference failed. Please retry.");
    return {
      schema_version: "1.0",
      request_id: requestId,
      input_type: inputType,
      status: "error",
      transcript: text,
      english_translation: englishTranslation,
      translation_provider: translationProvider,
      translation_error: translationError,
      normalized_text: text,
      language_pair: { value: languagePair, source: "supplied" },
      intent: null,
      slots: {},
      missing_slots: [],
      negated_actions: [],
      needs_clarification: false,
      clarification_question: null,
      reason_codes: [],
      evidence: [],
      scores: { top1: null, margin: null },
      timings_ms: { decode: decodeMs, asr: asrMs, nlu: nluMs, total: Date.now() - tStart },
      models: { asr: asrModel, intent: INTENT_MODEL_VERSION },
      error: { code: errInfo.code, message: errInfo.message },
    };
  }

  const rawNluText =
    typeof nluRes.value?.response === "string"
      ? nluRes.value.response
      : nluRes.value?.choices?.[0]?.message?.content;
  const parsed = extractFirstJson(rawNluText) || {};

  let intent = typeof parsed.intent === "string" && INTENT_SPECS[parsed.intent]
    ? parsed.intent
    : "UNKNOWN";
  const slots = sanitizeSlots(parsed.slots);

  // Merge prior turn context on follow-ups if intent agrees or was missing
  if (context?.prior_intent && INTENT_SPECS[context.prior_intent]) {
    if (intent === "UNKNOWN" && Object.keys(slots).length > 0) {
      intent = context.prior_intent;
    }
    if (intent === context.prior_intent && context.prior_slots && typeof context.prior_slots === "object") {
      for (const [k, v] of Object.entries(sanitizeSlots(context.prior_slots))) {
        if (!slots[k]) slots[k] = v;
      }
    }
  }

  const negatedActions = Array.isArray(parsed.negated_actions)
    ? parsed.negated_actions.filter((x) => typeof x === "string" && INTENT_SPECS[x])
    : [];
  const reasonCodes = Array.isArray(parsed.reason_codes)
    ? parsed.reason_codes.filter((x) => typeof x === "string").slice(0, 8)
    : [];
  const confidence = typeof parsed.confidence === "number"
    ? Math.max(0, Math.min(1, parsed.confidence))
    : 0.75;

  const spec = INTENT_SPECS[intent];
  const missingSlots = [];
  let status = "ready";
  let clarificationQuestion = null;

  if (intent === "UNKNOWN") {
    status = "unknown";
    if (!reasonCodes.includes("OUT_OF_SCOPE")) reasonCodes.push("OUT_OF_SCOPE");
  } else {
    for (const req of spec.required) {
      if (!slots[req]) missingSlots.push(req);
    }
    if (spec.required_any_of) {
      const satisfied = spec.required_any_of.some((grp) => grp.every((k) => Boolean(slots[k])));
      if (!satisfied) missingSlots.push("appointment_id");
    }

    if (slots.date && (intent === "BOOK_APPOINTMENT" || intent === "CANCEL_APPOINTMENT") && slots.date < refDate) {
      status = "clarify";
      clarificationQuestion = CLARIFICATION_TEMPLATES.past_date[languagePair];
      if (!reasonCodes.includes("PAST_DATE")) reasonCodes.push("PAST_DATE");
    } else if (missingSlots.length > 0) {
      status = "clarify";
      const firstMissing = missingSlots[0];
      clarificationQuestion =
        (CLARIFICATION_TEMPLATES[firstMissing] && CLARIFICATION_TEMPLATES[firstMissing][languagePair]) ||
        CLARIFICATION_TEMPLATES.ambiguous_intent[languagePair];
      if (!reasonCodes.includes("MISSING_SLOT")) reasonCodes.push("MISSING_SLOT");
    } else if (negatedActions.includes(intent)) {
      status = "clarify";
      clarificationQuestion = CLARIFICATION_TEMPLATES.action_negated[languagePair];
      if (!reasonCodes.includes("ACTION_NEGATED")) reasonCodes.push("ACTION_NEGATED");
    } else if (spec.needs_confirmation) {
      status = "confirm";
    } else {
      status = "ready";
    }
  }

  return {
    schema_version: "1.0",
    request_id: requestId,
    input_type: inputType,
    status,
    transcript: text,
    english_translation: englishTranslation,
    translation_provider: translationProvider,
    translation_error: translationError,
    normalized_text: text,
    language_pair: { value: languagePair, source: "supplied" },
    intent,
    slots,
    missing_slots: missingSlots,
    negated_actions: negatedActions,
    needs_clarification: status === "clarify",
    clarification_question: clarificationQuestion,
    reason_codes: reasonCodes,
    evidence: computeEvidenceSpans(text, slots),
    scores: { top1: Number(confidence.toFixed(2)), margin: null },
    timings_ms: {
      decode: decodeMs,
      asr: asrMs,
      nlu: nluMs,
      translation: trRes.status === "fulfilled" ? trRes.value.latency_ms : null,
      total: Date.now() - tStart,
    },
    models: { asr: asrModel, intent: INTENT_MODEL_VERSION },
    error: null,
  };
}
