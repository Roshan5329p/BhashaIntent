(() => {
  "use strict";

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
      icon: "idle",
    },
    listening: {
      label: "Listening…",
      description: "Speak naturally in Hindi-English or Telugu-English (max 20 seconds).",
      icon: "listening",
    },
    processing: {
      label: "Processing…",
      description: "Running speech & NLU inference on the backend.",
      icon: "processing",
    },
    ready: {
      label: "Ready",
      description: "Intent and required details understood. You can edit slots or run the simulated lookup.",
      icon: "ready",
    },
    confirm: {
      label: "Confirm Action",
      description: "Verify the extracted details and IDs below before confirming this simulated action.",
      icon: "confirm",
    },
    clarify: {
      label: "Clarification Needed",
      description: "One or more required details are missing or ambiguous. Reply below or restart.",
      icon: "clarify",
    },
    unknown: {
      label: "Unsupported / Out of Scope",
      description: "This request could not be matched to a supported simulated public service.",
      icon: "unknown",
    },
    error: {
      label: "Error",
      description: "Inference could not be completed. See details below.",
      icon: "error",
    },
  };

  // DOM Elements
  const langButtons = Array.from(document.querySelectorAll(".seg-btn[data-lang]"));
  const healthPill = document.getElementById("healthPill");
  const healthText = document.getElementById("healthText");

  const timerDisplay = document.getElementById("timerDisplay");
  const micBtn = document.getElementById("micBtn");
  const micBtnLabel = document.getElementById("micBtnLabel");
  const stopBtn = document.getElementById("stopBtn");
  const uploadInput = document.getElementById("uploadInput");
  const micAlert = document.getElementById("micAlert");

  const clarifyContextBanner = document.getElementById("clarifyContextBanner");
  const clarifyContextDesc = document.getElementById("clarifyContextDesc");
  const cancelClarifyBtn = document.getElementById("cancelClarifyBtn");

  const textFallbackForm = document.getElementById("textFallbackForm");
  const textInput = document.getElementById("textInput");
  const textSubmitBtn = document.getElementById("textSubmitBtn");

  const errorBanner = document.getElementById("errorBanner");
  const errorBannerText = document.getElementById("errorBannerText");

  const meaningStrip = document.getElementById("meaningStrip");

  const resultCard = document.getElementById("resultCard");
  const stateIcon = document.getElementById("stateIcon");
  const stateLabel = document.getElementById("stateLabel");
  const intentBadge = document.getElementById("intentBadge");
  const stateDescription = document.getElementById("stateDescription");

  const clarifyPanel = document.getElementById("clarifyPanel");
  const clarifyQuestionText = document.getElementById("clarifyQuestionText");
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
    inFlight: false,
    isRecording: false,
    lastValidResponse: null,
    lastRawResponse: null,
    editedSlots: {},
    pendingContext: null,
    turnCount: 0,
  };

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
    const meta = STATE_META[stateName] || STATE_META.idle;
    resultCard.dataset.state = stateName;
    for (const key of Object.keys(STATE_META)) {
      resultCard.classList.remove(`state-${key}`);
    }
    resultCard.classList.add(`state-${stateName}`);

    stateIcon.replaceChildren(createSvgIcon(meta.icon));
    stateLabel.textContent = meta.label;
    stateDescription.textContent = customDescription || meta.description;
  }

  function setErrorBanner(message) {
    if (!message) {
      errorBanner.classList.add("is-hidden");
      errorBannerText.textContent = "";
      return;
    }
    errorBannerText.textContent = message;
    errorBanner.classList.remove("is-hidden");
  }

  function setInFlight(busy) {
    state.inFlight = busy;
    micBtn.disabled = busy;
    uploadInput.disabled = busy;
    textSubmitBtn.disabled = busy;
    simulateBtn.disabled = busy;
    reloadExamplesBtn.disabled = busy;

    const exBtns = examplesGrid.querySelectorAll(".example-btn");
    for (const btn of exBtns) {
      btn.disabled = busy;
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

  function resetToIdle() {
    state.pendingContext = null;
    state.lastValidResponse = null;
    state.editedSlots = {};
    state.turnCount = 0;
    updateContextBanner();
    setErrorBanner("");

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

    setCardState("idle");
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

    // Normalize, clamp, and sort spans by start ascending
    const sorted = rawItems
      .map((item) => ({
        type: String(item.type || ""),
        start: Math.max(0, Math.min(len, Number(item.start) || 0)),
        end: Math.max(0, Math.min(len, Number(item.end) || 0)),
      }))
      .filter((item) => item.end > item.start)
      .sort((a, b) => a.start - b.start || b.end - a.end);

    // Filter out overlapping spans cleanly
    const nonOverlapping = [];
    let cursor = 0;
    for (const span of sorted) {
      if (span.start < cursor) {
        continue;
      }
      nonOverlapping.push(span);
      cursor = span.end;
    }

    let pos = 0;
    for (const span of nonOverlapping) {
      if (span.start > pos) {
        meaningStrip.appendChild(document.createTextNode(transcript.slice(pos, span.start)));
      }

      const sliceText = transcript.slice(span.start, span.end);

      if (span.type === "negated_action") {
        const wrap = document.createElement("span");
        wrap.className = "ev-negated-wrap";

        const struck = document.createElement("span");
        struck.className = "ev-negated-text";
        struck.textContent = sliceText;

        const tag = document.createElement("span");
        tag.className = "ev-negated-tag";
        tag.textContent = "not requested";

        wrap.appendChild(struck);
        wrap.appendChild(tag);
        meaningStrip.appendChild(wrap);
      } else if (span.type === "action") {
        const el = document.createElement("span");
        el.className = "ev-action";
        el.textContent = sliceText;
        meaningStrip.appendChild(el);
      } else if (SLOT_EVIDENCE_TYPES.has(span.type)) {
        const el = document.createElement("span");
        el.className = "ev-slot";
        el.title = span.type;
        el.textContent = sliceText;
        meaningStrip.appendChild(el);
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
        entries.push([key, String(val)]);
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

      const digits = document.createElement("span");
      digits.className = "id-readback-digits";
      digits.textContent = val.split("").join(" ");

      row.appendChild(name);
      row.appendChild(digits);
      idReadbackList.appendChild(row);
    }

    idReadbackBox.classList.remove("is-hidden");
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

    for (const key of keys) {
      const rawVal = slotMap[key];
      const strVal = rawVal === undefined || rawVal === null ? "" : String(rawVal);
      state.editedSlots[key] = strVal;

      const isMissing = missingList.includes(key) && strVal === "";

      const chip = document.createElement("div");
      chip.className = isMissing ? "slot-chip is-missing" : "slot-chip";

      const labelRow = document.createElement("div");
      labelRow.className = "slot-label-row";

      const label = document.createElement("label");
      label.className = "slot-key";
      const inputId = `slot-input-${key}`;
      label.setAttribute("for", inputId);
      label.textContent = key;
      labelRow.appendChild(label);

      if (isMissing) {
        const tag = document.createElement("span");
        tag.className = "slot-missing-tag";
        tag.textContent = "missing";
        labelRow.appendChild(tag);
      }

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

      control.addEventListener("input", () => {
        // Always keep IDs and all slot edits as string values
        state.editedSlots[key] = control.value;
        if (control.value.trim() !== "") {
          chip.classList.remove("is-missing");
        }
        if (currentStatus === "confirm") {
          renderIdReadback(state.editedSlots, true);
        }
      });

      control.addEventListener("change", () => {
        state.editedSlots[key] = control.value;
        if (currentStatus === "confirm") {
          renderIdReadback(state.editedSlots, true);
        }
      });

      chip.appendChild(control);
      slotsGrid.appendChild(chip);
    }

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
        setErrorBanner(`${errCode}: ${errMsg} (Showing last valid result below.)`);
        return;
      }

      setErrorBanner(`${errCode}: ${errMsg}`);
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

    // Clear clarification banner once a new non-error turn finishes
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

    // Measure stop-to-render right after DOM updates
    const stopToRenderMs = performance.now() - startPerf;
    renderTechnicalDetails(response, stopToRenderMs);
  }

  async function submitTextPrediction(text) {
    const trimmed = String(text || "").trim();
    if (!trimmed || state.inFlight) return;

    const startPerf = performance.now();
    setErrorBanner("");
    setInFlight(true);
    setCardState("processing", "Analyzing text input…");

    const payload = {
      text: trimmed,
      language_pair: state.languagePair,
    };
    if (state.pendingContext) {
      payload.context = state.pendingContext;
    }

    try {
      const res = await fetch("/api/predict-text", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify(payload),
      });

      if (!res.ok) {
        let detail = `HTTP ${res.status}`;
        try {
          const errBody = await res.json();
          if (errBody && errBody.detail) detail = String(errBody.detail);
        } catch (_) {
          // ignore parse failure
        }
        throw new Error(detail);
      }

      const data = await res.json();
      renderPredictResponse(data, startPerf);
    } catch (err) {
      const msg = err && err.message ? err.message : "Network error during text prediction.";
      setErrorBanner(`Request failed: ${msg}`);
      if (state.lastValidResponse) {
        setCardState(state.lastValidResponse.status || "ready");
      } else {
        setCardState("error", msg);
      }
    } finally {
      setInFlight(false);
    }
  }

  async function submitAudioPrediction(blobOrFile, inputType, stopPerfOverride) {
    if (!blobOrFile || state.inFlight) return;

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
      });

      if (!res.ok) {
        let detail = `HTTP ${res.status}`;
        try {
          const errBody = await res.json();
          if (errBody && errBody.detail) detail = String(errBody.detail);
        } catch (_) {
          // ignore parse failure
        }
        throw new Error(detail);
      }

      const data = await res.json();
      renderPredictResponse(data, startPerf);
    } catch (err) {
      const msg = err && err.message ? err.message : "Network error during audio prediction.";
      setErrorBanner(`Audio request failed: ${msg}`);
      if (state.lastValidResponse) {
        setCardState(state.lastValidResponse.status || "ready");
      } else {
        setCardState("error", msg);
      }
    } finally {
      setInFlight(false);
    }
  }

  async function submitSimulation() {
    if (state.inFlight || !state.lastValidResponse || !state.lastValidResponse.intent) return;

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
      });

      if (!res.ok) {
        let detail = `HTTP ${res.status}`;
        try {
          const errBody = await res.json();
          if (errBody && errBody.detail) detail = String(errBody.detail);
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
      receiptBox.classList.remove("is-hidden");
    } catch (err) {
      const msg = err && err.message ? err.message : "Simulation request failed.";
      setErrorBanner(`Simulation failed: ${msg}`);
    } finally {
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
      const list = Array.isArray(data) ? data : Array.isArray(data.examples) ? data.examples : [];

      examplesGrid.replaceChildren();
      if (list.length === 0) {
        const empty = document.createElement("p");
        empty.className = "examples-empty";
        empty.textContent = "No demo examples available from backend.";
        examplesGrid.appendChild(empty);
        return;
      }

      for (const item of list) {
        const text = item.text || item.transcript || "";
        if (!text) continue;

        const lang = item.language_pair === "te-en" ? "te-en" : "hi-en";
        const isRecorded = Boolean(item.audio) || item.input_type === "audio";

        const btn = document.createElement("button");
        btn.type = "button";
        btn.className = "example-btn";
        btn.disabled = state.inFlight;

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
          setLanguagePair(lang);
          textInput.value = text;
          submitTextPrediction(text);
        });

        examplesGrid.appendChild(btn);
      }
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
  }

  // Initialize Recorder
  const recorder = new window.BhashaRecorder.VoiceRecorder({
    onTick(formatted) {
      timerDisplay.textContent = formatted;
    },
    onStateChange(recording, analyser) {
      state.isRecording = recording;
      micBtn.classList.toggle("is-listening", recording);
      micBtn.setAttribute(
        "aria-label",
        recording ? "Stop voice recording" : "Start voice recording"
      );
      micBtnLabel.textContent = recording ? "Listening…" : "Tap to Speak";
      stopBtn.disabled = !recording;

      if (recording) {
        micAlert.classList.add("is-hidden");
        setCardState("listening");
        window.BhashaVisuals.startWaveform(analyser);
      } else {
        window.BhashaVisuals.stopWaveform();
      }
    },
    onComplete({ blob, stopPerf }) {
      timerDisplay.textContent = window.BhashaRecorder.formatTimer(0);
      if (!blob || blob.size === 0) {
        setErrorBanner("No audio captured. Please try speaking again or use Upload / Text.");
        setCardState(state.lastValidResponse ? state.lastValidResponse.status : "idle");
        return;
      }
      submitAudioPrediction(blob, "microphone", stopPerf);
    },
    onError(err) {
      timerDisplay.textContent = window.BhashaRecorder.formatTimer(0);
      micAlert.classList.remove("is-hidden");
      const msg = err && err.message ? err.message : "Microphone access denied or unavailable.";
      setErrorBanner(`Microphone error: ${msg}`);
      if (!state.lastValidResponse) {
        setCardState("idle");
      }
    },
  });

  // Event Listeners
  for (const btn of langButtons) {
    btn.addEventListener("click", () => {
      setLanguagePair(btn.dataset.lang);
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

  uploadInput.addEventListener("change", () => {
    const file = uploadInput.files && uploadInput.files[0];
    uploadInput.value = "";
    if (!file) return;
    submitAudioPrediction(file, "upload", performance.now());
  });

  textFallbackForm.addEventListener("submit", (event) => {
    event.preventDefault();
    submitTextPrediction(textInput.value);
  });

  replyClarifyBtn.addEventListener("click", () => {
    if (!state.lastValidResponse) return;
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
  setCardState("idle");
  fetchHealth();
  fetchExamples();
})();
