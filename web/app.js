(() => {
  "use strict";

  const MAX_UPLOAD_BYTES = 5 * 1024 * 1024;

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

  // Mirrors config/schema.yaml for live client-side button state updates.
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
      label: "Ready for Input",
      description:
        "Select Hindi-English or Telugu-English and tap the microphone, upload an audio clip, or use the text fallback.",
      stageSubtitle: "Tap once to speak, tap again to send.",
      micLabel: "Tap to Speak",
      icon: "idle",
    },
    listening: {
      label: "Listening…",
      description: "Speak naturally in Hindi-English or Telugu-English (max 20 seconds).",
      stageSubtitle: "Recording live — tap Stop & Send or Discard anytime.",
      micLabel: "Tap to Stop",
      icon: "listening",
    },
    processing: {
      label: "Processing…",
      description: "Running speech & NLU inference on the backend.",
      stageSubtitle: "Analyzing your request on the server…",
      micLabel: "Processing…",
      icon: "processing",
    },
    ready: {
      label: "Ready",
      description: "Intent and required details understood. You can edit slots or run the simulated lookup.",
      stageSubtitle: "Ready for your next request.",
      micLabel: "Tap to Speak",
      icon: "ready",
    },
    confirm: {
      label: "Confirm Action",
      description: "Verify the extracted details and IDs below before confirming this simulated action.",
      stageSubtitle: "Review details carefully before confirming.",
      micLabel: "Tap to Speak",
      icon: "confirm",
    },
    clarify: {
      label: "Clarification Needed",
      description: "One or more required details are missing or ambiguous. Reply by voice, text, or edit the slot directly.",
      stageSubtitle: "Awaiting a quick follow-up detail.",
      micLabel: "Reply by Voice",
      icon: "clarify",
    },
    unknown: {
      label: "Unsupported / Out of Scope",
      description: "This request could not be matched to a supported simulated public service.",
      stageSubtitle: "Try asking about bills, complaints, appointments, or offices.",
      micLabel: "Tap to Speak",
      icon: "unknown",
    },
    error: {
      label: "Error",
      description: "Inference could not be completed. Use Retry, upload another file, or try the text fallback.",
      stageSubtitle: "Something went wrong — you can retry right away.",
      micLabel: "Try Again",
      icon: "error",
    },
  };

  // DOM Elements
  const langButtons = Array.from(document.querySelectorAll(".seg-btn[data-lang]"));
  const filterButtons = Array.from(document.querySelectorAll(".filter-pill[data-filter]"));
  const healthPill = document.getElementById("healthPill");
  const healthText = document.getElementById("healthText");

  const voiceStage = document.getElementById("voiceStage");
  const stageSubtitle = document.getElementById("stageSubtitle");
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
  const textSubmitBtn = document.getElementById("textSubmitBtn");

  const errorBanner = document.getElementById("errorBanner");
  const errorBannerText = document.getElementById("errorBannerText");
  const retryLastBtn = document.getElementById("retryLastBtn");
  const dismissErrorBtn = document.getElementById("dismissErrorBtn");

  const meaningStrip = document.getElementById("meaningStrip");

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

  const latencySummary = document.getElementById("latencySummary");
  const metricStopToRender = document.getElementById("metricStopToRender");
  const metricServerTotal = document.getElementById("metricServerTotal");
  const metricAsrDecode = document.getElementById("metricAsrDecode");
  const metricNlu = document.getElementById("metricNlu");
  const metricScores = document.getElementById("metricScores");
  const metricModels = document.getElementById("metricModels");
  const copyJsonBtn = document.getElementById("copyJsonBtn");
  const rawJsonPre = document.getElementById("rawJsonPre");

  const examplesGrid = document.getElementById("examplesGrid");
  const reloadExamplesBtn = document.getElementById("reloadExamplesBtn");

  // Application State
  const state = {
    languagePair: "hi-en",
    exampleFilter: "all",
    examples: [],
    selectedExampleId: null,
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
    svg.setAttribute("width", "18");
    svg.setAttribute("height", "18");
    svg.setAttribute("fill", "none");

    const addPath = (d, opts = {}) => {
      const p = document.createElementNS(ns, "path");
      p.setAttribute("d", d);
      p.setAttribute("stroke", opts.stroke || "currentColor");
      p.setAttribute("stroke-width", opts.width || "2");
      p.setAttribute("stroke-linecap", "round");
      p.setAttribute("stroke-linejoin", "round");
      if (opts.fill) p.setAttribute("fill", opts.fill);
      svg.appendChild(p);
    };

    const addCircle = (cx, cy, r, opts = {}) => {
      const c = document.createElementNS(ns, "circle");
      c.setAttribute("cx", String(cx));
      c.setAttribute("cy", String(cy));
      c.setAttribute("r", String(r));
      c.setAttribute("stroke", opts.stroke || "currentColor");
      c.setAttribute("stroke-width", opts.width || "2");
      if (opts.fill) c.setAttribute("fill", opts.fill);
      svg.appendChild(c);
    };

    switch (kind) {
      case "listening":
        addCircle(12, 12, 8);
        addCircle(12, 12, 3, { fill: "currentColor" });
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
      case "idle":
      default:
        addCircle(12, 12, 9);
        addPath("M12 8v4l2.5 2.5");
        break;
    }
    return svg;
  }

  function setCardState(stateName, customDescription) {
    const safeState = STATE_META[stateName] ? stateName : "idle";
    const meta = STATE_META[safeState];

    resultCard.dataset.state = safeState;
    for (const key of Object.keys(STATE_META)) {
      resultCard.classList.remove(`state-${key}`);
      if (voiceStage) voiceStage.classList.remove(`state-${key}`);
    }
    resultCard.classList.add(`state-${safeState}`);
    if (voiceStage) voiceStage.classList.add(`state-${safeState}`);

    stateIcon.replaceChildren(createSvgIcon(meta.icon));
    stateLabel.textContent = meta.label;
    stateDescription.textContent = customDescription || meta.description;
    if (stageSubtitle) stageSubtitle.textContent = meta.stageSubtitle;
    if (!state.isRecording) {
      micBtnLabel.textContent = meta.micLabel;
    }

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
    uploadInput.disabled = busy;
    textSubmitBtn.disabled = busy;
    simulateBtn.disabled = busy;
    reloadExamplesBtn.disabled = busy;
    cancelRequestBtn.classList.toggle("is-hidden", !busy);

    for (const btn of langButtons) {
      btn.disabled = busy || state.isRecording;
    }
    for (const btn of examplesGrid.querySelectorAll(".example-btn")) {
      btn.disabled = busy || state.isRecording;
    }
  }

  function setRecordingControls(recording) {
    state.isRecording = recording;
    micBtn.classList.toggle("is-listening", recording);
    micBtn.setAttribute(
      "aria-label",
      recording ? "Stop voice recording and send" : "Start voice recording"
    );
    micBtnLabel.textContent = recording ? "Tap to Stop" : STATE_META[resultCard.dataset.state || "idle"].micLabel;
    stopBtn.disabled = !recording;
    cancelRecordBtn.classList.toggle("is-hidden", !recording);
    uploadBtn.disabled = recording || state.inFlight;
    textSubmitBtn.disabled = recording || state.inFlight;
    timerDisplay.classList.toggle("is-listening", recording);
    if (!recording) {
      timerDisplay.classList.remove("is-warning");
    }

    for (const btn of langButtons) {
      btn.disabled = recording || state.inFlight;
    }
    for (const btn of examplesGrid.querySelectorAll(".example-btn")) {
      btn.disabled = recording || state.inFlight;
    }
  }

  function updateContextBanner() {
    if (!state.pendingContext) {
      clarifyContextBanner.classList.add("is-hidden");
      clarifyContextDesc.textContent = "";
      return;
    }
    const intentText = state.pendingContext.prior_intent || "previous request";
    const slotText = state.pendingContext.awaiting_slot
      ? ` — awaiting "${state.pendingContext.awaiting_slot}"`
      : "";
    clarifyContextDesc.textContent = `Continuing ${intentText}${slotText}. Speak, upload, or type your reply.`;
    clarifyContextBanner.classList.remove("is-hidden");
  }

  function armClarificationContext() {
    if (!state.lastValidResponse) return null;
    const resp = state.lastValidResponse;
    const awaiting =
      Array.isArray(resp.missing_slots) && resp.missing_slots.length > 0
        ? resp.missing_slots[0]
        : null;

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
    state.turnCount = 0;
    updateContextBanner();
    setErrorBanner("");
    updateSelectedExampleHighlight();

    meaningStrip.replaceChildren();
    const placeholder = document.createElement("span");
    placeholder.className = "meaning-placeholder";
    placeholder.textContent =
      "Speak, upload audio, or enter text to inspect highlighted action, slot, and negation spans.";
    meaningStrip.appendChild(placeholder);

    intentBadge.classList.add("is-hidden");
    intentBadge.textContent = "";
    clarifyPanel.classList.add("is-hidden");
    slotsSection.classList.add("is-hidden");
    slotsGrid.replaceChildren();
    idReadbackBox.classList.add("is-hidden");
    idReadbackList.replaceChildren();
    simulateBar.classList.add("is-hidden");
    receiptBox.classList.add("is-hidden");
    receiptBox.classList.remove("is-entering");

    setCardState("idle");
  }

  function getMissingRequiredForIntent(intent, slotMap) {
    const spec = INTENT_SCHEMA[intent];
    if (!spec) return [];
    const missing = [];
    for (const key of spec.required || []) {
      const val = slotMap[key];
      if (val === undefined || val === null || String(val).trim() === "") {
        missing.push(key);
      }
    }
    if (spec.requiredAnyOf && spec.requiredAnyOf.length > 0) {
      const satisfied = spec.requiredAnyOf.some((group) =>
        group.every((k) => {
          const val = slotMap[k];
          return val !== undefined && val !== null && String(val).trim() !== "";
        })
      );
      if (!satisfied) {
        missing.push(spec.requiredAnyOf[0][0]);
      }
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
   * Never uses innerHTML.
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

    // Prioritize negated_action > action > slot, then longest span, then earliest start.
    const prioritized = rawItems
      .map((item) => ({
        type: String(item.type || ""),
        start: Math.max(0, Math.min(len, Number(item.start) || 0)),
        end: Math.max(0, Math.min(len, Number(item.end) || 0)),
      }))
      .filter((item) => item.end > item.start)
      .sort(
        (a, b) =>
          spanPriority(b.type) - spanPriority(a.type) ||
          (b.end - b.start) - (a.end - a.start) ||
          a.start - b.start
      );

    // Keep non-overlapping highest-priority spans, then sort left-to-right.
    const chosen = [];
    for (const cand of prioritized) {
      const overlaps = chosen.some((k) => !(cand.end <= k.start || cand.start >= k.end));
      if (!overlaps) chosen.push(cand);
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

    if (pos < len) {
      meaningStrip.appendChild(document.createTextNode(transcript.slice(pos)));
    }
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
      if (val !== undefined && val !== null && String(val).trim() !== "") {
        entries.push([key, String(val).trim()]);
      }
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
    if (!resp || !resp.intent || resp.intent === "UNKNOWN") {
      return;
    }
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
    for (const k of Object.keys(slotMap)) {
      if (!keys.includes(k)) keys.push(k);
    }
    for (const k of missingList) {
      if (!keys.includes(k)) keys.push(k);
    }

    if (keys.length === 0) {
      slotsSection.classList.add("is-hidden");
      renderIdReadback({}, false);
      return;
    }

    keys.forEach((key, idx) => {
      const rawVal = slotMap[key];
      const strVal = rawVal === undefined || rawVal === null ? "" : String(rawVal);
      state.editedSlots[key] = strVal;

      const isMissing = missingList.includes(key) && strVal === "";

      const chip = document.createElement("div");
      chip.className = isMissing ? "slot-chip is-missing" : "slot-chip";
      chip.style.animationDelay = `${Math.min(idx * 60, 240)}ms`;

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
        if (strVal && !options.includes(strVal)) {
          options.push(strVal);
        }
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
        if (key === "date") {
          control.placeholder = "YYYY-MM-DD";
        } else if (ID_SLOT_KEYS.has(key)) {
          control.placeholder = "Preserve leading zeros";
        } else {
          control.placeholder = `Enter ${key}`;
        }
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
    const formatMs = (v) =>
      typeof v === "number" && Number.isFinite(v) ? `${v.toFixed(1)} ms` : "—";

    const stopStr =
      typeof stopToRenderMs === "number" && Number.isFinite(stopToRenderMs)
        ? `${stopToRenderMs.toFixed(0)} ms`
        : "—";

    metricStopToRender.textContent = stopStr;
    metricServerTotal.textContent = formatMs(timings.total);

    const asrParts = [];
    if (typeof timings.asr === "number") asrParts.push(`ASR ${timings.asr.toFixed(1)} ms`);
    if (typeof timings.decode === "number") asrParts.push(`Dec ${timings.decode.toFixed(1)} ms`);
    metricAsrDecode.textContent = asrParts.length > 0 ? asrParts.join(" · ") : "—";
    metricNlu.textContent = formatMs(timings.nlu);

    const scores = (response && response.scores) || {};
    const top1Str =
      typeof scores.top1 === "number" && Number.isFinite(scores.top1)
        ? scores.top1.toFixed(3)
        : "—";
    const marginStr =
      typeof scores.margin === "number" && Number.isFinite(scores.margin)
        ? scores.margin.toFixed(3)
        : "—";
    // Never label scores.top1 as "confidence %"
    metricScores.textContent = `${top1Str} / ${marginStr}`;

    const models = (response && response.models) || {};
    const modelParts = [models.asr, models.intent].filter(Boolean);
    metricModels.textContent = modelParts.length > 0 ? modelParts.join(" · ") : "—";

    const summaryParts = [];
    if (stopStr !== "—") summaryParts.push(`Browser ${stopStr}`);
    if (typeof timings.total === "number") summaryParts.push(`Server ${timings.total.toFixed(0)} ms`);
    latencySummary.textContent =
      summaryParts.length > 0 ? summaryParts.join(" · ") : "Timings recorded";
  }

  function renderPredictResponse(response, startPerf) {
    const status = response.status || "error";

    if (status === "error") {
      const errCode = response.error && response.error.code ? response.error.code : "ERROR";
      const errMsg =
        response.error && response.error.message
          ? response.error.message
          : "The backend returned an error.";
      renderTechnicalDetails(response, performance.now() - startPerf);

      if (state.lastValidResponse) {
        setCardState(state.lastValidResponse.status || "ready");
        setErrorBanner(
          `${errCode}: ${errMsg} (Showing last valid result below.)`,
          true
        );
        return;
      }

      setErrorBanner(`${errCode}: ${errMsg}`, true);
      setCardState("error", `${errCode}: ${errMsg}`);
      intentBadge.classList.add("is-hidden");
      clarifyPanel.classList.add("is-hidden");
      slotsSection.classList.add("is-hidden");
      idReadbackBox.classList.add("is-hidden");
      simulateBar.classList.add("is-hidden");
      receiptBox.classList.add("is-hidden");
      return;
    }

    setErrorBanner("");
    state.lastValidResponse = response;
    state.editedSlots = {};
    state.turnCount += 1;

    state.pendingContext = null;
    updateContextBanner();

    renderMeaningStrip(response.transcript, response.evidence);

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
      clarifyQuestionText.textContent =
        response.clarification_question || "Please provide the missing information.";
      clarifyPanel.classList.remove("is-hidden");
      simulateBar.classList.add("is-hidden");
    } else if (status === "confirm" || status === "ready") {
      clarifyPanel.classList.add("is-hidden");
      simulateBtn.textContent =
        status === "confirm" ? "Confirm (Simulated)" : "Run Simulated Lookup";
      simulateBar.classList.remove("is-hidden");
    } else {
      clarifyPanel.classList.add("is-hidden");
      simulateBar.classList.add("is-hidden");
    }

    setCardState(status);

    const stopToRenderMs = performance.now() - startPerf;
    renderTechnicalDetails(response, stopToRenderMs);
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

    const payload = {
      text: trimmed,
      language_pair: state.languagePair,
    };
    if (opts.referenceDate) {
      payload.reference_date = opts.referenceDate;
    }
    if (state.pendingContext) {
      payload.context = state.pendingContext;
    }

    try {
      const res = await fetch("/api/predict-text", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify(payload),
        signal: controller.signal,
      });

      if (!res.ok) {
        let detail = `HTTP ${res.status}`;
        try {
          detail = extractErrorDetail(await res.json(), detail);
        } catch (_) {
          // ignore parse failure
        }
        throw new Error(detail);
      }

      const data = await res.json();
      renderPredictResponse(data, startPerf);
    } catch (err) {
      if (err && err.name === "AbortError") {
        setCardState(
          state.lastValidResponse ? state.lastValidResponse.status : "idle",
          "Request cancelled."
        );
        return;
      }
      const msg = err && err.message ? err.message : "Network error during text prediction.";
      setErrorBanner(`Request failed: ${msg}`, true);
      if (state.lastValidResponse) {
        setCardState(state.lastValidResponse.status || "ready");
      } else {
        setCardState("error", msg);
      }
    } finally {
      if (state.activeController === controller) {
        state.activeController = null;
      }
      setInFlight(false);
    }
  }

  async function submitAudioPrediction(blobOrFile, inputType, stopPerfOverride) {
    if (!blobOrFile || state.inFlight) return;

    if (blobOrFile.size > MAX_UPLOAD_BYTES) {
      setErrorBanner("INVALID_AUDIO: Audio file exceeds the 5 MB limit.", false);
      if (!state.lastValidResponse) {
        setCardState("error", "Selected file is larger than 5 MB.");
      }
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
    if (state.pendingContext) {
      formData.append("context", JSON.stringify(state.pendingContext));
    }

    try {
      const res = await fetch("/api/predict", {
        method: "POST",
        body: formData,
        signal: controller.signal,
      });

      if (!res.ok) {
        let detail = `HTTP ${res.status}`;
        try {
          detail = extractErrorDetail(await res.json(), detail);
        } catch (_) {
          // ignore parse failure
        }
        throw new Error(detail);
      }

      const data = await res.json();
      renderPredictResponse(data, startPerf);
    } catch (err) {
      if (err && err.name === "AbortError") {
        setCardState(
          state.lastValidResponse ? state.lastValidResponse.status : "idle",
          "Audio request cancelled."
        );
        return;
      }
      const msg = err && err.message ? err.message : "Network error during audio prediction.";
      setErrorBanner(`Audio request failed: ${msg}`, true);
      if (state.lastValidResponse) {
        setCardState(state.lastValidResponse.status || "ready");
      } else {
        setCardState("error", msg);
      }
    } finally {
      if (state.activeController === controller) {
        state.activeController = null;
      }
      setInFlight(false);
    }
  }

  async function submitSimulation() {
    if (state.inFlight || state.isRecording || !state.lastValidResponse || !state.lastValidResponse.intent) {
      return;
    }

    const controller = new AbortController();
    state.activeController = controller;
    setErrorBanner("");
    setInFlight(true);

    const cleanedSlots = {};
    for (const [k, v] of Object.entries(state.editedSlots)) {
      if (v !== undefined && v !== null && String(v).trim() !== "") {
        cleanedSlots[k] = String(v).trim();
      }
    }

    const payload = {
      intent: state.lastValidResponse.intent,
      slots: cleanedSlots,
      confirmed: true,
      language_pair: state.languagePair,
    };

    try {
      const res = await fetch("/api/simulate", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify(payload),
        signal: controller.signal,
      });

      if (!res.ok) {
        let detail = `HTTP ${res.status}`;
        try {
          detail = extractErrorDetail(await res.json(), detail);
        } catch (_) {
          // ignore
        }
        throw new Error(detail);
      }

      const data = await res.json();
      receiptId.textContent = `Receipt: ${data.receipt_id || "SIM-0000"}`;
      receiptSummary.textContent = data.summary || "Simulated action completed.";
      receiptDisclaimer.textContent =
        data.disclaimer ||
        "SIMULATED — Fictional public service action. No real payment or government API call occurred.";

      receiptBox.classList.remove("is-entering");
      receiptBox.classList.remove("is-hidden");
      void receiptBox.offsetWidth; // trigger fresh completion animation
      receiptBox.classList.add("is-entering");
    } catch (err) {
      if (err && err.name === "AbortError") {
        return;
      }
      const msg = err && err.message ? err.message : "Simulation request failed.";
      setErrorBanner(`Simulation failed: ${msg}`, false);
    } finally {
      if (state.activeController === controller) {
        state.activeController = null;
      }
      setInFlight(false);
    }
  }

  async function fetchHealth() {
    try {
      const res = await fetch("/api/health");
      if (!res.ok) throw new Error(`HTTP ${res.status}`);
      const data = await res.json();

      healthPill.classList.remove("is-checking", "is-ok", "is-degraded", "is-offline");
      if (data.status === "ok" && data.ready) {
        healthPill.classList.add("is-ok");
        healthText.textContent = `Ready (${data.asr_backend || "ASR"} · ${data.device || "cpu"})`;
      } else {
        healthPill.classList.add("is-degraded");
        healthText.textContent = `Degraded (${data.asr_backend || "ASR"} · not ready)`;
      }
    } catch (_) {
      healthPill.classList.remove("is-checking", "is-ok", "is-degraded");
      healthPill.classList.add("is-offline");
      healthText.textContent = "Backend offline";
    }
  }

  function updateSelectedExampleHighlight() {
    for (const btn of examplesGrid.querySelectorAll(".example-btn")) {
      btn.classList.toggle("is-selected", btn.dataset.exampleId === state.selectedExampleId);
    }
  }

  function renderExamples() {
    examplesGrid.replaceChildren();
    const filtered =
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
      const isRecorded = Boolean(item.audio) || item.input_type === "audio";

      const btn = document.createElement("button");
      btn.type = "button";
      btn.className = "example-btn";
      btn.dataset.exampleId = item.id || text;
      btn.disabled = state.inFlight || state.isRecording;

      const meta = document.createElement("div");
      meta.className = "example-meta";

      const badge = document.createElement("span");
      badge.className = "example-badge";
      badge.textContent = isRecorded ? "Recorded example" : "Text example";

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
    examplesGrid.replaceChildren();
    const loading = document.createElement("p");
    loading.className = "examples-empty";
    loading.textContent = "Loading examples from backend…";
    examplesGrid.appendChild(loading);

    try {
      const res = await fetch("/api/examples");
      if (!res.ok) throw new Error(`HTTP ${res.status}`);
      const data = await res.json();
      state.examples = Array.isArray(data)
        ? data
        : Array.isArray(data.examples)
          ? data.examples
          : [];
      renderExamples();
    } catch (_) {
      examplesGrid.replaceChildren();
      const errEl = document.createElement("p");
      errEl.className = "examples-empty";
      errEl.textContent = "Could not load /api/examples from backend.";
      examplesGrid.appendChild(errEl);
    }
  }

  function setLanguagePair(lang) {
    if (lang !== "hi-en" && lang !== "te-en") return;
    state.languagePair = lang;
    for (const btn of langButtons) {
      const active = btn.dataset.lang === lang;
      btn.classList.toggle("is-active", active);
      btn.setAttribute("aria-pressed", active ? "true" : "false");
    }
    textInput.placeholder = LANG_PLACEHOLDERS[lang] || LANG_PLACEHOLDERS["hi-en"];
  }

  // Initialize Recorder
  const recorder = new window.BhashaRecorder.VoiceRecorder({
    onTick(formatted, elapsedSec, progress) {
      timerDisplay.textContent = formatted;
      timerDisplay.classList.toggle("is-warning", elapsedSec >= 16);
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
      submitAudioPrediction(blob, "microphone", stopPerf);
    },
    onCancel() {
      timerDisplay.textContent = window.BhashaRecorder.formatTimer(0);
      setCardState(
        state.lastValidResponse ? state.lastValidResponse.status : "idle",
        "Recording discarded."
      );
    },
    onError(err) {
      timerDisplay.textContent = window.BhashaRecorder.formatTimer(0);
      const code = err && err.code ? String(err.code) : "";
      if (code === "NO_DEVICE") {
        micAlertTitle.textContent = "No microphone detected.";
      } else if (code === "DEVICE_BUSY") {
        micAlertTitle.textContent = "Microphone is busy in another app.";
      } else if (code === "UNSUPPORTED") {
        micAlertTitle.textContent = "Voice recording is not supported in this browser.";
      } else {
        micAlertTitle.textContent = "Microphone unavailable or permission denied.";
      }
      const msg = err && err.message ? err.message : "Microphone access denied or unavailable.";
      micAlertBody.textContent = msg;
      micAlert.classList.remove("is-hidden");
      setErrorBanner(`Microphone error: ${msg}`, false);
      setCardState(state.lastValidResponse ? state.lastValidResponse.status : "idle");
    },
  });

  // Event Listeners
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

  micBtn.addEventListener("click", () => {
    if (state.inFlight) return;
    if (state.isRecording) {
      recorder.stop();
    } else {
      recorder.start();
    }
  });

  stopBtn.addEventListener("click", () => {
    if (state.isRecording) {
      recorder.stop();
    }
  });

  cancelRecordBtn.addEventListener("click", () => {
    if (state.isRecording || recorder.isStarting) {
      recorder.cancel();
    }
  });

  cancelRequestBtn.addEventListener("click", () => {
    if (state.activeController) {
      state.activeController.abort();
    }
  });

  uploadBtn.addEventListener("click", () => {
    if (state.inFlight || state.isRecording) return;
    uploadInput.click();
  });

  uploadInput.addEventListener("change", () => {
    const file = uploadInput.files && uploadInput.files[0];
    uploadInput.value = "";
    if (!file) return;
    submitAudioPrediction(file, "upload", performance.now());
  });

  dismissMicAlertBtn.addEventListener("click", () => {
    micAlert.classList.add("is-hidden");
  });

  alertUploadBtn.addEventListener("click", () => {
    uploadInput.click();
  });

  alertTextBtn.addEventListener("click", () => {
    textInput.focus();
  });

  retryLastBtn.addEventListener("click", () => {
    if (!state.lastRequest || state.inFlight || state.isRecording) return;
    if (state.lastRequest.type === "text") {
      submitTextPrediction(state.lastRequest.text, {
        referenceDate: state.lastRequest.referenceDate,
      });
    } else if (state.lastRequest.type === "audio") {
      submitAudioPrediction(state.lastRequest.blob, state.lastRequest.inputType, performance.now());
    }
  });

  dismissErrorBtn.addEventListener("click", () => {
    setErrorBanner("");
  });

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

  simulateBtn.addEventListener("click", submitSimulation);
  cancelActionBtn.addEventListener("click", resetToIdle);

  copyJsonBtn.addEventListener("click", async () => {
    const text = rawJsonPre.textContent || "{}";
    try {
      await navigator.clipboard.writeText(text);
      copyJsonBtn.textContent = "Copied";
      window.setTimeout(() => {
        copyJsonBtn.textContent = "Copy JSON";
      }, 1500);
    } catch (_) {
      copyJsonBtn.textContent = "Copy failed";
      window.setTimeout(() => {
        copyJsonBtn.textContent = "Copy JSON";
      }, 1500);
    }
  });

  reloadExamplesBtn.addEventListener("click", fetchExamples);

  // Initial Boot
  setLanguagePair("hi-en");
  setCardState("idle");
  fetchHealth();
  fetchExamples();
})();
