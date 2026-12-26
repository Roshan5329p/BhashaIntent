import assert from "node:assert/strict";
import {
  ASR_MODEL,
  LLM_MODEL,
  MAX_AUDIO_BYTES,
  hasSupportedAudioSignature,
  transcribeAudioWithAI,
} from "../web/functions/_shared/bhasha.js";
import { onRequestPost as translateAudioPost } from "../web/functions/api/translate-audio.js";

function makeWavBytes(size = 200) {
  const bytes = new Uint8Array(Math.max(44, size));
  // RIFF....WAVE
  bytes.set([0x52, 0x49, 0x46, 0x46], 0);
  bytes.set([0x57, 0x41, 0x56, 0x45], 8);
  return bytes;
}

function makeWebmBytes(size = 200) {
  const bytes = new Uint8Array(Math.max(16, size));
  bytes.set([0x1a, 0x45, 0xdf, 0xa3], 0);
  return bytes;
}

// 1. Magic byte validation
assert.equal(hasSupportedAudioSignature(makeWavBytes()), true);
assert.equal(hasSupportedAudioSignature(makeWebmBytes()), true);
assert.equal(hasSupportedAudioSignature(new Uint8Array(200)), false);

const badFormat = await transcribeAudioWithAI({ async run() { throw new Error("should not run"); } }, new Uint8Array(200), "te");
assert.equal(badFormat.error.code, "INVALID_AUDIO");

const tooShort = await transcribeAudioWithAI({ async run() { throw new Error("should not run"); } }, new Uint8Array(0), "te");
assert.equal(tooShort.error.code, "TOO_SHORT");

const tooLarge = await transcribeAudioWithAI({ async run() { throw new Error("should not run"); } }, makeWavBytes(MAX_AUDIO_BYTES + 1), "te");
assert.equal(tooLarge.error.code, "INVALID_AUDIO");

// 2. Whisper parameters forwarded for Telugu + anti-hallucination flags
const wav = makeWavBytes(240);
const aiOk = {
  async run(model, input) {
    assert.equal(model, ASR_MODEL);
    assert.equal(input.language, "te");
    assert.equal(input.task, "transcribe");
    assert.equal(input.vad_filter, true);
    assert.equal(input.condition_on_previous_text, false);
    assert.equal(input.no_speech_threshold, 0.6);
    assert.equal(input.compression_ratio_threshold, 2.4);
    assert.equal(input.log_prob_threshold, -1.0);
    assert.equal(input.hallucination_silence_threshold, 0.5);
    assert.equal(atob(input.audio).length, wav.length);
    return {
      text: "నాకు నీళ్లు కావాలి",
      transcription_info: { language: "te", duration: 1.8, duration_after_vad: 1.4 },
      segments: [{ text: "నాకు నీళ్లు కావాలి", no_speech_prob: 0.05, avg_logprob: -0.25, compression_ratio: 1.2 }],
    };
  },
};
assert.equal((await transcribeAudioWithAI(aiOk, wav, "te")).text, "నాకు నీళ్లు కావాలి");

// 3. NO silent fallback to legacy @cf/openai/whisper on error
const seenModels = [];
const aiFail = {
  async run(model) {
    seenModels.push(model);
    throw new Error("Upstream Whisper error");
  },
};
const failRes = await transcribeAudioWithAI(aiFail, wav, "te");
assert.equal(failRes.error.code, "ASR_FAILED");
assert.deepEqual(seenModels, [ASR_MODEL]);

// 4. Silence / VAD / low-confidence / hallucination gating
const aiVadEmpty = {
  async run() {
    return { text: "Thank you.", transcription_info: { duration: 2.0, duration_after_vad: 0.05 } };
  },
};
assert.equal((await transcribeAudioWithAI(aiVadEmpty, wav, "te")).error.code, "SILENCE");

const aiHighNoSpeech = {
  async run() {
    return {
      text: "Some random noise",
      transcription_info: { duration: 2.0, duration_after_vad: 1.1 },
      segments: [{ no_speech_prob: 0.92, avg_logprob: -0.4, compression_ratio: 1.1 }],
    };
  },
};
assert.equal((await transcribeAudioWithAI(aiHighNoSpeech, wav, "te")).error.code, "SILENCE");

const aiLowConf = {
  async run() {
    return {
      text: "garbled tokens",
      transcription_info: { duration: 2.0, duration_after_vad: 1.1 },
      segments: [{ no_speech_prob: 0.1, avg_logprob: -1.8, compression_ratio: 1.2 }],
    };
  },
};
assert.equal((await transcribeAudioWithAI(aiLowConf, wav, "te")).error.code, "ASR_FAILED");

const aiBoilerplate = {
  async run() {
    return {
      text: "Thank you.",
      transcription_info: { duration: 2.0, duration_after_vad: 0.8 },
      segments: [{ no_speech_prob: 0.2, avg_logprob: -0.9, compression_ratio: 1.1 }],
    };
  },
};
assert.equal((await transcribeAudioWithAI(aiBoilerplate, wav, "te")).error.code, "SILENCE");

// 5. End-to-end handler test for all 5 requested Telugu/Tenglish + Hindi + English regressions
const cases = [
  { src: "te", tgt: "en", transcript: "నాకు నీళ్లు కావాలి", translation: "I want water." },
  { src: "te", tgt: "en", transcript: "రేపు నేను కాలేజీకి వెళ్తున్నాను", translation: "I am going to college tomorrow." },
  { src: "te", tgt: "en", transcript: "నా కరెంట్ బిల్లు ఎంత వచ్చింది?", translation: "How much is my electricity bill?" },
  { src: "te", tgt: "en", transcript: "Nenu repu office ki vellanu.", translation: "I will not go to the office tomorrow." },
  { src: "te", tgt: "en", transcript: "Please bill pay cheyyaku.", translation: "Please don't pay the bill." },
  { src: "hi", tgt: "en", transcript: "मुझे पानी चाहिए", translation: "I want water." },
  { src: "en", tgt: "hi", transcript: "Check my electricity bill", translation: "मेरा बिजली बिल जाँचें" },
];

for (const c of cases) {
  const form = new FormData();
  form.append("audio", new File([makeWavBytes(320)], "sample.wav", { type: "audio/wav" }));
  form.append("source_lang", c.src);
  form.append("target_lang", c.tgt);
  form.append("input_type", "microphone");

  const req = new Request("https://bhashaintent.pages.dev/api/translate-audio", {
    method: "POST",
    body: form,
  });

  const env = {
    AI: {
      async run(model, input) {
        if (model === ASR_MODEL) {
          assert.equal(input.language, c.src);
          return {
            text: c.transcript,
            transcription_info: { language: c.src, duration: 2.0, duration_after_vad: 1.5 },
            segments: [{ no_speech_prob: 0.04, avg_logprob: -0.2, compression_ratio: 1.2 }],
          };
        }
        assert.equal(model, LLM_MODEL);
        if (c.src === "te") {
          assert.match(input.messages[0].content, /cheyyaku/i);
          assert.match(input.messages[0].content, /vellanu/i);
        }
        return { response: c.translation };
      },
    },
  };

  const resp = await translateAudioPost({ request: req, env });
  const data = await resp.json();
  assert.equal(data.status, "ok");
  assert.equal(data.source_lang, c.src);
  assert.equal(data.original_text, c.transcript);
  assert.equal(data.translated_text, c.translation);
}

console.log(`All cloud voice checks passed (${cases.length} E2E cases + format/VAD/no-fallback/hallucination guards).`);
