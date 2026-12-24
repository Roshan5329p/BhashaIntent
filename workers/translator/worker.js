const MODEL = "@cf/meta/llama-3.3-70b-instruct-fp8-fast";
const PROVIDER = "cf-workers-ai-llama-3.3-70b";
const MAX_BODY_BYTES = 4096;
const MAX_TEXT_CHARS = 800;

const LANG_NAMES = {
  en: "English",
  hi: "Hindi (Devanagari script)",
  te: "Telugu (Telugu script)",
};

const VALID_TARGETS = new Set(["en", "hi", "te"]);
const VALID_SOURCES = new Set(["auto", "en", "hi", "te"]);

const DEVANAGARI_RE = /[\u0900-\u097F]/;
const TELUGU_RE = /[\u0C00-\u0C7F]/;

const CORS_HEADERS = {
  "Access-Control-Allow-Origin": "*",
  "Access-Control-Allow-Methods": "GET, POST, OPTIONS",
  "Access-Control-Allow-Headers": "Content-Type",
};

function jsonResponse(payload, status = 200) {
  return new Response(JSON.stringify(payload), {
    status,
    headers: {
      "Content-Type": "application/json; charset=utf-8",
      ...CORS_HEADERS,
    },
  });
}

function detectScriptHint(text, sourceLang, languagePair) {
  if (sourceLang && sourceLang !== "auto") return sourceLang;
  if (TELUGU_RE.test(text) && !DEVANAGARI_RE.test(text)) return "te";
  if (DEVANAGARI_RE.test(text) && !TELUGU_RE.test(text)) return "hi";
  if (languagePair === "te-en") return "te";
  if (languagePair === "hi-en") return "hi";
  return "auto";
}

function buildSystemPrompt(sourceHint, targetLang) {
  const targetLabel = LANG_NAMES[targetLang] || "English";
  const srcHints = [];

  if (sourceHint === "te" || sourceHint === "auto") {
    srcHints.push(
      "If input is Telugu or Roman Telugu (Tenglish), note: 'na'/'naa' = 'my', 'ma'/'maa' = 'our', '-oddu'/'cheyyoddu'/'vaddu' = negate only that verb, 'kakunda' = 'instead of', 'undo' = 'exists/there is' (not English 'undo')."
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
    "Preserve speaker perspective ('my' vs 'our' vs 'the', 'tell me' vs 'tell them'), tone, dates, proper names, numbers, and exact alphanumeric IDs including leading zeros (e.g., 004521, APP-0042, APT-0089).",
    `Output ONLY the ${targetLabel} translation with no explanation, labels, or surrounding quotes.`,
  ].join(" ");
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

export default {
  async fetch(request, env) {
    const url = new URL(request.url);

    if (request.method === "OPTIONS") {
      return new Response(null, { status: 204, headers: CORS_HEADERS });
    }

    if (request.method === "GET" && (url.pathname === "/health" || url.pathname === "/")) {
      return jsonResponse({
        status: "ok",
        provider: PROVIDER,
        model: MODEL,
        directions: ["hi->en", "te->en", "en->hi", "en->te", "hi->te", "te->hi"],
      });
    }

    if (request.method !== "POST" || url.pathname !== "/translate") {
      return jsonResponse({ error: "Not found" }, 404);
    }

    const contentLength = Number(request.headers.get("content-length") || "0");
    if (contentLength > MAX_BODY_BYTES) {
      return jsonResponse({ error: "Payload too large" }, 413);
    }

    let body;
    try {
      const raw = await request.text();
      if (raw.length > MAX_BODY_BYTES) {
        return jsonResponse({ error: "Payload too large" }, 413);
      }
      body = JSON.parse(raw);
    } catch {
      return jsonResponse({ error: "Invalid JSON body" }, 400);
    }

    const text = typeof body?.text === "string" ? body.text.trim() : "";
    const languagePair =
      body?.language_pair === "te-en" || body?.language_pair === "hi-en"
        ? body.language_pair
        : undefined;
    const rawSource = typeof body?.source_lang === "string" ? body.source_lang.trim().toLowerCase() : "auto";
    const rawTarget = typeof body?.target_lang === "string" ? body.target_lang.trim().toLowerCase() : "en";

    const sourceLang = VALID_SOURCES.has(rawSource) ? rawSource : "auto";
    const targetLang = VALID_TARGETS.has(rawTarget) ? rawTarget : "en";

    if (!text) {
      return jsonResponse({ error: "Field 'text' is required" }, 400);
    }
    if (text.length > MAX_TEXT_CHARS) {
      return jsonResponse({ error: "Text exceeds maximum length" }, 400);
    }

    const sourceHint = detectScriptHint(text, sourceLang, languagePair);

    try {
      const aiResult = await env.AI.run(MODEL, {
        messages: [
          { role: "system", content: buildSystemPrompt(sourceHint, targetLang) },
          { role: "user", content: text },
        ],
        temperature: 0,
        max_tokens: 240,
      });

      const rawOut =
        typeof aiResult?.response === "string"
          ? aiResult.response
          : aiResult?.choices?.[0]?.message?.content;
      const translatedText = stripOuterQuotes(rawOut);

      if (!translatedText) {
        return jsonResponse({ error: "Empty translation returned" }, 502);
      }

      const payload = {
        translated_text: translatedText,
        source_lang: sourceHint,
        target_lang: targetLang,
        provider: PROVIDER,
      };
      if (targetLang === "en") {
        payload.english_translation = translatedText;
      }

      return jsonResponse(payload);
    } catch {
      return jsonResponse({ error: "Translation inference failed" }, 502);
    }
  },
};
