(() => {
  "use strict";

  const MAX_UPLOAD_BYTES = 3 * 1024 * 1024;
  const apiUrl = (path) => {
    const base =
      window.BhashaConfig && typeof window.BhashaConfig.getApiBase === "function"
        ? window.BhashaConfig.getApiBase()
        : String(window.BHASHA_API_BASE || "").replace(/\/+$/, "");
    return `${base}${path}`;
  };

  const SLOT_ENUMS = {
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

  const INTENT_SCHEMA = {
    CHECK_BILL: { required: ["service"], consequential: false },
    PAY_BILL: { required: ["service", "consumer_id"], consequential: true },
    CHECK_APPLICATION_STATUS: { required: ["application_id"], consequential: false },
    REGISTER_COMPLAINT: { required: ["complaint_category"], consequential: true },
    BOOK_APPOINTMENT: { required: ["date"], consequential: true },
    CANCEL_APPOINTMENT: {
      required: [],
      requiredAnyOf: [["appointment_id"], ["date"]],
      consequential: true,
    },
    FIND_OFFICE: { required: ["location"], consequential: false },
    HELP: { required: [], consequential: false },
    UNKNOWN: { required: [], consequential: false },
  };

  const LANG_PLACEHOLDERS = {
    "hi-en": "e.g., Mera bijli bill check karo consumer 045129",
    "te-en": "e.g., Na water bill pay cheyyi consumer number 004521",
  };

  const ID_SLOT_KEYS = new Set(["consumer_id", "application_id", "appointment_id"]);
  const SLOT_EVIDENCE_TYPES = new Set([
    "service",
    "consumer_id",
    "application_id",
    "appointment_id",
    "date",
    "location",
    "complaint_category",
  ]);

  const STATE_META = {
    idle: {
      label: "Ready",
      heroDot: "IDLE",
      description: "Select Hindi-English or Telugu-English and speak, upload audio, or type a free-form request.",
      stageSubtitle: "Tap once to speak, tap again to send.",
      micLabel: "Tap to Speak",
      icon: "idle",
    },
    listening: {
      label: "Listening",
      heroDot: "LIVE",
      description: "Speak naturally in Hindi-English or Telugu-English (max 20 seconds).",
      stageSubtitle: "Recording live — tap Stop & Send or Discard anytime.",
      micLabel: "Tap to Stop",
      icon: "listening",
    },
    processing: {
      label: "Processing",
      heroDot: "RUN",
      description: "Running speech & semantic NLU inference on the backend.",
      stageSubtitle: "Analyzing your request…",
      micLabel: "Processing…",
      icon: "processing",
    },
    ready: {
      label: "Ready",
      heroDot: "OK",
      description: "Intent and required details understood. Review slots or run the simulated lookup.",
      stageSubtitle: "Ready for your next request.",
      micLabel: "Tap to Speak",
      icon: "ready",
    },
    confirm: {
      label: "Confirm",
      heroDot: "CHK",
      description: "Verify extracted details and IDs carefully before confirming this simulated action.",
      stageSubtitle: "Confirm details to complete.",
      micLabel: "Tap to Speak",
      icon: "confirm",
    },
    clarify: {
      label: "Clarify",
      heroDot: "ASK",
      description: "One or more details are missing or ambiguous. Reply by voice, text, or edit the slot directly.",
      stageSubtitle: "Awaiting a quick follow-up.",
      micLabel: "Reply Voice",
      icon: "clarify",
    },
    unknown: {
      label: "Unsupported",
      heroDot: "OOS",
      description: "This request is outside the supported simulated public services.",
      stageSubtitle: "Try bills, complaints, appointments, or offices.",
      micLabel: "Tap to Speak",
      icon: "unknown",
    },
    error: {
      label: "Error",
      heroDot: "ERR",
      description: "Inference could not be completed. Use Retry, upload another clip, or try text.",
      stageSubtitle: "You can retry immediately.",
      micLabel: "Try Again",
      icon: "error",
    },
  };

  // DOM References
  const langButtons = Array.from(document.querySelectorAll(".seg-btn[data-lang]"));
  const filterButtons = Array.from(document.querySelectorAll(".filter-pill[data-filter]"));
  const railTabs = Array.from(document.querySelectorAll(".rail-tab[data-nav-view]"));
  const railNavItems = Array.from(document.querySelectorAll(".rail-nav-item[data-intent-quick]"));
  const railAllIntentsBtn = document.getElementById("railAllIntentsBtn");
  const railResetBtn = document.getElementById("railResetBtn");
  const railModelSummary = document.getElementById("railModelSummary");
  const openTechBtn = document.getElementById("openTechBtn");

  const healthPill = document.getElementById("healthPill");
  const healthText = document.getElementById("healthText");
  const kpiTurns = document.getElementById("kpiTurns");
  const kpiLatency = document.getElementById("kpiLatency");

  const uploadTileBtn = document.getElementById("uploadTileBtn");
  const liveVoiceTileBtn = document.getElementById("liveVoiceTileBtn");
  const liveVoiceTileSub = document.getElementById("liveVoiceTileSub");

  const statusHeroCard = document.getElementById("statusHeroCard");
  const heroIntentDisplay = document.getElementById("heroIntentDisplay");

  const voiceStage = document.getElementById("voiceStage");
  const stageSubtitle = document.getElementById("stageSubtitle");
  const telemetryStatusText = document.getElementById("telemetryStatusText");
  const telemetryResetBtn = document.getElementById("telemetryResetBtn");
  const calloutLang = document.getElementById("calloutLang");
  const calloutAsr = document.getElementById("calloutAsr");
  const calloutModel = document.getElementById("calloutModel");
  const timelineCursor = document.getElementById("timelineCursor");

  const timerDisplay = document.getElementById("timerDisplay");
  const micBtn = document.getElementById("micBtn");
  const micBtnLabel = document.getElementById("micBtnLabel");
  const stopBtn = document.getElementById("stopBtn");
  const cancelRecordBtn = document.getElementById("cancelRecordBtn");
  const cancelRequestBtn = document.getElementById("cancelRequestBtn");
  const uploadBtn = document.getElementById("uploadBtn");
  const uploadInput = document.getElementById("uploadInput");

  const micAlert = document.getElementById("micAlert");
  const micAlertTitle = document.getElementById("micAlertTitle");
  const micAlertBody = document.getElementById("micAlertBody");
  const dismissMicAlertBtn = document.getElementById("dismissMicAlertBtn");
  const alertUploadBtn = document.getElementById("alertUploadBtn");
  const alertTextBtn = document.getElementById("alertTextBtn");

  const clarifyContextBanner = document.getElementById("clarifyContextBanner");
  const clarifyContextDesc = document.getElementById("clarifyContextDesc");
  const cancelClarifyBtn = document.getElementById("cancelClarifyBtn");

  const textFallbackForm = document.getElementById("textFallbackForm");
  const textInput = document.getElementById("textInput");
  const clearTextBtn = document.getElementById("clearTextBtn");
  const textSubmitBtn = document.getElementById("textSubmitBtn");

  const errorBanner = document.getElementById("errorBanner");
  const errorBannerText = document.getElementById("errorBannerText");
  const retryLastBtn = document.getElementById("retryLastBtn");
  const dismissErrorBtn = document.getElementById("dismissErrorBtn");

  const meaningStrip = document.getElementById("meaningStrip");
  const translationBox = document.getElementById("translationBox");
  const translationText = document.getElementById("translationText");
  const translationBadge = document.getElementById("translationBadge");

  const resultCard = document.getElementById("resultCard");
  const stateIcon = document.getElementById("stateIcon");
  const stateLabel = document.getElementById("stateLabel");
  const intentBadge = document.getElementById("intentBadge");
  const stateDescription = document.getElementById("stateDescription");

  const clarifyPanel = document.getElementById("clarifyPanel");
  const clarifyQuestionText = document.getElementById("clarifyQuestionText");
  const replyVoiceBtn = document.getElementById("replyVoiceBtn");
  const replyClarifyBtn = document.getElementById("replyClarifyBtn");
  const restartClarifyBtn = document.getElementById("restartClarifyBtn");

  const slotsSection = document.getElementById("slotsSection");
  const slotsEmptyHint = document.getElementById("slotsEmptyHint");
  const slotsGrid = document.getElementById("slotsGrid");

  const idReadbackBox = document.getElementById("idReadbackBox");
  const idReadbackList = document.getElementById("idReadbackList");

  const simulateBar = document.getElementById("simulateBar");
  const simulateBtn = document.getElementById("simulateBtn");
  const cancelActionBtn = document.getElementById("cancelActionBtn");

  const receiptBox = document.getElementById("receiptBox");
  const receiptId = document.getElementById("receiptId");
  const receiptSummary = document.getElementById("receiptSummary");
  const receiptDisclaimer = document.getElementById("receiptDisclaimer");

  const techDetails = document.getElementById("techDetails");
  const latencySummary = document.getElementById("latencySummary");
  const metricStopToRender = document.getElementById("metricStopToRender");
  const metricServerTotal = document.getElementById("metricServerTotal");
  const metricAsrDecode = document.getElementById("metricAsrDecode");
  const metricNlu = document.getElementById("metricNlu");
  const metricTop1 = document.getElementById("metricTop1");
  const metricScores = document.getElementById("metricScores");
  const metricModels = document.getElementById("metricModels");
  const copyJsonBtn = document.getElementById("copyJsonBtn");
  const rawJsonPre = document.getElementById("rawJsonPre");

  const examplesSection = document.getElementById("examplesSection");
  const examplesGrid = document.getElementById("examplesGrid");
  const reloadExamplesBtn = document.getElementById("reloadExamplesBtn");
  const resetSessionBtn = document.getElementById("resetSessionBtn");

  const state = {
    languagePair: "hi-en",
    exampleFilter: "all",
    examples: [],
    selectedExampleId: null,
    activeIntentQuick: null,
    inFlight: false,
    isRecording: false,
    activeController: null,
    lastRequest: null,
    lastValidResponse: null,
    lastRawResponse: null,
    editedSlots: {},
    pendingContext: null,
    turnCount: 0,
  };

  function extractErrorDetail(errBody, fallback) {
    if (!errBody) return fallback;
    const d = errBody.detail !== undefined ? errBody.detail : errBody;
    if (typeof d === "string") return d;
    if (Array.isArray(d) && d.length > 0) {
      return d.map((item) => (item && item.msg ? item.msg : JSON.stringify(item))).join("; ");
    }
    if (typeof d === "object") {
      if (d.code && d.message) return `${d.code}: ${d.message}`;
      if (d.message) return String(d.message);
      if (d.code) return String(d.code);
    }
    return fallback;
  }

  function createSvgIcon(kind) {
    const ns = "http://www.w3.org/2000/svg";
    const svg = document.createElementNS(ns, "svg");
    svg.setAttribute("viewBox", "0 0 24 24");
    svg.setAttribute("width", "14");
    svg.setAttribute("height", "14");
    svg.setAttribute("fill", "none");

    const addPath = (d) => {
      const p = document.createElementNS(ns, "path");
      p.setAttribute("d", d);
      p.setAttribute("stroke", "currentColor");
      p.setAttribute("stroke-width", "2.2");
      p.setAttribute("stroke-linecap", "round");
      p.setAttribute("stroke-linejoin", "round");
      svg.appendChild(p);
    };

    const addCircle = (cx, cy, r, fill) => {
      const c = document.createElementNS(ns, "circle");
      c.setAttribute("cx", String(cx));
      c.setAttribute("cy", String(cy));
      c.setAttribute("r", String(r));
      c.setAttribute("stroke", "currentColor");
      c.setAttribute("stroke-width", "2.2");
      if (fill) c.setAttribute("fill", "currentColor");
      svg.appendChild(c);
    };

    switch (kind) {
      case "listening":
        addCircle(12, 12, 8);
        addCircle(12, 12, 3, true);
        break;
      case "processing":
        addPath("M12 3a9 9 0 1 0 9 9");
        break;
      case "ready":
      case "confirm":
        addCircle(12, 12, 9);
        addPath("M8.5 12.5 11 15l4.5-5");
        break;
      case "clarify":
        addCircle(12, 12, 9);
        addPath("M9.5 9.5a2.5 2.5 0 0 1 4.8.8c0 1.7-2.3 2-2.3 3.7M12 17h.01");
        break;
      case "unknown":
        addCircle(12, 12, 9);
        addPath("M8 12h8");
        break;
      case "error":
        addCircle(12, 12, 9);
        addPath("M15 9l-6 6M9 9l6 6");
        break;
      default:
        addCircle(12, 12, 9);
        addPath("M12 8v4l2.5 2.5");
        break;
    }
    return svg;
  }

  function updateTelemetryLine(stateName) {
    const langName = state.languagePair === "te-en" ? "Telugu-English" : "Hindi-English";
    const meta = STATE_META[stateName] || STATE_META.idle;
    if (telemetryStatusText) {
      telemetryStatusText.textContent = `${langName} · ${meta.label}`;
    }
    if (timelineCursor && !state.isRecording) {
      timelineCursor.style.left = "4%";
      timelineCursor.textContent = meta.heroDot;
    }
  }

  function setCardState(stateName, customDescription) {
    const safeState = STATE_META[stateName] ? stateName : "idle";
    const meta = STATE_META[safeState];

    resultCard.dataset.state = safeState;
    for (const key of Object.keys(STATE_META)) {
      resultCard.classList.remove(`state-${key}`);
      if (voiceStage) voiceStage.classList.remove(`state-${key}`);
      if (statusHeroCard) statusHeroCard.classList.remove(`state-${key}`);
    }
    resultCard.classList.add(`state-${safeState}`);
    if (voiceStage) voiceStage.classList.add(`state-${safeState}`);
    if (statusHeroCard) statusHeroCard.classList.add(`state-${safeState}`);

    stateIcon.replaceChildren(createSvgIcon(meta.icon));
    stateLabel.textContent = meta.label;
    stateDescription.textContent = customDescription || meta.description;
    if (heroIntentDisplay) {
      heroIntentDisplay.textContent =
        state.lastValidResponse && state.lastValidResponse.scores && typeof state.lastValidResponse.scores.top1 === "number" && safeState !== "idle" && safeState !== "listening" && safeState !== "processing"
          ? state.lastValidResponse.scores.top1.toFixed(2)
          : meta.heroDot;
    }
    if (stageSubtitle) stageSubtitle.textContent = meta.stageSubtitle;
    if (!state.isRecording) micBtnLabel.textContent = meta.micLabel;
    updateTelemetryLine(safeState);

    if (window.BhashaVisuals && typeof window.BhashaVisuals.setMode === "function") {
      window.BhashaVisuals.setMode(safeState);
    }
  }

  function setErrorBanner(message, canRetry = false) {
    if (!message) {
      errorBanner.classList.add("is-hidden");
      errorBannerText.textContent = "";
      retryLastBtn.classList.add("is-hidden");
      return;
    }
    errorBannerText.textContent = message;
    retryLastBtn.classList.toggle("is-hidden", !canRetry || !state.lastRequest);
    errorBanner.classList.remove("is-hidden");
  }

  function setInFlight(busy) {
    state.inFlight = busy;
    micBtn.disabled = busy;
    uploadBtn.disabled = busy;
    uploadTileBtn.disabled = busy;
    liveVoiceTileBtn.disabled = busy;
    uploadInput.disabled = busy;
    textSubmitBtn.disabled = busy;
    simulateBtn.disabled = busy;
    reloadExamplesBtn.disabled = busy;
    cancelRequestBtn.classList.toggle("is-hidden", !busy);

    for (const btn of langButtons) btn.disabled = busy || state.isRecording;
    for (const btn of examplesGrid.querySelectorAll(".example-btn")) btn.disabled = busy || state.isRecording;
  }

  function setRecordingControls(recording) {
    state.isRecording = recording;
    micBtn.classList.toggle("is-listening", recording);
    liveVoiceTileBtn.classList.toggle("is-listening", recording);
    if (liveVoiceTileSub) liveVoiceTileSub.textContent = recording ? "Listening…" : "Tap to speak";
    micBtn.setAttribute("aria-label", recording ? "Stop voice recording and send" : "Start voice recording");
    micBtnLabel.textContent = recording ? "Tap to Stop" : STATE_META[resultCard.dataset.state || "idle"].micLabel;
    stopBtn.disabled = !recording;
    cancelRecordBtn.classList.toggle("is-hidden", !recording);
    uploadBtn.disabled = recording || state.inFlight;
    uploadTileBtn.disabled = recording || state.inFlight;
    textSubmitBtn.disabled = recording || state.inFlight;
    timerDisplay.classList.toggle("is-warning", false);

    for (const btn of langButtons) btn.disabled = recording || state.inFlight;
    for (const btn of examplesGrid.querySelectorAll(".example-btn")) btn.disabled = recording || state.inFlight;
  }

  function updateContextBanner() {
    if (!state.pendingContext) {
      clarifyContextBanner.classList.add("is-hidden");
      clarifyContextDesc.textContent = "";
      return;
    }
    const intentText = state.pendingContext.prior_intent || "previous request";
    const slotText = state.pendingContext.awaiting_slot ? ` — awaiting "${state.pendingContext.awaiting_slot}"` : "";
    clarifyContextDesc.textContent = `Continuing ${intentText}${slotText}. Speak, upload, or type your reply.`;
    clarifyContextBanner.classList.remove("is-hidden");
  }

  function armClarificationContext() {
    if (!state.lastValidResponse) return null;
    const resp = state.lastValidResponse;
    const awaiting = Array.isArray(resp.missing_slots) && resp.missing_slots.length > 0 ? resp.missing_slots[0] : null;
    state.pendingContext = {
      prior_intent: resp.intent || null,
      prior_slots: { ...state.editedSlots },
      awaiting_slot: awaiting,
      turn_count: Math.max(1, state.turnCount),
    };
    updateContextBanner();
    return state.pendingContext;
  }

  function resetToIdle() {
    if (state.activeController) {
      state.activeController.abort();
      state.activeController = null;
    }
    state.pendingContext = null;
    state.lastValidResponse = null;
    state.lastRequest = null;
    state.editedSlots = {};
    state.selectedExampleId = null;
    state.activeIntentQuick = null;
    state.turnCount = 0;
    if (kpiTurns) kpiTurns.textContent = "00";
    if (kpiLatency) kpiLatency.textContent = "—";
    if (metricTop1) metricTop1.textContent = "—";
    updateContextBanner();
    setErrorBanner("");
    updateSelectedExampleHighlight();
    for (const item of railNavItems) item.classList.remove("is-active");

    meaningStrip.replaceChildren();
    const placeholder = document.createElement("span");
    placeholder.className = "meaning-placeholder";
    placeholder.textContent = "Speak, upload audio, or type below to see highlighted action, slot, and negation spans.";
    meaningStrip.appendChild(placeholder);
    resetTranslation();

    intentBadge.classList.add("is-hidden");
    intentBadge.textContent = "";
    clarifyPanel.classList.add("is-hidden");
    slotsSection.classList.add("is-hidden");
    if (slotsEmptyHint) slotsEmptyHint.classList.remove("is-hidden");
    slotsGrid.replaceChildren();
    idReadbackBox.classList.add("is-hidden");
    idReadbackList.replaceChildren();
    simulateBar.classList.add("is-hidden");
    receiptBox.classList.add("is-hidden");
    receiptBox.classList.remove("is-entering");

    setCardState("idle");
  }

  function resetTranslation() {
    if (!translationBox || !translationText || !translationBadge) return;
    translationBox.classList.remove("is-error");
    translationText.classList.add("is-placeholder");
    translationText.textContent = "Natural English translation will appear here.";
    translationBadge.classList.add("is-hidden");
    translationBadge.textContent = "";
  }

  function renderTranslation(englishTranslation, translationError, translationProvider) {
    if (!translationBox || !translationText || !translationBadge) return;
    translationText.classList.remove("is-placeholder");
    if (englishTranslation && String(englishTranslation).trim()) {
      translationBox.classList.remove("is-error");
      translationText.textContent = String(englishTranslation).trim();
      translationBadge.textContent = "Translated";
      translationBadge.title = translationProvider ? `Provider: ${translationProvider}` : "";
      translationBadge.classList.remove("is-hidden");
    } else if (translationError && String(translationError).trim()) {
      translationBox.classList.add("is-error");
      translationText.textContent = String(translationError).trim();
      translationBadge.textContent = "Unavailable";
      translationBadge.title = "";
      translationBadge.classList.remove("is-hidden");
    } else {
      translationBox.classList.add("is-error");
      translationText.textContent = "English translation unavailable for this input.";
      translationBadge.textContent = "Unavailable";
      translationBadge.title = "";
      translationBadge.classList.remove("is-hidden");
    }
  }

  function getMissingRequiredForIntent(intent, slotMap) {
    const spec = INTENT_SCHEMA[intent];
    if (!spec) return [];
    const missing = [];
    for (const key of spec.required || []) {
      const val = slotMap[key];
      if (val === undefined || val === null || String(val).trim() === "") missing.push(key);
    }
    if (spec.requiredAnyOf && spec.requiredAnyOf.length > 0) {
      const satisfied = spec.requiredAnyOf.some((group) =>
        group.every((k) => slotMap[k] !== undefined && slotMap[k] !== null && String(slotMap[k]).trim() !== "")
      );
      if (!satisfied) missing.push(spec.requiredAnyOf[0][0]);
    }
    return missing;
  }

  function spanPriority(type) {
    if (type === "negated_action") return 3;
    if (type === "action") return 2;
    if (SLOT_EVIDENCE_TYPES.has(type)) return 1;
    return 0;
  }

  /**
   * Render transcript into #meaningStrip strictly using createTextNode / textContent.
   */
  function renderMeaningStrip(transcript, evidence) {
    meaningStrip.replaceChildren();

    if (!transcript) {
      const empty = document.createElement("span");
      empty.className = "meaning-placeholder";
      empty.textContent = "No transcript returned for this request.";
      meaningStrip.appendChild(empty);
      return;
    }

    const len = transcript.length;
    const rawItems = Array.isArray(evidence) ? evidence : [];
    const prioritized = rawItems
      .map((item) => ({
        type: String(item.type || ""),
        start: Math.max(0, Math.min(len, Number(item.start) || 0)),
        end: Math.max(0, Math.min(len, Number(item.end) || 0)),
      }))
      .filter((item) => item.end > item.start)
      .sort((a, b) => spanPriority(b.type) - spanPriority(a.type) || (b.end - b.start) - (a.end - a.start) || a.start - b.start);

    const chosen = [];
    for (const cand of prioritized) {
      if (!chosen.some((k) => !(cand.end <= k.start || cand.start >= k.end))) chosen.push(cand);
    }
    chosen.sort((a, b) => a.start - b.start);

    let pos = 0;
    let tokenIdx = 0;
    for (const span of chosen) {
      if (span.start > pos) {
        meaningStrip.appendChild(document.createTextNode(transcript.slice(pos, span.start)));
      }
      const sliceText = transcript.slice(span.start, span.end);
      const delayStyle = `${Math.min(tokenIdx * 55, 320)}ms`;

      if (span.type === "negated_action") {
        const wrap = document.createElement("span");
        wrap.className = "ev-token ev-negated-wrap";
        wrap.style.animationDelay = delayStyle;
        const struck = document.createElement("span");
        struck.className = "ev-negated-text";
        struck.textContent = sliceText;
        const tag = document.createElement("span");
        tag.className = "ev-negated-tag";
        tag.textContent = "not requested";
        wrap.appendChild(struck);
        wrap.appendChild(tag);
        meaningStrip.appendChild(wrap);
        tokenIdx += 1;
      } else if (span.type === "action") {
        const el = document.createElement("span");
        el.className = "ev-token ev-action";
        el.style.animationDelay = delayStyle;
        el.textContent = sliceText;
        meaningStrip.appendChild(el);
        tokenIdx += 1;
      } else if (SLOT_EVIDENCE_TYPES.has(span.type)) {
        const el = document.createElement("span");
        el.className = "ev-token ev-slot";
        el.style.animationDelay = delayStyle;
        el.title = span.type;
        el.textContent = sliceText;
        meaningStrip.appendChild(el);
        tokenIdx += 1;
      } else {
        meaningStrip.appendChild(document.createTextNode(sliceText));
      }
      pos = span.end;
    }

    if (pos < len) meaningStrip.appendChild(document.createTextNode(transcript.slice(pos)));
  }

  function renderIdReadback(slots, visible) {
    idReadbackList.replaceChildren();
    if (!visible) {
      idReadbackBox.classList.add("is-hidden");
      return;
    }
    const entries = [];
    for (const key of ID_SLOT_KEYS) {
      const val = slots[key];
      if (val !== undefined && val !== null && String(val).trim() !== "") entries.push([key, String(val).trim()]);
    }
    if (entries.length === 0) {
      idReadbackBox.classList.add("is-hidden");
      return;
    }

    for (const [key, val] of entries) {
      const row = document.createElement("div");
      row.className = "id-readback-item";
      const name = document.createElement("span");
      name.className = "slot-key";
      name.textContent = `${key}:`;
      const tiles = document.createElement("div");
      tiles.className = "digit-tiles";
      tiles.setAttribute("aria-label", `${key} digits ${val.split("").join(" ")}`);

      let stillLeadingZero = true;
      for (const ch of val) {
        const tile = document.createElement("span");
        tile.className = "digit-tile";
        if (stillLeadingZero && ch === "0") {
          tile.classList.add("is-leading-zero");
        } else if (ch >= "1" && ch <= "9") {
          stillLeadingZero = false;
        }
        tile.textContent = ch;
        tiles.appendChild(tile);
      }
      row.appendChild(name);
      row.appendChild(tiles);
      idReadbackList.appendChild(row);
    }
    idReadbackBox.classList.remove("is-hidden");
  }

  function syncSlotActions() {
    const resp = state.lastValidResponse;
    if (!resp || !resp.intent || resp.intent === "UNKNOWN") return;
    const spec = INTENT_SCHEMA[resp.intent];
    if (!spec) return;

    const missingNow = getMissingRequiredForIntent(resp.intent, state.editedSlots);
    const allSatisfied = missingNow.length === 0;
    const isConfirm = Boolean(spec.consequential);

    renderIdReadback(state.editedSlots, allSatisfied && isConfirm);

    if (allSatisfied) {
      simulateBtn.textContent = isConfirm ? "Confirm (Simulated)" : "Run Simulated Lookup";
      simulateBar.classList.remove("is-hidden");
      if (resp.status === "clarify") {
        setCardState(isConfirm ? "confirm" : "ready", "All required details are filled. Review and proceed below.");
      }
    } else {
      simulateBar.classList.add("is-hidden");
    }
  }

  function renderSlots(slots, missingSlots, currentStatus) {
    slotsGrid.replaceChildren();
    const slotMap = slots && typeof slots === "object" ? slots : {};
    const missingList = Array.isArray(missingSlots) ? missingSlots : [];

    const keys = [];
    for (const k of Object.keys(slotMap)) if (!keys.includes(k)) keys.push(k);
    for (const k of missingList) if (!keys.includes(k)) keys.push(k);

    if (keys.length === 0) {
      slotsSection.classList.add("is-hidden");
      if (slotsEmptyHint) slotsEmptyHint.classList.remove("is-hidden");
      renderIdReadback({}, false);
      return;
    }

    if (slotsEmptyHint) slotsEmptyHint.classList.add("is-hidden");
    keys.forEach((key, idx) => {
      const rawVal = slotMap[key];
      const strVal = rawVal === undefined || rawVal === null ? "" : String(rawVal);
      state.editedSlots[key] = strVal;

      const isMissing = missingList.includes(key) && strVal === "";
      const chip = document.createElement("div");
      chip.className = isMissing ? "slot-chip is-missing" : "slot-chip";
      chip.style.animationDelay = `${Math.min(idx * 55, 220)}ms`;

      const labelRow = document.createElement("div");
      labelRow.className = "slot-label-row";
      const label = document.createElement("label");
      label.className = "slot-key";
      const inputId = `slot-input-${key}`;
      label.setAttribute("for", inputId);
      label.textContent = key;
      labelRow.appendChild(label);

      const missingTag = document.createElement("span");
      missingTag.className = "slot-missing-tag";
      missingTag.textContent = "missing";
      if (!isMissing) missingTag.classList.add("is-hidden");
      labelRow.appendChild(missingTag);
      chip.appendChild(labelRow);

      let control;
      if (SLOT_ENUMS[key]) {
        control = document.createElement("select");
        control.className = "slot-select";
        control.id = inputId;
        const blankOpt = document.createElement("option");
        blankOpt.value = "";
        blankOpt.textContent = `Select ${key}…`;
        control.appendChild(blankOpt);
        const options = [...SLOT_ENUMS[key]];
        if (strVal && !options.includes(strVal)) options.push(strVal);
        for (const optVal of options) {
          const opt = document.createElement("option");
          opt.value = optVal;
          opt.textContent = optVal;
          if (optVal === strVal) opt.selected = true;
          control.appendChild(opt);
        }
      } else {
        control = document.createElement("input");
        control.type = "text";
        control.className = "slot-input";
        control.id = inputId;
        control.value = strVal;
        control.placeholder =
          key === "date" ? "YYYY-MM-DD" : ID_SLOT_KEYS.has(key) ? "Preserve leading zeros" : `Enter ${key}`;
      }

      const handleEdit = () => {
        state.editedSlots[key] = control.value;
        const empty = control.value.trim() === "";
        chip.classList.toggle("is-missing", empty && missingList.includes(key));
        missingTag.classList.toggle("is-hidden", !(empty && missingList.includes(key)));
        receiptBox.classList.add("is-hidden");
        receiptBox.classList.remove("is-entering");
        syncSlotActions();
      };

      control.addEventListener("input", handleEdit);
      control.addEventListener("change", handleEdit);
      chip.appendChild(control);
      slotsGrid.appendChild(chip);
    });

    slotsSection.classList.remove("is-hidden");
    renderIdReadback(state.editedSlots, currentStatus === "confirm");
  }

  function renderTechnicalDetails(response, stopToRenderMs) {
    state.lastRawResponse = response;
    rawJsonPre.textContent = JSON.stringify(response, null, 2);

    const timings = (response && response.timings_ms) || {};
    const fmt = (v) => (typeof v === "number" && Number.isFinite(v) ? `${v.toFixed(0)} ms` : "—");
    const stopStr = typeof stopToRenderMs === "number" && Number.isFinite(stopToRenderMs) ? `${stopToRenderMs.toFixed(0)} ms` : "—";

    metricStopToRender.textContent = stopStr;
    metricServerTotal.textContent = typeof timings.total === "number" ? `${timings.total.toFixed(0)}ms` : "—";
    if (kpiLatency) {
      kpiLatency.textContent = typeof timings.nlu === "number" ? String(Math.round(timings.nlu)) : "—";
    }

    const asrParts = [];
    if (typeof timings.asr === "number") asrParts.push(`ASR ${timings.asr.toFixed(1)} ms`);
    if (typeof timings.decode === "number") asrParts.push(`Dec ${timings.decode.toFixed(1)} ms`);
    metricAsrDecode.textContent = asrParts.length > 0 ? asrParts.join(" · ") : "—";
    metricNlu.textContent = `NLU ${fmt(timings.nlu)}`;

    const scores = (response && response.scores) || {};
    const top1Str = typeof scores.top1 === "number" && Number.isFinite(scores.top1) ? scores.top1.toFixed(2) : "—";
    const marginStr = typeof scores.margin === "number" && Number.isFinite(scores.margin) ? scores.margin.toFixed(2) : "—";
    if (metricTop1) metricTop1.textContent = top1Str;
    metricScores.textContent = `Margin ${marginStr}`;

    const models = (response && response.models) || {};
    const modelParts = [models.asr, models.intent].filter(Boolean);
    metricModels.textContent = modelParts.length > 0 ? modelParts.join(" · ") : "—";
    if (calloutModel && models.intent) calloutModel.textContent = models.intent;

    latencySummary.textContent = typeof timings.total === "number" ? `Total ${timings.total.toFixed(0)} ms · Browser ${stopStr}` : "Timings recorded";
  }

  function renderPredictResponse(response, startPerf) {
    const status = response.status || "error";

    if (status === "error") {
      const errCode = response.error && response.error.code ? response.error.code : "ERROR";
      const errMsg = response.error && response.error.message ? response.error.message : "The backend returned an error.";
      renderTechnicalDetails(response, performance.now() - startPerf);

      if (state.lastValidResponse) {
        setCardState(state.lastValidResponse.status || "ready");
        setErrorBanner(`${errCode}: ${errMsg} (Showing last valid result below.)`, true);
        return;
      }

      setErrorBanner(`${errCode}: ${errMsg}`, true);
      setCardState("error", `${errCode}: ${errMsg}`);
      resetTranslation();
      intentBadge.classList.add("is-hidden");
      clarifyPanel.classList.add("is-hidden");
      slotsSection.classList.add("is-hidden");
      if (slotsEmptyHint) slotsEmptyHint.classList.remove("is-hidden");
      idReadbackBox.classList.add("is-hidden");
      simulateBar.classList.add("is-hidden");
      receiptBox.classList.add("is-hidden");
      return;
    }

    setErrorBanner("");
    state.lastValidResponse = response;
    state.editedSlots = {};
    state.turnCount += 1;
    if (kpiTurns) kpiTurns.textContent = String(state.turnCount).padStart(2, "0");

    state.pendingContext = null;
    updateContextBanner();
    renderMeaningStrip(response.transcript, response.evidence);
    renderTranslation(
      response.english_translation,
      response.translation_error,
      response.translation_provider
    );

    if (response.intent) {
      intentBadge.textContent = response.intent;
      intentBadge.classList.remove("is-hidden");
    } else {
      intentBadge.classList.add("is-hidden");
    }

    receiptBox.classList.add("is-hidden");
    receiptBox.classList.remove("is-entering");

    renderSlots(response.slots, response.missing_slots, status);

    if (status === "clarify") {
      clarifyQuestionText.textContent = response.clarification_question || "Please provide the missing information.";
      clarifyPanel.classList.remove("is-hidden");
      simulateBar.classList.add("is-hidden");
    } else if (status === "confirm" || status === "ready") {
      clarifyPanel.classList.add("is-hidden");
      simulateBtn.textContent = status === "confirm" ? "Confirm (Simulated)" : "Run Simulated Lookup";
      simulateBar.classList.remove("is-hidden");
    } else {
      clarifyPanel.classList.add("is-hidden");
      simulateBar.classList.add("is-hidden");
    }

    setCardState(status);
    renderTechnicalDetails(response, performance.now() - startPerf);
  }

  async function submitTextPrediction(text, opts = {}) {
    const trimmed = String(text || "").trim();
    if (!trimmed || state.inFlight || state.isRecording) return;

    const controller = new AbortController();
    state.activeController = controller;
    state.lastRequest = { type: "text", text: trimmed, referenceDate: opts.referenceDate || null };

    const startPerf = performance.now();
    setErrorBanner("");
    setInFlight(true);
    setCardState("processing", "Analyzing text input…");

    const payload = { text: trimmed, language_pair: state.languagePair };
    if (opts.referenceDate) payload.reference_date = opts.referenceDate;
    if (state.pendingContext) payload.context = state.pendingContext;

    try {
      const res = await fetch(apiUrl("/api/predict-text"), {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify(payload),
        signal: controller.signal,
      });
      if (!res.ok) {
        let detail = `HTTP ${res.status}`;
        try { detail = extractErrorDetail(await res.json(), detail); } catch (_) { /* ignore */ }
        throw new Error(detail);
      }
      renderPredictResponse(await res.json(), startPerf);
    } catch (err) {
      if (err && err.name === "AbortError") {
        setCardState(state.lastValidResponse ? state.lastValidResponse.status : "idle", "Request cancelled.");
        return;
      }
      const msg = err && err.message ? err.message : "Network error during text prediction.";
      setErrorBanner(`Request failed: ${msg}`, true);
      setCardState(state.lastValidResponse ? state.lastValidResponse.status : "error", msg);
    } finally {
      if (state.activeController === controller) state.activeController = null;
      setInFlight(false);
    }
  }

  async function submitAudioPrediction(blobOrFile, inputType, stopPerfOverride) {
    if (!blobOrFile || state.inFlight) return;

    if (blobOrFile.size > MAX_UPLOAD_BYTES) {
      setErrorBanner("INVALID_AUDIO: Audio file exceeds the 5 MB limit.", false);
      if (!state.lastValidResponse) setCardState("error", "Selected file is larger than 5 MB.");
      return;
    }

    const controller = new AbortController();
    state.activeController = controller;
    state.lastRequest = { type: "audio", blob: blobOrFile, inputType };

    const startPerf = stopPerfOverride || performance.now();
    setErrorBanner("");
    setInFlight(true);
    setCardState("processing", "Transcribing audio & running NLU…");

    const formData = new FormData();
    const filename =
      blobOrFile instanceof File && blobOrFile.name
        ? blobOrFile.name
        : `recording.${(blobOrFile.type || "webm").includes("ogg") ? "ogg" : "webm"}`;
    formData.append("audio", blobOrFile, filename);
    formData.append("language_pair", state.languagePair);
    formData.append("input_type", inputType);
    if (state.pendingContext) formData.append("context", JSON.stringify(state.pendingContext));

    try {
      const res = await fetch(apiUrl("/api/predict"), { method: "POST", body: formData, signal: controller.signal });
      if (!res.ok) {
        let detail = `HTTP ${res.status}`;
        try { detail = extractErrorDetail(await res.json(), detail); } catch (_) { /* ignore */ }
        throw new Error(detail);
      }
      renderPredictResponse(await res.json(), startPerf);
    } catch (err) {
      if (err && err.name === "AbortError") {
        setCardState(state.lastValidResponse ? state.lastValidResponse.status : "idle", "Audio request cancelled.");
        return;
      }
      const msg = err && err.message ? err.message : "Network error during audio prediction.";
      setErrorBanner(`Audio request failed: ${msg}`, true);
      setCardState(state.lastValidResponse ? state.lastValidResponse.status : "error", msg);
    } finally {
      if (state.activeController === controller) state.activeController = null;
      setInFlight(false);
    }
  }

  async function submitSimulation() {
    if (state.inFlight || state.isRecording || !state.lastValidResponse || !state.lastValidResponse.intent) return;
    const controller = new AbortController();
    state.activeController = controller;
    setErrorBanner("");
    setInFlight(true);

    const cleanedSlots = {};
    for (const [k, v] of Object.entries(state.editedSlots)) {
      if (v !== undefined && v !== null && String(v).trim() !== "") cleanedSlots[k] = String(v).trim();
    }

    try {
      const res = await fetch(apiUrl("/api/simulate"), {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({
          intent: state.lastValidResponse.intent,
          slots: cleanedSlots,
          confirmed: true,
          language_pair: state.languagePair,
        }),
        signal: controller.signal,
      });
      if (!res.ok) {
        let detail = `HTTP ${res.status}`;
        try { detail = extractErrorDetail(await res.json(), detail); } catch (_) { /* ignore */ }
        throw new Error(detail);
      }
      const data = await res.json();
      receiptId.textContent = `Receipt: ${data.receipt_id || "SIM-0000"}`;
      receiptSummary.textContent = data.summary || "Simulated action completed.";
      receiptDisclaimer.textContent =
        data.disclaimer || "SIMULATED — Fictional public service action. No real payment or government API call occurred.";

      receiptBox.classList.remove("is-entering");
      receiptBox.classList.remove("is-hidden");
      void receiptBox.offsetWidth;
      receiptBox.classList.add("is-entering");
    } catch (err) {
      if (err && err.name === "AbortError") return;
      setErrorBanner(`Simulation failed: ${err && err.message ? err.message : "Request failed."}`, false);
    } finally {
      if (state.activeController === controller) state.activeController = null;
      setInFlight(false);
    }
  }

  async function fetchHealth() {
    try {
      const res = await fetch(apiUrl("/api/health"));
      if (!res.ok) throw new Error(`HTTP ${res.status}`);
      const data = await res.json();

      healthPill.classList.remove("is-checking", "is-ok", "is-degraded", "is-offline");
      if (calloutAsr) calloutAsr.textContent = data.asr_backend || "whisper";
      if (calloutModel) calloutModel.textContent = data.intent_model_version || "—";
      if (railModelSummary) {
        railModelSummary.textContent = data.intent_model_version || data.asr_model || "BhashaIntent";
      }

      if (data.status === "ok" && data.ready) {
        healthPill.classList.add("is-ok");
        healthText.textContent = `Ready · ${data.asr_backend || "asr"} · ${data.intent_model_version || "nlu"}`;
      } else {
        healthPill.classList.add("is-degraded");
        healthText.textContent = `Degraded · ${data.asr_backend || "asr"}`;
      }
    } catch (_) {
      healthPill.classList.remove("is-checking", "is-ok", "is-degraded");
      healthPill.classList.add("is-offline");
      healthText.textContent = "Cloud API unavailable · Retry";
    }
  }

  function updateSelectedExampleHighlight() {
    for (const btn of examplesGrid.querySelectorAll(".example-btn")) {
      btn.classList.toggle("is-selected", btn.dataset.exampleId === state.selectedExampleId);
    }
  }

  function renderExamples() {
    examplesGrid.replaceChildren();
    let filtered =
      state.exampleFilter === "all"
        ? state.examples
        : state.examples.filter((item) => item.language_pair === state.exampleFilter);

    if (filtered.length === 0) {
      const empty = document.createElement("p");
      empty.className = "examples-empty";
      empty.textContent = "No demo examples match this filter.";
      examplesGrid.appendChild(empty);
      return;
    }

    for (const item of filtered) {
      const text = item.text || item.transcript || "";
      if (!text) continue;
      const lang = item.language_pair === "te-en" ? "te-en" : "hi-en";

      const btn = document.createElement("button");
      btn.type = "button";
      btn.className = "example-btn";
      btn.dataset.exampleId = item.id || text;
      btn.disabled = state.inFlight || state.isRecording;

      const meta = document.createElement("div");
      meta.className = "example-meta";
      const badge = document.createElement("span");
      badge.className = "example-badge";
      badge.textContent = "Text example";
      const langTag = document.createElement("span");
      langTag.className = "example-lang";
      langTag.textContent = lang;
      meta.appendChild(badge);
      meta.appendChild(langTag);

      const body = document.createElement("span");
      body.className = "example-text";
      body.textContent = text;

      btn.appendChild(meta);
      btn.appendChild(body);
      btn.addEventListener("click", () => {
        state.pendingContext = null;
        updateContextBanner();
        state.selectedExampleId = btn.dataset.exampleId;
        updateSelectedExampleHighlight();
        setLanguagePair(lang);
        textInput.value = text;
        submitTextPrediction(text, { referenceDate: item.reference_date || null });
      });

      examplesGrid.appendChild(btn);
    }
    updateSelectedExampleHighlight();
  }

  async function fetchExamples() {
    try {
      const res = await fetch(apiUrl("/api/examples"));
      if (!res.ok) throw new Error(`HTTP ${res.status}`);
      const data = await res.json();
      state.examples = Array.isArray(data) ? data : Array.isArray(data.examples) ? data.examples : [];
      renderExamples();
    } catch (_) {
      examplesGrid.replaceChildren();
      const errEl = document.createElement("p");
      errEl.className = "examples-empty";
      errEl.textContent = "Could not load /api/examples from backend.";
      examplesGrid.appendChild(errEl);
    }
  }

  function setLanguagePair(lang, syncTranslatorSelect = true) {
    if (lang !== "hi-en" && lang !== "te-en") return;
    state.languagePair = lang;
    for (const btn of langButtons) {
      const active = btn.dataset.lang === lang;
      btn.classList.toggle("is-active", active);
      btn.setAttribute("aria-pressed", active ? "true" : "false");
    }
    textInput.placeholder = LANG_PLACEHOLDERS[lang] || LANG_PLACEHOLDERS["hi-en"];
    if (calloutLang) calloutLang.textContent = lang;
    if (syncTranslatorSelect && trSourceSelect) {
      const nextSrc = lang === "te-en" ? "te" : "hi";
      trSourceSelect.value = nextSrc;
      if (trTargetSelect && trTargetSelect.value === nextSrc) {
        trTargetSelect.value = "en";
        updateTrTargetBadge();
      }
    }
    updateTelemetryLine(resultCard.dataset.state || "idle");
  }

  // Quick intent rail items jump to a matching sample if available
  const INTENT_STARTERS = {
    PAY_BILL: { "hi-en": "Water bill pay karna hai consumer number 004521", "te-en": "Na water bill pay cheyyi consumer number 004521" },
    CHECK_BILL: { "hi-en": "Mera bijli bill check karo", "te-en": "Na electricity bill amount check cheyyi" },
    REGISTER_COMPLAINT: { "hi-en": "Madhapur mein subah se paani nahi aa raha hai, complaint register karo", "te-en": "Tolichowki lo current ravatledu complaint pettandi" },
    BOOK_APPOINTMENT: { "hi-en": "Tuesday ko electricity appointment book karo", "te-en": "Friday ki water office appointment book cheyyi" },
    CANCEL_APPOINTMENT: { "hi-en": "Mera appointment APT-009 cancel karo", "te-en": "Na appointment APT-009 cancel cheyyi" },
    CHECK_APPLICATION_STATUS: { "hi-en": "Mera application APP-0042 status check karo", "te-en": "నా application APP-0042 status check చెయ్యి" },
    FIND_OFFICE: { "hi-en": "Nearest water service office kahan hai?", "te-en": "Nearest water service office ekkada undi?" },
    HELP: { "hi-en": "Tum kya kya kar sakte ho? Help chahiye", "te-en": "Em services support chestaru? Help cheppandi" },
  };

  const modeTranslatorTab = document.getElementById("modeTranslatorTab");
  const modeServicesTab = document.getElementById("modeServicesTab");
  const headerModePill = document.getElementById("headerModePill");
  const translatorModePanel = document.getElementById("translatorModePanel");
  const servicesModePanel = document.getElementById("servicesModePanel");

  const trSourceSelect = document.getElementById("trSourceSelect");
  const trTargetSelect = document.getElementById("trTargetSelect");
  const trSwapBtn = document.getElementById("trSwapBtn");
  const generalTranslateForm = document.getElementById("generalTranslateForm");
  const trInput = document.getElementById("trInput");
  const trClearBtn = document.getElementById("trClearBtn");
  const trSubmitBtn = document.getElementById("trSubmitBtn");
  const trErrorBanner = document.getElementById("trErrorBanner");
  const trErrorText = document.getElementById("trErrorText");
  const trRetryBtn = document.getElementById("trRetryBtn");
  const backendConfigBar = document.getElementById("backendConfigBar");
  const backendUrlInput = document.getElementById("backendUrlInput");
  const backendConnectBtn = document.getElementById("backendConnectBtn");
  const backendResetBtn = document.getElementById("backendResetBtn");
  let lastTrRequest = null;
  const trDetectedBadge = document.getElementById("trDetectedBadge");
  const trOriginalText = document.getElementById("trOriginalText");
  const trEditTranscriptBtn = document.getElementById("trEditTranscriptBtn");
  const trTargetBadge = document.getElementById("trTargetBadge");
  const trTranslatedText = document.getElementById("trTranslatedText");
  const trCopyBtn = document.getElementById("trCopyBtn");
  const trMetaNote = document.getElementById("trMetaNote");
  const trStartersGrid = document.getElementById("trStartersGrid");

  const LANG_LABELS = {
    auto: "Auto-detect",
    hi: "Hindi (हिन्दी)",
    te: "Telugu (తెలుగు)",
    en: "English",
  };

  const EVERYDAY_STARTERS = [
    { topic: "Education", src: "hi", tgt: "en", text: "कल मेरा कॉलेज का exam है, बहुत डर लग रहा है।" },
    { topic: "Work", src: "hi", tgt: "te", text: "मेरा laptop आज office meeting में freeze हो गया।" },
    { topic: "Travel", src: "en", tgt: "hi", text: "Where is the nearest metro station? I don't want to miss my train." },
    { topic: "Food", src: "en", tgt: "te", text: "Please don't add too much spice to the biryani." },
    { topic: "Family", src: "te", tgt: "en", text: "అమ్మకు ఈరోజు కొంచెం జ్వరం ఉంది, ఆసుపత్రికి తీసుకెళ్లాలి." },
    { topic: "Shopping", src: "te", tgt: "en", text: "Ee shoes ki 20% discount unda, leka full price ah?" },
    { topic: "Casual", src: "te", tgt: "hi", text: "నేను ఈ weekend నా friends తో movie కి వెళ్తున్నాను." },
  ];

  let appMode = "translator";

  function setAppMode(mode) {
    appMode = mode === "services" ? "services" : "translator";
    if (translatorModePanel) translatorModePanel.classList.toggle("is-hidden", appMode !== "translator");
    if (servicesModePanel) servicesModePanel.classList.toggle("is-hidden", appMode !== "services");
    if (modeTranslatorTab) {
      const active = appMode === "translator";
      modeTranslatorTab.classList.toggle("is-active", active);
      modeTranslatorTab.setAttribute("aria-selected", active ? "true" : "false");
    }
    if (modeServicesTab) {
      const active = appMode === "services";
      modeServicesTab.classList.toggle("is-active", active);
      modeServicesTab.setAttribute("aria-selected", active ? "true" : "false");
    }
    if (headerModePill) {
      headerModePill.textContent =
        appMode === "translator"
          ? "General Translator · Hindi / Telugu / English"
          : "Public Services · Simulated";
    }
  }

  function updateTrTargetBadge() {
    if (!trTargetBadge || !trTargetSelect) return;
    trTargetBadge.textContent = LANG_LABELS[trTargetSelect.value] || "English";
  }

  function setTrError(msg, showRetry = false) {
    if (!trErrorBanner || !trErrorText) return;
    if (msg) {
      trErrorText.textContent = msg;
      trErrorBanner.classList.remove("is-hidden");
      if (trRetryBtn) trRetryBtn.classList.toggle("is-hidden", !showRetry);
    } else {
      trErrorText.textContent = "";
      trErrorBanner.classList.add("is-hidden");
      if (trRetryBtn) trRetryBtn.classList.add("is-hidden");
    }
  }

  function renderGeneralTranslation(data) {
    if (trOriginalText) {
      trOriginalText.classList.remove("is-placeholder");
      trOriginalText.textContent = data.original_text || "";
    }
    if (trDetectedBadge) {
      const det = data.detected_source_lang || data.source_lang || "auto";
      trDetectedBadge.textContent = LANG_LABELS[det] || det;
    }
    if (data.status === "error" || !data.translated_text) {
      const errMsg =
        (data.error && data.error.message) || "Translation failed. Please retry.";
      setTrError(errMsg, true);
      if (trTranslatedText) {
        trTranslatedText.classList.remove("is-loading");
        trTranslatedText.classList.add("is-placeholder");
        trTranslatedText.textContent = "Translation unavailable.";
      }
      if (trCopyBtn) trCopyBtn.disabled = true;
      return;
    }
    setTrError("");
    if (trTranslatedText) {
      trTranslatedText.classList.remove("is-loading");
      trTranslatedText.classList.remove("is-placeholder");
      trTranslatedText.textContent = data.translated_text;
    }
    if (trTargetBadge) {
      trTargetBadge.textContent = LANG_LABELS[data.target_lang] || data.target_lang;
      trTargetBadge.title = data.provider ? `Provider: ${data.provider}` : "";
    }
    if (trCopyBtn) trCopyBtn.disabled = false;
    if (trMetaNote) {
      const ms = data.timings_ms && typeof data.timings_ms.translation === "number"
        ? ` · ${data.timings_ms.translation.toFixed(0)} ms`
        : "";
      trMetaNote.textContent = `${data.provider || "translator"}${ms} · Independent of intent classifier`;
    }
  }

  const TR_CACHE_MAX = 25;
  const trSessionCache = new Map();
  let trActiveController = null;
  let trSlowTimer = null;

  function clearTrSlowTimer() {
    if (trSlowTimer !== null) {
      window.clearTimeout(trSlowTimer);
      trSlowTimer = null;
    }
  }

  function armTrSlowTimer(message) {
    clearTrSlowTimer();
    trSlowTimer = window.setTimeout(() => {
      if (trMetaNote) trMetaNote.textContent = message;
    }, 3000);
  }

  function abortTrInFlight() {
    clearTrSlowTimer();
    if (trActiveController) {
      trActiveController.abort();
      trActiveController = null;
    }
  }

  function cacheSetTr(key, value) {
    if (trSessionCache.size >= TR_CACHE_MAX) {
      const oldestKey = trSessionCache.keys().next().value;
      trSessionCache.delete(oldestKey);
    }
    trSessionCache.set(key, value);
  }

  async function fetchJsonWithRetry(url, init, { timeoutMs = 25000, maxRetries = 1 } = {}) {
    let lastErr = null;
    for (let attempt = 0; attempt <= maxRetries; attempt += 1) {
      const controller = new AbortController();
      const parentSignal = init && init.signal;
      let timedOut = false;
      const onParentAbort = () => controller.abort();
      if (parentSignal) {
        if (parentSignal.aborted) {
          const abortErr = new DOMException("Aborted", "AbortError");
          throw abortErr;
        }
        parentSignal.addEventListener("abort", onParentAbort, { once: true });
      }
      const timeoutId = window.setTimeout(() => {
        timedOut = true;
        controller.abort();
      }, timeoutMs);

      try {
        const res = await fetch(url, { ...init, signal: controller.signal });
        if (res.status === 429) {
          let msg = "Rate limit or daily free-tier AI quota reached. Please wait and try again.";
          try {
            const j = await res.json();
            if (j?.error?.message) msg = j.error.message;
          } catch (_) {}
          const qErr = new Error(msg);
          qErr.noRetry = true;
          throw qErr;
        }
        if ((res.status === 502 || res.status === 503 || res.status === 504) && attempt < maxRetries) {
          await new Promise((r) => window.setTimeout(r, 600));
          continue;
        }
        if (!res.ok) {
          const httpErr = new Error(`HTTP ${res.status}`);
          if (res.status < 500) httpErr.noRetry = true;
          throw httpErr;
        }
        return await res.json();
      } catch (err) {
        if (parentSignal && parentSignal.aborted) {
          throw err;
        }
        if (timedOut) {
          lastErr = new Error("Request timed out. Please retry.");
        } else {
          lastErr = err;
        }
        if (err && err.noRetry) throw err;
        if (attempt < maxRetries) {
          await new Promise((r) => window.setTimeout(r, 600));
          continue;
        }
        throw lastErr;
      } finally {
        window.clearTimeout(timeoutId);
        if (parentSignal) parentSignal.removeEventListener("abort", onParentAbort);
      }
    }
    throw lastErr || new Error("Request failed.");
  }

  async function submitGeneralTextTranslation(text) {
    const clean = String(text || "").trim();
    if (!clean) {
      setTrError("Please enter text to translate.");
      return;
    }
    const src = trSourceSelect ? trSourceSelect.value : "auto";
    const tgt = trTargetSelect ? trTargetSelect.value : "en";
    const cacheKey = `${src}|${tgt}|${clean}`;

    // Cancel any previous stale translation request.
    abortTrInFlight();
    lastTrRequest = { type: "text", text: clean };
    if (trEditTranscriptBtn) trEditTranscriptBtn.classList.add("is-hidden");
    setTrError("");

    // Reuse session-only in-memory cache (never persisted to disk/localStorage).
    if (trSessionCache.has(cacheKey)) {
      const cached = trSessionCache.get(cacheKey);
      renderGeneralTranslation(cached);
      if (trMetaNote) {
        trMetaNote.textContent = `${cached.provider || "translator"} · instant (session cache)`;
      }
      setCardState("ready");
      return;
    }

    const controller = new AbortController();
    trActiveController = controller;

    if (trSubmitBtn) {
      trSubmitBtn.disabled = true;
      trSubmitBtn.textContent = "Translating…";
    }
    if (trTranslatedText) {
      trTranslatedText.classList.add("is-loading");
      trTranslatedText.classList.remove("is-placeholder");
      trTranslatedText.textContent = "Translating…";
    }
    armTrSlowTimer("Still translating on Cloudflare edge…");
    setCardState("processing", "Translating text…");
    try {
      const data = await fetchJsonWithRetry(apiUrl("/api/translate-text"), {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ text: clean, source_lang: src, target_lang: tgt }),
        signal: controller.signal,
      }, { timeoutMs: 25000, maxRetries: 1 });

      if (controller.signal.aborted) return;
      renderGeneralTranslation(data);
      if (data.status === "ok" && data.translated_text) {
        cacheSetTr(cacheKey, data);
      }
      setCardState(data.status === "ok" ? "ready" : "error");
    } catch (err) {
      if (err && err.name === "AbortError") return;
      const msg = err && err.message ? err.message : "Cloud translation service unavailable.";
      setTrError(`Translation failed (${msg}). Your input is preserved — retry anytime.`, true);
      if (trTranslatedText) {
        trTranslatedText.classList.remove("is-loading");
        trTranslatedText.classList.add("is-placeholder");
        trTranslatedText.textContent = "Translation unavailable — please retry.";
      }
      setCardState("error", msg);
    } finally {
      if (trActiveController === controller) {
        trActiveController = null;
        clearTrSlowTimer();
      }
      if (trSubmitBtn) {
        trSubmitBtn.disabled = false;
        trSubmitBtn.textContent = "Translate →";
      }
    }
  }

  async function submitGeneralAudioTranslation(blobOrFile, inputType) {
    if (!blobOrFile) return;
    abortTrInFlight();
    lastTrRequest = { type: "audio", blob: blobOrFile, inputType };
    if (trEditTranscriptBtn) trEditTranscriptBtn.classList.add("is-hidden");
    if (blobOrFile.size > MAX_UPLOAD_BYTES) {
      setTrError("INVALID_AUDIO: Audio file exceeds the 3 MB free-tier cloud limit (~20s recording).");
      return;
    }
    const controller = new AbortController();
    trActiveController = controller;
    setTrError("");
    if (trTranslatedText) {
      trTranslatedText.classList.add("is-loading");
      trTranslatedText.classList.remove("is-placeholder");
      trTranslatedText.textContent = "Transcribing & translating audio…";
    }
    armTrSlowTimer("Still transcribing speech on Cloudflare Whisper…");
    setCardState("processing", "Transcribing & translating audio…");
    const formData = new FormData();
    const mime = String(blobOrFile.type || "").toLowerCase();
    const ext = mime.includes("wav") ? "wav" : mime.includes("ogg") ? "ogg" : "webm";
    const filename =
      blobOrFile instanceof File && blobOrFile.name
        ? blobOrFile.name
        : `recording.${ext}`;
    formData.append("audio", blobOrFile, filename);
    formData.append("source_lang", trSourceSelect ? trSourceSelect.value : "auto");
    formData.append("target_lang", trTargetSelect ? trTargetSelect.value : "en");
    formData.append("input_type", inputType);
    try {
      const data = await fetchJsonWithRetry(apiUrl("/api/translate-audio"), {
        method: "POST",
        body: formData,
        signal: controller.signal,
      }, { timeoutMs: 35000, maxRetries: 0 });
      if (controller.signal.aborted) return;
      renderGeneralTranslation(data);
      setCardState(data.status === "ok" ? "ready" : "error");
      if (trEditTranscriptBtn && data.original_text) trEditTranscriptBtn.classList.remove("is-hidden");
    } catch (err) {
      if (err && err.name === "AbortError") return;
      const msg = err && err.message ? err.message : "Audio translation failed.";
      setTrError(`Audio translation failed (${msg}). You can retry or type directly above.`, true);
      if (trTranslatedText) {
        trTranslatedText.classList.remove("is-loading");
        trTranslatedText.classList.add("is-placeholder");
        trTranslatedText.textContent = "Translation unavailable — please retry or use text input.";
      }
      setCardState("error", msg);
    } finally {
      if (trActiveController === controller) {
        trActiveController = null;
        clearTrSlowTimer();
      }
    }
  }

  function renderEverydayStarters() {
    if (!trStartersGrid) return;
    trStartersGrid.replaceChildren();
    for (const item of EVERYDAY_STARTERS) {
      const btn = document.createElement("button");
      btn.type = "button";
      btn.className = "tr-starter-btn";
      const meta = document.createElement("div");
      meta.className = "tr-starter-meta";
      const topicTag = document.createElement("span");
      topicTag.className = "pill-badge pill-lime";
      topicTag.textContent = item.topic;
      const dirTag = document.createElement("span");
      dirTag.className = "pill-badge pill-gray";
      dirTag.textContent = `${item.src} → ${item.tgt}`;
      meta.appendChild(topicTag);
      meta.appendChild(dirTag);
      const body = document.createElement("span");
      body.className = "tr-starter-text";
      body.textContent = item.text;
      btn.appendChild(meta);
      btn.appendChild(body);
      btn.addEventListener("click", () => {
        if (trSourceSelect) trSourceSelect.value = item.src;
        if (trTargetSelect) trTargetSelect.value = item.tgt;
        updateTrTargetBadge();
        if (trInput) trInput.value = item.text;
        submitGeneralTextTranslation(item.text);
      });
      trStartersGrid.appendChild(btn);
    }
  }

  if (modeTranslatorTab) {
    modeTranslatorTab.addEventListener("click", () => setAppMode("translator"));
  }
  if (modeServicesTab) {
    modeServicesTab.addEventListener("click", () => setAppMode("services"));
  }
  if (trSourceSelect) {
    trSourceSelect.addEventListener("change", () => {
      const val = trSourceSelect.value;
      if (val === "te") setLanguagePair("te-en", false);
      else if (val === "hi") setLanguagePair("hi-en", false);
    });
  }
  if (trTargetSelect) {
    trTargetSelect.addEventListener("change", updateTrTargetBadge);
  }
  if (trSwapBtn) {
    trSwapBtn.addEventListener("click", () => {
      if (!trSourceSelect || !trTargetSelect) return;
      trSwapBtn.classList.remove("is-swapping");
      void trSwapBtn.offsetWidth;
      trSwapBtn.classList.add("is-swapping");
      window.setTimeout(() => trSwapBtn.classList.remove("is-swapping"), 340);
      const curSrc = trSourceSelect.value;
      const curTgt = trTargetSelect.value;
      const newSrc = curTgt;
      const newTgt = curSrc === "auto" ? (curTgt === "en" ? "hi" : "en") : curSrc;
      trSourceSelect.value = newSrc;
      trTargetSelect.value = newTgt;
      updateTrTargetBadge();
      if (trTranslatedText && !trTranslatedText.classList.contains("is-placeholder") && trInput) {
        trInput.value = trTranslatedText.textContent || "";
      }
    });
  }
  if (generalTranslateForm) {
    generalTranslateForm.addEventListener("submit", (event) => {
      event.preventDefault();
      if (trInput) submitGeneralTextTranslation(trInput.value);
    });
  }
  if (trEditTranscriptBtn) {
    trEditTranscriptBtn.addEventListener("click", () => {
      if (!trInput || !trOriginalText) return;
      trInput.value = trOriginalText.textContent || "";
      trInput.scrollIntoView({ behavior: "smooth", block: "center" });
      trInput.focus();
      if (trMetaNote) {
        trMetaNote.textContent = "Edit the recognized transcript above and click Translate →";
      }
    });
  }
  if (trClearBtn) {
    trClearBtn.addEventListener("click", () => {
      abortTrInFlight();
      if (trInput) trInput.value = "";
      if (trEditTranscriptBtn) trEditTranscriptBtn.classList.add("is-hidden");
      if (trOriginalText) {
        trOriginalText.classList.add("is-placeholder");
        trOriginalText.textContent = "Your typed sentence or speech transcript will appear here.";
      }
      if (trTranslatedText) {
        trTranslatedText.classList.add("is-placeholder");
        trTranslatedText.textContent = "Natural translation will appear here.";
      }
      if (trDetectedBadge) trDetectedBadge.textContent = "Ready";
      if (trCopyBtn) trCopyBtn.disabled = true;
      setTrError("");
      if (trInput) trInput.focus();
    });
  }
  if (trCopyBtn) {
    trCopyBtn.addEventListener("click", async () => {
      if (!trTranslatedText || trTranslatedText.classList.contains("is-placeholder")) return;
      try {
        await navigator.clipboard.writeText(trTranslatedText.textContent || "");
        trCopyBtn.textContent = "Copied ✓";
        trCopyBtn.classList.add("is-copied");
        window.setTimeout(() => {
          trCopyBtn.textContent = "Copy";
          trCopyBtn.classList.remove("is-copied");
        }, 1500);
      } catch {
        trCopyBtn.textContent = "Copy failed";
        window.setTimeout(() => { trCopyBtn.textContent = "Copy"; }, 1400);
      }
    });
  }
  if (trRetryBtn) {
    trRetryBtn.addEventListener("click", () => {
      if (!lastTrRequest) return;
      if (lastTrRequest.type === "text") submitGeneralTextTranslation(lastTrRequest.text);
      else if (lastTrRequest.type === "audio") submitGeneralAudioTranslation(lastTrRequest.blob, lastTrRequest.inputType);
    });
  }
  if (healthPill && backendConfigBar) {
    const toggleConfig = () => {
      backendConfigBar.classList.toggle("is-hidden");
      if (backendUrlInput && window.BhashaConfig) {
        backendUrlInput.value = window.BhashaConfig.getApiBase() || "";
      }
    };
    healthPill.addEventListener("click", toggleConfig);
    healthPill.addEventListener("keydown", (e) => {
      if (e.key === "Enter" || e.key === " ") { e.preventDefault(); toggleConfig(); }
    });
  }
  if (backendConnectBtn && backendUrlInput && window.BhashaConfig) {
    backendConnectBtn.addEventListener("click", () => {
      const ok = window.BhashaConfig.setApiBase(backendUrlInput.value);
      if (!ok) {
        setTrError("Enter a valid https:// Cloudflare Tunnel URL (or http://localhost:8000).", false);
        return;
      }
      setTrError("");
      fetchHealth();
      fetchExamples();
    });
  }
  if (backendResetBtn && window.BhashaConfig) {
    backendResetBtn.addEventListener("click", () => {
      window.BhashaConfig.clearApiBase();
      if (backendUrlInput) backendUrlInput.value = "";
      fetchHealth();
      fetchExamples();
    });
  }

  for (const item of railNavItems) {
    item.addEventListener("click", () => {
      if (state.inFlight || state.isRecording) return;
      setAppMode("services");
      const intentKey = item.dataset.intentQuick;
      state.activeIntentQuick = intentKey;
      for (const n of railNavItems) n.classList.toggle("is-active", n === item);
      const starter = INTENT_STARTERS[intentKey] && INTENT_STARTERS[intentKey][state.languagePair];
      if (starter) {
        textInput.value = starter;
        submitTextPrediction(starter);
      }
    });
  }

  renderEverydayStarters();
  updateTrTargetBadge();
  setAppMode("translator");

  // Initialize Recorder
  const recorder = new window.BhashaRecorder.VoiceRecorder({
    onTick(formatted, elapsedSec, progress) {
      timerDisplay.textContent = formatted;
      timerDisplay.classList.toggle("is-warning", elapsedSec >= 16);
      if (timelineCursor) {
        const pct = Math.max(4, Math.min(88, 4 + progress * 84));
        timelineCursor.style.left = `${pct.toFixed(1)}%`;
        timelineCursor.textContent = `${String(Math.floor(elapsedSec)).padStart(2, "0")}s`;
      }
      if (window.BhashaVisuals && typeof window.BhashaVisuals.setProgress === "function") {
        window.BhashaVisuals.setProgress(progress);
      }
    },
    onStateChange(recording, analyser) {
      setRecordingControls(recording);
      if (recording) {
        micAlert.classList.add("is-hidden");
        setErrorBanner("");
        setCardState("listening");
        window.BhashaVisuals.startWaveform(analyser);
      } else {
        window.BhashaVisuals.stopWaveform();
      }
    },
    onComplete({ blob, stopPerf }) {
      timerDisplay.textContent = window.BhashaRecorder.formatTimer(0);
      if (!blob || blob.size === 0) {
        setErrorBanner("No audio captured. Please try speaking again or use Upload / Text.", false);
        setCardState(state.lastValidResponse ? state.lastValidResponse.status : "idle");
        return;
      }
      if (appMode === "translator") {
        submitGeneralAudioTranslation(blob, "microphone");
      } else {
        submitAudioPrediction(blob, "microphone", stopPerf);
      }
    },
    onCancel() {
      timerDisplay.textContent = window.BhashaRecorder.formatTimer(0);
      setCardState(state.lastValidResponse ? state.lastValidResponse.status : "idle", "Recording discarded.");
    },
    onError(err) {
      timerDisplay.textContent = window.BhashaRecorder.formatTimer(0);
      const code = err && err.code ? String(err.code) : "";
      if (code === "NO_DEVICE") micAlertTitle.textContent = "No microphone detected.";
      else if (code === "DEVICE_BUSY") micAlertTitle.textContent = "Microphone is busy.";
      else if (code === "UNSUPPORTED") micAlertTitle.textContent = "Recording not supported.";
      else if (code === "TOO_SHORT") micAlertTitle.textContent = "Recording too short.";
      else if (code === "SILENCE") micAlertTitle.textContent = "No speech detected.";
      else micAlertTitle.textContent = "Microphone permission denied.";
      const msg = err && err.message ? err.message : "Microphone access denied or unavailable.";
      micAlertBody.textContent = msg;
      micAlert.classList.remove("is-hidden");
      setErrorBanner(`Microphone error: ${msg}`, false);
      setCardState(state.lastValidResponse ? state.lastValidResponse.status : "idle");
    },
  });

  // Wire Controls
  for (const btn of langButtons) {
    btn.addEventListener("click", () => {
      if (state.isRecording || state.inFlight) return;
      setLanguagePair(btn.dataset.lang);
    });
  }

  for (const btn of filterButtons) {
    btn.addEventListener("click", () => {
      state.exampleFilter = btn.dataset.filter || "all";
      for (const b of filterButtons) {
        const active = b === btn;
        b.classList.toggle("is-active", active);
        b.setAttribute("aria-pressed", active ? "true" : "false");
      }
      renderExamples();
    });
  }

  const toggleMic = () => {
    if (state.inFlight) return;
    if (state.isRecording) recorder.stop();
    else recorder.start();
  };

  micBtn.addEventListener("click", toggleMic);
  liveVoiceTileBtn.addEventListener("click", toggleMic);
  stopBtn.addEventListener("click", () => { if (state.isRecording) recorder.stop(); });
  cancelRecordBtn.addEventListener("click", () => { if (state.isRecording || recorder.isStarting) recorder.cancel(); });
  cancelRequestBtn.addEventListener("click", () => { if (state.activeController) state.activeController.abort(); });

  uploadBtn.addEventListener("click", () => { if (!state.inFlight && !state.isRecording) uploadInput.click(); });
  uploadTileBtn.addEventListener("click", () => { if (!state.inFlight && !state.isRecording) uploadInput.click(); });
  alertUploadBtn.addEventListener("click", () => uploadInput.click());
  alertTextBtn.addEventListener("click", () => textInput.focus());
  dismissMicAlertBtn.addEventListener("click", () => micAlert.classList.add("is-hidden"));

  uploadInput.addEventListener("change", () => {
    const file = uploadInput.files && uploadInput.files[0];
    uploadInput.value = "";
    if (file) {
      if (appMode === "translator") {
        submitGeneralAudioTranslation(file, "upload");
      } else {
        submitAudioPrediction(file, "upload", performance.now());
      }
    }
  });

  clearTextBtn.addEventListener("click", () => {
    textInput.value = "";
    textInput.focus();
  });

  retryLastBtn.addEventListener("click", () => {
    if (!state.lastRequest || state.inFlight || state.isRecording) return;
    if (state.lastRequest.type === "text") {
      submitTextPrediction(state.lastRequest.text, { referenceDate: state.lastRequest.referenceDate });
    } else if (state.lastRequest.type === "audio") {
      submitAudioPrediction(state.lastRequest.blob, state.lastRequest.inputType, performance.now());
    }
  });

  dismissErrorBtn.addEventListener("click", () => setErrorBanner(""));

  textFallbackForm.addEventListener("submit", (event) => {
    event.preventDefault();
    submitTextPrediction(textInput.value);
  });

  replyVoiceBtn.addEventListener("click", () => {
    if (state.inFlight || state.isRecording) return;
    armClarificationContext();
    recorder.start();
  });

  replyClarifyBtn.addEventListener("click", () => {
    armClarificationContext();
    textInput.focus();
  });

  restartClarifyBtn.addEventListener("click", resetToIdle);
  cancelClarifyBtn.addEventListener("click", () => {
    state.pendingContext = null;
    updateContextBanner();
  });

  railAllIntentsBtn.addEventListener("click", () => {
    for (const n of railNavItems) n.classList.remove("is-active");
    examplesSection.scrollIntoView({ behavior: "smooth", block: "start" });
  });
  railResetBtn.addEventListener("click", resetToIdle);
  telemetryResetBtn.addEventListener("click", resetToIdle);
  resetSessionBtn.addEventListener("click", resetToIdle);
  openTechBtn.addEventListener("click", () => {
    techDetails.open = true;
    techDetails.scrollIntoView({ behavior: "smooth", block: "nearest" });
  });

  simulateBtn.addEventListener("click", submitSimulation);
  cancelActionBtn.addEventListener("click", resetToIdle);

  copyJsonBtn.addEventListener("click", async () => {
    try {
      await navigator.clipboard.writeText(rawJsonPre.textContent || "{}");
      copyJsonBtn.textContent = "Copied";
      window.setTimeout(() => { copyJsonBtn.textContent = "Copy"; }, 1500);
    } catch (_) {
      copyJsonBtn.textContent = "Failed";
      window.setTimeout(() => { copyJsonBtn.textContent = "Copy"; }, 1500);
    }
  });

  reloadExamplesBtn.addEventListener("click", fetchExamples);

  // Boot
  setLanguagePair("hi-en");
  setCardState("idle");
  fetchHealth();
  fetchExamples();
})();
