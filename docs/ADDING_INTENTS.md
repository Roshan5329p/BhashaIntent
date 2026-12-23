# Adding New Intents, Slots & Multilingual Examples

## 1. Register the Intent in `config/schema.yaml`
Add an entry under `intents:` with:
- `required`: list of slot names required before execution
- `optional`: list of optional slot names
- `required_any_of` (optional): e.g., `[[appointment_id], [date]]`
- `needs_confirmation`: `true` for consequential actions (payments, bookings, complaints, cancellations)
- Add any new slot clarification templates under `clarification_templates:` in both `hi-en` and `te-en`.

## 2. Update the Lexicon & Label Lists
1. `config/lexicon.yaml`: add action phrases, services, or categories in Latin, Devanagari, and Telugu scripts.
2. `src/nlu_model.py`:
   - Append the new intent to `INTENT_LABELS` (and `ACTION_INTENTS` is derived automatically).
   - If adding a new entity/slot type, append it to `ENTITY_TYPES` (`BIO_LABELS` updates automatically).
3. `web/app.js`: mirror the new intent in `INTENT_SCHEMA` (required slots + consequential flag).

## 3. Add Multilingual Training & Unseen Evaluation Examples
1. Add structurally distinct paraphrase families (`family_id`) in `scripts/build_multilingual_dataset.py` across all 7 language/script varieties:
   - `hi_devanagari`, `hi_roman`, `hinglish`, `te_telugu`, `te_roman`, `tenglish`, `hi_te_en_mixed`
   - Include missing-slot, negation, correction, and hard-negative examples.
2. Add completely unseen examples to `scripts/make_unseen_eval.py` (never copy training templates).
3. Rebuild and re-train:
   ```powershell
   .venv\Scripts\python.exe scripts\build_multilingual_dataset.py
   .venv\Scripts\python.exe scripts\make_unseen_eval.py
   .venv\Scripts\python.exe train_multilingual.py --models muril,xlmr --epochs 4 --batch-size 16
   .venv\Scripts\python.exe evaluate_multilingual.py
   .venv\Scripts\pytest.exe -q
   ```

## 4. Native Speaker Review
Review newly generated examples in `data/unified/review_queue.jsonl` with native Hindi and Telugu speakers before promoting them to verified gold evaluation data.
