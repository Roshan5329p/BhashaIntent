const MODEL = "@cf/meta/llama-3.3-70b-instruct-fp8-fast";
const PROVIDER = "cf-workers-ai-llama-3.3-70b";
const MAX_BODY_BYTES = 4096;
const MAX_TEXT_CHARS = 800;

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

function buildSystemPrompt(languagePair) {
  const pairHint =
    languagePair === "te-en"
      ? "The input is Telugu, Roman Telugu (Tenglish), or Telugu-English code-mixed. Key Telugu grammar: 'na'/'naa' = 'my', 'ma'/'maa' = 'our', '-oddu'/'cheyyoddu'/'vaddu' = negate only that verb, 'kakunda' = 'instead of', 'undo' = 'there is / exists' (not English 'undo'), 'repu' = 'tomorrow', 'ellundi' = 'day after tomorrow'."
      : "The input is Hindi, Roman Hindi (Hinglish), or Hindi-English code-mixed. Key Hindi grammar: 'mera'/'meri' = 'my', 'hamara' = 'our', 'mat'/'nahi' = negate only that clause/verb, 'kal' = 'yesterday' with past/present-perfect continuous verbs or 'tomorrow' with future verbs.";

  return [
    "You are a faithful Hindi, Telugu, Hinglish, and Tenglish to English translator.",
    pairHint,
    "Translate each clause faithfully into natural English without dropping or adding meaning.",
    "Only negate the specific clause that contains a negation word; never carry negation into a separate positive clause (for example, 'no water, file a complaint' must keep 'file a complaint' positive).",
    "Preserve speaker perspective ('tell me' vs 'tell them', 'my' vs 'the'), dates, proper names, and exact account/reference IDs including leading zeros (e.g., 004521, APP-0042, APT-0089).",
    "Output ONLY the English translation with no explanation, labels, or surrounding quotes.",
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
      return jsonResponse({ status: "ok", provider: PROVIDER, model: MODEL });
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
    const languagePair = body?.language_pair === "te-en" ? "te-en" : "hi-en";

    if (!text) {
      return jsonResponse({ error: "Field 'text' is required" }, 400);
    }
    if (text.length > MAX_TEXT_CHARS) {
      return jsonResponse({ error: "Text exceeds maximum length" }, 400);
    }

    try {
      const aiResult = await env.AI.run(MODEL, {
        messages: [
          { role: "system", content: buildSystemPrompt(languagePair) },
          { role: "user", content: text },
        ],
        temperature: 0,
        max_tokens: 200,
      });

      const rawOut =
        typeof aiResult?.response === "string"
          ? aiResult.response
          : aiResult?.choices?.[0]?.message?.content;
      const englishTranslation = stripOuterQuotes(rawOut);

      if (!englishTranslation) {
        return jsonResponse({ error: "Empty translation returned" }, 502);
      }

      return jsonResponse({
        english_translation: englishTranslation,
        provider: PROVIDER,
      });
    } catch {
      return jsonResponse({ error: "Translation inference failed" }, 502);
    }
  },
};
