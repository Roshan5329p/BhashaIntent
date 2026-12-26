"""Evaluate Telugu & Tenglish ASR (WER/CER) separately from Translation accuracy.

Uses:
  1. Real human Telugu speech from `google/fleurs` (`te_in`, validation split, CC-BY-4.0).
  2. Separate neural TTS clips (`edge-tts` Telugu male/female, Hindi, English) — reported separately.

Downloads audio only into a temporary directory and deletes everything after exit.
Never commits private audio or applies hardcoded word substitutions.
"""

from __future__ import annotations

import asyncio
import json
import os
import re
import subprocess
import tempfile
import time
import unicodedata
import urllib.request
import wave
from pathlib import Path

import edge_tts
import numpy as np
import soundfile as sf
from scipy.signal import resample_poly

BASE_URL = "https://bhashaintent.pages.dev"
FLEURS_URL = (
    "https://datasets-server.huggingface.co/rows"
    "?dataset=google/fleurs&config=te_in&split=validation&offset=0&length=12"
)


def norm_text(s: str) -> str:
    s = unicodedata.normalize("NFC", s or "").lower()
    s = re.sub(r"[\p{P}.,?!;:\"'`()\[\]{}—–\-।]+", " ", s)
    s = re.sub(r"\s+", " ", s).strip()
    return s


def norm_text_safe(s: str) -> str:
    s = unicodedata.normalize("NFC", s or "").lower()
    out = []
    for ch in s:
        cat = unicodedata.category(ch)
        if cat.startswith("P") or cat.startswith("S"):
            out.append(" ")
        else:
            out.append(ch)
    return re.sub(r"\s+", " ", "".join(out)).strip()


def levenshtein(seq_a, seq_b) -> int:
    n, m = len(seq_a), len(seq_b)
    if n == 0:
        return m
    if m == 0:
        return n
    prev = list(range(m + 1))
    for i in range(1, n + 1):
        curr = [i] + [0] * m
        ai = seq_a[i - 1]
        for j in range(1, m + 1):
            cost = 0 if ai == seq_b[j - 1] else 1
            curr[j] = min(prev[j] + 1, curr[j - 1] + 1, prev[j - 1] + cost)
        prev = curr
    return prev[m]


def wer(ref: str, hyp: str) -> float:
    rw = norm_text_safe(ref).split()
    hw = norm_text_safe(hyp).split()
    if not rw:
        return 0.0 if not hw else 1.0
    return levenshtein(rw, hw) / len(rw)


def cer(ref: str, hyp: str) -> float:
    rc = list(norm_text_safe(ref).replace(" ", ""))
    hc = list(norm_text_safe(hyp).replace(" ", ""))
    if not rc:
        return 0.0 if not hc else 1.0
    return levenshtein(rc, hc) / len(rc)


def write_processed_wav(src_path: str, dst_path: str, target_sr: int = 16000, pad_ms: int = 250, peak_db: float = -1.0) -> None:
    audio, sr = sf.read(src_path, dtype="float32")
    if audio.ndim > 1:
        audio = np.mean(audio, axis=1)
    if sr != target_sr:
        audio = resample_poly(audio, target_sr, sr).astype(np.float32)
    peak = float(np.max(np.abs(audio))) if audio.size else 0.0
    if peak > 1e-6:
        target_amp = 10.0 ** (peak_db / 20.0)
        audio = audio * (target_amp / peak)
    pad = np.zeros(int(target_sr * pad_ms / 1000), dtype=np.float32)
    audio = np.concatenate([pad, audio, pad])
    pcm = np.clip(audio * 32767.0, -32768, 32767).astype("<i2")
    with wave.open(dst_path, "wb") as w:
        w.setnchannels(1)
        w.setsampwidth(2)
        w.setframerate(target_sr)
        w.writeframes(pcm.tobytes())


def post_audio(path: str, src: str, tgt: str) -> tuple[int, dict]:
    t0 = time.perf_counter()
    out = subprocess.check_output(
        [
            "curl.exe", "-sS", "-m", "45", "-X", "POST",
            f"{BASE_URL}/api/translate-audio",
            "-F", f"audio=@{path}",
            "-F", f"source_lang={src}",
            "-F", f"target_lang={tgt}",
            "-F", "input_type=upload",
        ],
        text=True, encoding="utf-8",
    )
    return round((time.perf_counter() - t0) * 1000), json.loads(out)


def post_text(text: str, src: str, tgt: str) -> tuple[int, dict]:
    with tempfile.NamedTemporaryFile("wb", suffix=".json", delete=False) as f:
        f.write(json.dumps({"text": text, "source_lang": src, "target_lang": tgt}, ensure_ascii=False).encode("utf-8"))
        tmp = f.name
    try:
        t0 = time.perf_counter()
        out = subprocess.check_output(
            [
                "curl.exe", "-sS", "-m", "30", "-X", "POST",
                f"{BASE_URL}/api/translate-text",
                "-H", "Content-Type: application/json",
                "--data-binary", "@" + tmp,
            ],
            text=True, encoding="utf-8",
        )
        return round((time.perf_counter() - t0) * 1000), json.loads(out)
    finally:
        os.unlink(tmp)


async def synth(text: str, voice: str, out_path: str) -> None:
    await edge_tts.Communicate(text, voice).save(out_path)


async def main() -> None:
    results = {"fleurs_human": [], "neural_tts": [], "prep_ab": []}

    with tempfile.TemporaryDirectory() as td:
        # 1. Fetch real human Telugu speech from google/fleurs te_in validation split
        req = urllib.request.Request(FLEURS_URL, headers={"User-Agent": "BhashaIntentEval/1.0"})
        with urllib.request.urlopen(req, timeout=20) as resp:
            payload = json.loads(resp.read().decode("utf-8"))
        rows = payload.get("rows", [])[:10]

        print(f"=== 1. REAL HUMAN TELUGU SPEECH (google/fleurs te_in validation, n={len(rows)}) ===")
        for idx, item in enumerate(rows):
            r = item["row"]
            ref = r.get("transcription", "").strip()
            gender = "M" if r.get("gender") == 0 else "F"
            audio_info = (r.get("audio") or [{}])[0]
            audio_url = audio_info.get("src")
            if not audio_url or not ref:
                continue
            raw_path = os.path.join(td, f"fleurs_{idx}.wav")
            proc_path = os.path.join(td, f"fleurs_{idx}_norm.wav")
            try:
                urllib.request.urlretrieve(audio_url, raw_path)
            except Exception as exc:
                print(f"  [skip {idx}] download failed: {exc}")
                continue
            # Ensure size under 3 MB
            if os.path.getsize(raw_path) > 2_800_000:
                print(f"  [skip {idx}] >2.8 MB")
                continue

            ms_raw, res_raw = post_audio(raw_path, "te", "en")
            hyp_raw = res_raw.get("original_text") or ""
            tr_raw = res_raw.get("translated_text") or ""

            # Reference translation (measures MT quality independently of ASR)
            _, ref_tr_res = post_text(ref, "te", "en")
            ref_tr = ref_tr_res.get("translated_text") or ""

            w_raw = wer(ref, hyp_raw)
            c_raw = cer(ref, hyp_raw)

            rec = {
                "id": r.get("id"),
                "gender": gender,
                "ref": ref,
                "hyp_raw": hyp_raw,
                "wer_raw": round(w_raw, 3),
                "cer_raw": round(c_raw, 3),
                "tr_from_asr": tr_raw,
                "tr_from_ref": ref_tr,
                "status": res_raw.get("status"),
                "err": res_raw.get("error"),
                "asr_ms": (res_raw.get("timings_ms") or {}).get("asr"),
                "wall_ms": ms_raw,
            }

            # Run normalized + padded WAV A/B on first 5 clips
            if idx < 5:
                write_processed_wav(raw_path, proc_path)
                ms_p, res_p = post_audio(proc_path, "te", "en")
                hyp_p = res_p.get("original_text") or ""
                rec["hyp_norm"] = hyp_p
                rec["wer_norm"] = round(wer(ref, hyp_p), 3)
                rec["cer_norm"] = round(cer(ref, hyp_p), 3)
                results["prep_ab"].append({
                    "id": r.get("id"),
                    "wer_raw": rec["wer_raw"], "cer_raw": rec["cer_raw"],
                    "wer_norm": rec["wer_norm"], "cer_norm": rec["cer_norm"],
                })

            results["fleurs_human"].append(rec)
            print(f"[{idx}] id={rec['id']} ({gender}) WER={rec['wer_raw']:.2f} CER={rec['cer_raw']:.2f} status={rec['status']} asr_ms={rec['asr_ms']}")
            print(f"  REF: {ref}")
            print(f"  HYP: {hyp_raw}")
            if "hyp_norm" in rec:
                print(f"  NORM (WER={rec['wer_norm']:.2f} CER={rec['cer_norm']:.2f}): {rec['hyp_norm']}")
            print(f"  MT(ref): {ref_tr}")
            print(f"  MT(asr): {tr_raw}")

        # 2. Separate neural TTS test set: Telugu M/F, Tenglish, numbers, names, negation, Hindi, English
        print("\n=== 2. NEURAL TTS TEST SET (edge-tts — reported separately from human FLEURS) ===")
        tts_cases = [
            ("te_water_F", "నాకు నీళ్లు కావాలి", "te-IN-ShrutiNeural", "te", "en"),
            ("te_water_M", "నాకు నీళ్లు కావాలి", "te-IN-MohanNeural", "te", "en"),
            ("te_college_F", "రేపు నేను కాలేజీకి వెళ్తున్నాను", "te-IN-ShrutiNeural", "te", "en"),
            ("te_college_M", "రేపు నేను కాలేజీకి వెళ్తున్నాను", "te-IN-MohanNeural", "te", "en"),
            ("te_bill_F", "నా కరెంట్ బిల్లు ఎంత వచ్చింది?", "te-IN-ShrutiNeural", "te", "en"),
            ("te_name_num_M", "రాజేష్ గారి కన్స్యూమర్ నంబర్ 004521 చెక్ చేయండి.", "te-IN-MohanNeural", "te", "en"),
            ("tenglish_office_F", "Nenu repu office ki vellanu.", "te-IN-ShrutiNeural", "te", "en"),
            ("tenglish_bill_neg_F", "Please bill pay cheyyaku.", "te-IN-ShrutiNeural", "te", "en"),
            ("hi_water_F", "मुझे पानी चाहिए", "hi-IN-SwaraNeural", "hi", "en"),
            ("en_bill_F", "Please check my electricity bill for consumer number 004521.", "en-IN-NeerjaNeural", "en", "hi"),
        ]
        for tag, spoken, voice, src, tgt in tts_cases:
            mp3 = os.path.join(td, f"{tag}.mp3")
            norm_wav = os.path.join(td, f"{tag}_norm.wav")
            await synth(spoken, voice, mp3)
            _, r_raw = post_audio(mp3, src, tgt)
            hyp_raw = r_raw.get("original_text") or ""
            write_processed_wav(mp3, norm_wav)
            _, r_norm = post_audio(norm_wav, src, tgt)
            hyp_norm = r_norm.get("original_text") or ""
            rec = {
                "tag": tag, "voice": voice, "src": src, "tgt": tgt,
                "spoken": spoken,
                "hyp_raw": hyp_raw,
                "tr_raw": r_raw.get("translated_text") or "",
                "hyp_norm": hyp_norm,
                "tr_norm": r_norm.get("translated_text") or "",
                "status_raw": r_raw.get("status"),
                "status_norm": r_norm.get("status"),
                "err_raw": r_raw.get("error"),
                "err_norm": r_norm.get("error"),
            }
            results["neural_tts"].append(rec)
            print(f"[{tag}] ({voice})")
            print(f"  SPOKEN: {spoken}")
            print(f"  RAW:    {hyp_raw} => {rec['tr_raw']}")
            print(f"  NORM:   {hyp_norm} => {rec['tr_norm']}")

        # Aggregate FLEURS averages
        fh = results["fleurs_human"]
        if fh:
            avg_wer = sum(x["wer_raw"] for x in fh) / len(fh)
            avg_cer = sum(x["cer_raw"] for x in fh) / len(fh)
            print(f"\nFLEURS te_in human baseline (n={len(fh)}): avg WER={avg_wer:.3f}, avg CER={avg_cer:.3f}")
        ab = results["prep_ab"]
        if ab:
            raw_w = sum(x["wer_raw"] for x in ab) / len(ab)
            norm_w = sum(x["wer_norm"] for x in ab) / len(ab)
            raw_c = sum(x["cer_raw"] for x in ab) / len(ab)
            norm_c = sum(x["cer_norm"] for x in ab) / len(ab)
            print(f"Preprocessing A/B (n={len(ab)}): raw WER={raw_w:.3f}/CER={raw_c:.3f} vs norm+pad WER={norm_w:.3f}/CER={norm_c:.3f}")

    out_json = Path("reports") / "telugu_asr_eval_raw.json"
    out_json.parent.mkdir(parents=True, exist_ok=True)
    out_json.write_text(json.dumps(results, ensure_ascii=False, indent=2), encoding="utf-8")
    print(f"Saved raw results to {out_json}")


if __name__ == "__main__":
    asyncio.run(main())
