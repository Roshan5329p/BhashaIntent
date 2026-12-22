# BhashaIntent — Pre-Demo & Submission Checklist

## 1. Pre-Demo Technical Check
- [ ] Activate `.venv` (`.\.venv\Scripts\Activate.ps1`)
- [ ] Verify `pytest -q` passes cleanly
- [ ] Start server: `.venv\Scripts\python.exe -m uvicorn app:app --host 127.0.0.1 --port 8000`
- [ ] Open `http://127.0.0.1:8000` in desktop browser and confirm header shows `Ready`
- [ ] Verify microphone permissions work in browser (and test Upload + Text fallback)

## 2. Physical Microphone Verification (Human Required)
- [ ] **Laptop mic test:** Record a 3–5 s `hi-en` clip and a `te-en` clip on the physical demo laptop; verify transcript, Meaning Strip, and JSON.
- [ ] **Phone mic test:** Record/upload a 3–5 s clip on a physical phone (or at 390 px mobile viewport); verify layout and audio upload.

## 3. Exact 5-Step Demo Order
Show actual inference outputs at every step. If any step uses a prerecorded clip as fallback, label it `"prerecorded example"`:
1. **Hindi-English (leading-zero ID + Confirm):** `"Water bill pay karna hai, consumer number zero zero four five two one"` → `PAY_BILL`, `004521`, Confirm → `SIMULATED` receipt.
2. **Telugu-English (Ready):** `"Na electricity bill amount check cheyyi, consumer number 4521"` → `CHECK_BILL`, `ready`.
3. **Negation (Meaning Strip):** `"Bill pay mat karna, sirf amount check karo"` → `"Bill pay"` struck through + `"not requested"`, `CHECK_BILL`, `clarify` service.
4. **Missing detail (One-turn clarify):** `"Appointment book cheyyi"` → `clarify` date → answer `"Tuesday"` → `confirm`.
5. **Noisy / Fault description clip:** `"Ghar mein bijli nahi aa rahi, complaint register karo"` (or a noisy human dev clip) → `REGISTER_COMPLAINT` (`power_outage`), `confirm`.

## 4. Public Tunnel / Hosting Gate (Ask User Approval First!)
- Default temporary HTTPS tunnel (requires demo machine to stay awake during judging):
  `cloudflared tunnel --url http://127.0.0.1:8000`
- Note: Do NOT start a public tunnel, push to a public GitHub repo, or deploy to paid cloud hosting without explicit team confirmation.
- If `bodhan-ai/indic-transcribe-flex` is enabled later, review the **Indic Open Model License v1.0** hosting clause before public deployment.
