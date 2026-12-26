import assert from "node:assert/strict";
import fs from "node:fs";
import path from "node:path";
import {
  LLM_MODEL,
  checkRateLimit,
  resetRateLimitForTest,
  translateTextWithAI,
} from "../web/functions/_shared/bhasha.js";
import { onRequestPost as translateTextPost } from "../web/functions/api/translate-text.js";
import { onRequestPost as predictTextPost } from "../web/functions/api/predict-text.js";
import { onRequestPost as simulatePost } from "../web/functions/api/simulate.js";

// 1. Security headers file check
const headersPath = path.resolve("web/_headers");
assert.equal(fs.existsSync(headersPath), true, "web/_headers must exist");
const headersText = fs.readFileSync(headersPath, "utf-8");
assert.match(headersText, /X-Content-Type-Options:\s*nosniff/i);
assert.match(headersText, /X-Frame-Options:\s*DENY/i);
assert.match(headersText, /Content-Security-Policy:/i);
assert.match(headersText, /Permissions-Policy:\s*microphone=\(self\)/i);

// 2. All 6 translation directions & all 7 required examples
const examples = [
  { src: "te", tgt: "en", text: "నాకు నీళ్లు కావాలి", out: "I need water." },
  { src: "te", tgt: "en", text: "రేపు నేను కాలేజీకి వెళ్తున్నాను", out: "I am going to college tomorrow." },
  { src: "te", tgt: "en", text: "నా కరెంట్ బిల్లు ఎంత వచ్చింది?", out: "How much is my electricity bill?" },
  { src: "te", tgt: "en", text: "Nenu repu office ki vellanu.", out: "I won't go to the office tomorrow." },
  { src: "te", tgt: "en", text: "Please bill pay cheyyaku.", out: "Please don't pay the bill." },
  { src: "hi", tgt: "en", text: "मेरा बिजली का बिल कितना आया है?", out: "How much is my electricity bill?" },
  { src: "en", tgt: "hi", text: "Don't pay the bill yet.", out: "अभी बिल का भुगतान मत करो।" },
  { src: "en", tgt: "te", text: "Please give me water.", out: "దయచేసి నాకు నీళ్లు ఇవ్వండి." },
  { src: "hi", tgt: "te", text: "कल मेरी परीक्षा है।", out: "రేపు నాకు పరీక్ష ఉంది." },
  { src: "te", tgt: "hi", text: "నాకు నీళ్లు కావాలి", out: "मुझे पानी चाहिए।" },
];

for (const ex of examples) {
  resetRateLimitForTest();
  const req = new Request("https://bhashaintent.pages.dev/api/translate-text", {
    method: "POST",
    headers: { "Content-Type": "application/json", "CF-Connecting-IP": "198.51.100.1" },
    body: JSON.stringify({ text: ex.text, source_lang: ex.src, target_lang: ex.tgt }),
  });
  const env = {
    AI: {
      async run(model) {
        assert.equal(model, LLM_MODEL);
        return { response: ex.out };
      },
    },
  };
  const resp = await translateTextPost({ request: req, env });
  assert.equal(resp.status, 200);
  assert.equal(resp.headers.get("X-Content-Type-Options"), "nosniff");
  assert.equal(resp.headers.get("Referrer-Policy"), "strict-origin-when-cross-origin");
  const data = await resp.json();
  assert.equal(data.status, "ok");
  assert.equal(data.translated_text, ex.out);
}

// 3. Target-script verification retry (Romanized Telugu -> rewritten to Telugu script)
let scriptCalls = 0;
const aiRewrite = {
  async run() {
    scriptCalls += 1;
    if (scriptCalls === 1) return { response: "Naaku neellu kaavali." };
    return { response: "నాకు నీళ్లు కావాలి." };
  },
};
const rewritten = await translateTextWithAI(aiRewrite, "I need water.", "en", "te");
assert.equal(scriptCalls, 2);
assert.equal(rewritten.translated_text, "నాకు నీళ్లు కావాలి.");

// 4. Quota exhaustion: HTTP 429, ZERO retries, clear message
resetRateLimitForTest();
let quotaCalls = 0;
const quotaResp = await translateTextPost({
  request: new Request("https://bhashaintent.pages.dev/api/translate-text", {
    method: "POST",
    headers: { "Content-Type": "application/json", "CF-Connecting-IP": "198.51.100.2" },
    body: JSON.stringify({ text: "hello", source_lang: "en", target_lang: "hi" }),
  }),
  env: {
    AI: {
      async run() {
        quotaCalls += 1;
        throw new Error("429 daily neuron quota exceeded");
      },
    },
  },
});
assert.equal(quotaResp.status, 429);
assert.equal(quotaCalls, 1, "Must NEVER retry quota exhaustion");
const quotaData = await quotaResp.json();
assert.match(quotaData.error.message, /10,000 Neurons/i);

// 5. Per-IP rate limiting
resetRateLimitForTest();
for (let i = 0; i < 30; i += 1) {
  const r = checkRateLimit(new Request("https://bhashaintent.pages.dev/api/translate-text", { headers: { "CF-Connecting-IP": "203.0.113.5" } }), 30);
  assert.equal(r.allowed, true);
}
const blocked = checkRateLimit(new Request("https://bhashaintent.pages.dev/api/translate-text", { headers: { "CF-Connecting-IP": "203.0.113.5" } }), 30);
assert.equal(blocked.allowed, false);
assert.ok(blocked.retryAfterSec >= 1);

// 6. Public Services predict-text + simulate (leading zero preserved + confirmation gate)
resetRateLimitForTest();
const ptResp = await predictTextPost({
  request: new Request("https://bhashaintent.pages.dev/api/predict-text", {
    method: "POST",
    headers: { "Content-Type": "application/json", "CF-Connecting-IP": "198.51.100.3" },
    body: JSON.stringify({ text: "Mera electricity bill 004521 pay karna hai", language_pair: "hi-en" }),
  }),
  env: {
    AI: {
      async run(_m, input) {
        if (String(input.messages[0].content).includes("strict structured NLU")) {
          return { response: '{"intent":"PAY_BILL","slots":{"service":"electricity","consumer_id":"004521"},"negated_actions":[],"confidence":0.96,"reason_codes":[]}' };
        }
        return { response: "Pay my electricity bill 004521." };
      },
    },
  },
});
const ptData = await ptResp.json();
assert.equal(ptData.intent, "PAY_BILL");
assert.equal(ptData.status, "confirm");
assert.equal(ptData.slots.consumer_id, "004521");

const simBlocked = await simulatePost({
  request: new Request("https://bhashaintent.pages.dev/api/simulate", {
    method: "POST",
    headers: { "Content-Type": "application/json", "CF-Connecting-IP": "198.51.100.4" },
    body: JSON.stringify({ intent: "PAY_BILL", slots: { service: "electricity", consumer_id: "004521" }, confirmed: false }),
  }),
});
assert.equal(simBlocked.status, 400);

const simOk = await simulatePost({
  request: new Request("https://bhashaintent.pages.dev/api/simulate", {
    method: "POST",
    headers: { "Content-Type": "application/json", "CF-Connecting-IP": "198.51.100.4" },
    body: JSON.stringify({ intent: "PAY_BILL", slots: { service: "electricity", consumer_id: "004521" }, confirmed: true }),
  }),
});
assert.equal(simOk.status, 200);
const simData = await simOk.json();
assert.match(simData.receipt_id, /^SIM-/);
assert.equal(simData.slots.consumer_id, "004521");

console.log(`All cloud API regression checks passed (${examples.length} directions/examples + script rewrite + quota/rate-limit + security headers + simulate).`);
