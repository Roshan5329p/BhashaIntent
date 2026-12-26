import {
  checkRateLimit,
  jsonResponse,
  logOp,
  optionsResponse,
  readBoundedJson,
  validateSlotsForSimulate,
} from "../_shared/bhasha.js";

export function onRequestOptions() {
  return optionsResponse();
}

export async function onRequestPost({ request }) {
  const tStart = Date.now();
  const rl = checkRateLimit(request, 30);
  if (!rl.allowed) {
    logOp("rate_limited", { route: "/api/simulate", status: 429, ms: Date.now() - tStart, error_code: "RATE_LIMITED" });
    return jsonResponse(
      { detail: { code: "RATE_LIMITED", message: `Too many requests. Please wait ${rl.retryAfterSec}s and try again.` } },
      429,
      { "Retry-After": String(rl.retryAfterSec) }
    );
  }
  const parsed = await readBoundedJson(request);
  if (parsed.error) {
    logOp("simulate", { route: "/api/simulate", status: "ok", ms: Date.now() - tStart });
  return jsonResponse({ detail: { code: "INVALID_REQUEST", message: parsed.error } }, parsed.status);
  }

  const body = parsed.data || {};
  const intent = typeof body.intent === "string" ? body.intent.trim() : "";
  const slots = body.slots && typeof body.slots === "object" ? body.slots : {};
  const confirmed = Boolean(body.confirmed);

  const check = validateSlotsForSimulate(intent, slots);
  if (check.errorCode) {
    return jsonResponse(
      { detail: { code: check.errorCode, message: check.message } },
      400
    );
  }
  if (check.missing.length > 0) {
    return jsonResponse(
      {
        detail: {
          code: "MISSING_SLOTS",
          message: `Missing required details: ${check.missing.join(", ")}`,
          missing_slots: check.missing,
        },
      },
      400
    );
  }
  if (check.needsConfirmation && !confirmed) {
    return jsonResponse(
      {
        detail: {
          code: "CONFIRMATION_REQUIRED",
          message: "Consequential action requires explicit user confirmation (confirmed=true).",
        },
      },
      400
    );
  }

  const receiptId = `SIM-${crypto.randomUUID().replace(/-/g, "").slice(0, 8).toUpperCase()}`;
  const parts = Object.entries(check.cleanSlots).map(([k, v]) => `${k}=${v}`);
  const summary =
    `SIMULATED ${intent} executed` + (parts.length > 0 ? ` (${parts.join(", ")})` : "");

  logOp("simulate", { route: "/api/simulate", status: "ok", ms: Date.now() - tStart });
  return jsonResponse({
    simulated: true,
    label: "SIMULATED",
    receipt_id: receiptId,
    intent,
    slots: check.cleanSlots,
    summary,
    disclaimer:
      "SIMULATED — Fictional public service action. No real payment or government API call occurred.",
  });
}
