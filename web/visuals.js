(() => {
  "use strict";

  const reducedMotionQuery = window.matchMedia("(prefers-reduced-motion: reduce)");
  const waveformCanvas = document.getElementById("waveformCanvas");

  let ringRaf = null;
  let activeAnalyser = null;
  let freqData = null;
  let ringMode = "idle";
  let ringProgress = 0;
  let phase = 0;
  let lastRingFrameMs = 0;

  // Palette tuned to the Figma Gemini Neon light-studio aesthetic
  const MODE_COLORS = {
    idle: { rgb: "132, 204, 22", hex: "#84CC16", secondary: "#22C55E" },
    listening: { rgb: "22, 163, 74", hex: "#16A34A", secondary: "#84CC16" },
    processing: { rgb: "249, 115, 22", hex: "#F97316", secondary: "#0D9488" },
    ready: { rgb: "22, 163, 74", hex: "#16A34A", secondary: "#84CC16" },
    confirm: { rgb: "132, 204, 22", hex: "#65A30D", secondary: "#16A34A" },
    clarify: { rgb: "245, 158, 11", hex: "#F59E0B", secondary: "#FACC15" },
    unknown: { rgb: "100, 116, 139", hex: "#64748B", secondary: "#94A3B8" },
    error: { rgb: "239, 68, 68", hex: "#EF4444", secondary: "#F97316" },
  };

  function isMotionAllowed() {
    return !reducedMotionQuery.matches;
  }

  function resizeWaveformCanvas() {
    if (!waveformCanvas) return { size: 248, ctx: null };
    const rect = waveformCanvas.getBoundingClientRect();
    const cssSize = Math.max(180, Math.round(rect.width || 248));
    const dpr = Math.min(window.devicePixelRatio || 1, 2);
    const targetPx = Math.floor(cssSize * dpr);
    if (waveformCanvas.width !== targetPx || waveformCanvas.height !== targetPx) {
      waveformCanvas.width = targetPx;
      waveformCanvas.height = targetPx;
    }
    const ctx = waveformCanvas.getContext("2d");
    if (ctx) {
      ctx.setTransform(dpr, 0, 0, dpr, 0, 0);
    }
    return { size: cssSize, ctx };
  }

  function drawRingFrame(levelData) {
    const { size, ctx } = resizeWaveformCanvas();
    if (!ctx) return;

    const cx = size / 2;
    const cy = size / 2;
    const innerR = size * 0.28;
    const trackR = size * 0.34;
    const barBaseR = size * 0.365;
    const maxBarLen = size * 0.11;
    const palette = MODE_COLORS[ringMode] || MODE_COLORS.idle;
    const animate = isMotionAllowed();

    ctx.clearRect(0, 0, size, size);

    // Subtle concentric studio guide ring
    ctx.beginPath();
    ctx.arc(cx, cy, trackR, 0, Math.PI * 2);
    ctx.strokeStyle =
      ringMode === "listening"
        ? "rgba(22, 163, 74, 0.2)"
        : `rgba(${palette.rgb}, 0.22)`;
    ctx.lineWidth = ringMode === "listening" ? 4.5 : 1.75;
    ctx.stroke();

    if (ringMode === "listening") {
      // Clockwise 20-second progress arc
      const progress = Math.max(0, Math.min(1, ringProgress));
      const startAngle = -Math.PI / 2;
      const endAngle = startAngle + progress * Math.PI * 2;
      const isFinalSeconds = progress >= 0.8;

      if (progress > 0.002) {
        ctx.save();
        ctx.beginPath();
        ctx.arc(cx, cy, trackR, startAngle, endAngle);
        ctx.strokeStyle = isFinalSeconds ? "#F97316" : "#84CC16";
        ctx.lineWidth = 4.5;
        ctx.lineCap = "round";
        ctx.stroke();
        ctx.restore();
      }

      // Real audio-reactive radial waveform bars
      const bars = 64;
      const step = levelData ? Math.max(1, Math.floor(levelData.length / bars)) : 1;
      for (let i = 0; i < bars; i += 1) {
        const angle = (i / bars) * Math.PI * 2 - Math.PI / 2;
        const raw = levelData ? (levelData[(i * step) % levelData.length] || 0) / 255 : 0;
        const idleRipple = animate ? 0.07 + 0.04 * Math.sin(phase * 3.1 + i * 0.45) : 0.08;
        const normalized = Math.max(raw, idleRipple);
        const barLen = 3 + normalized * maxBarLen;

        const x1 = cx + Math.cos(angle) * barBaseR;
        const y1 = cy + Math.sin(angle) * barBaseR;
        const x2 = cx + Math.cos(angle) * (barBaseR + barLen);
        const y2 = cy + Math.sin(angle) * (barBaseR + barLen);

        ctx.beginPath();
        ctx.moveTo(x1, y1);
        ctx.lineTo(x2, y2);
        ctx.strokeStyle =
          isFinalSeconds && normalized > 0.45
            ? "#F97316"
            : normalized > 0.55
              ? "#FF5FA2"
              : "#16A34A";
        ctx.lineWidth = 2.5;
        ctx.lineCap = "round";
        ctx.stroke();
      }
      return;
    }

    if (ringMode === "processing") {
      const startAngle = animate ? phase * 3.2 : -Math.PI / 2;
      ctx.beginPath();
      ctx.arc(cx, cy, trackR, startAngle, startAngle + Math.PI * 0.72);
      ctx.strokeStyle = "#F97316";
      ctx.lineWidth = 4;
      ctx.lineCap = "round";
      ctx.stroke();

      ctx.beginPath();
      ctx.arc(cx, cy, trackR + 8, -startAngle * 0.8, -startAngle * 0.8 + Math.PI * 0.45);
      ctx.strokeStyle = "#0D9488";
      ctx.lineWidth = 2.5;
      ctx.lineCap = "round";
      ctx.stroke();
      return;
    }

    // Idle / Result / Clarify / Confirm / Error soft neon-lime halo
    const breath = animate ? 0.5 + 0.5 * Math.sin(phase * 1.5) : 0.5;
    const haloRadius = innerR + 18 + breath * 10;
    const grad = ctx.createRadialGradient(cx, cy, innerR * 0.7, cx, cy, haloRadius + 20);
    grad.addColorStop(0, `rgba(${palette.rgb}, ${(0.18 + breath * 0.16).toFixed(3)})`);
    grad.addColorStop(0.7, `rgba(${palette.rgb}, ${(0.06 + breath * 0.08).toFixed(3)})`);
    grad.addColorStop(1, "rgba(255, 255, 255, 0)");

    ctx.beginPath();
    ctx.arc(cx, cy, haloRadius + 20, 0, Math.PI * 2);
    ctx.fillStyle = grad;
    ctx.fill();

    // Subtle concentric dot accent ring
    ctx.beginPath();
    ctx.setLineDash([3, 7]);
    ctx.arc(cx, cy, trackR + (animate ? breath * 2.5 : 0), 0, Math.PI * 2);
    ctx.strokeStyle = `rgba(${palette.rgb}, ${(0.28 + breath * 0.22).toFixed(3)})`;
    ctx.lineWidth = 1.6;
    ctx.stroke();
    ctx.setLineDash([]);
  }

  function stepRing(nowMs) {
    if (document.hidden) {
      ringRaf = null;
      return;
    }
    const dt = lastRingFrameMs ? Math.min(0.05, (nowMs - lastRingFrameMs) / 1000) : 0.016;
    lastRingFrameMs = nowMs;
    phase += dt;

    if (ringMode === "listening" && activeAnalyser && freqData && isMotionAllowed()) {
      activeAnalyser.getByteFrequencyData(freqData);
      drawRingFrame(freqData);
    } else {
      drawRingFrame(null);
    }

    if (!isMotionAllowed() && ringMode !== "listening") {
      ringRaf = null;
      return;
    }
    ringRaf = window.requestAnimationFrame(stepRing);
  }

  function ensureRingLoop() {
    if (document.hidden) return;
    if (!isMotionAllowed() && ringMode !== "listening") {
      drawRingFrame(null);
      return;
    }
    if (ringRaf === null) {
      lastRingFrameMs = 0;
      ringRaf = window.requestAnimationFrame(stepRing);
    }
  }

  function setMode(mode, opts = {}) {
    ringMode = MODE_COLORS[mode] ? mode : "idle";
    if (typeof opts.progress === "number" && Number.isFinite(opts.progress)) {
      ringProgress = Math.max(0, Math.min(1, opts.progress));
    } else if (ringMode !== "listening") {
      ringProgress = 0;
    }
    drawRingFrame(null);
    ensureRingLoop();
  }

  function setProgress(progress) {
    if (typeof progress === "number" && Number.isFinite(progress)) {
      ringProgress = Math.max(0, Math.min(1, progress));
      if (!isMotionAllowed()) drawRingFrame(null);
    }
  }

  function startWaveform(analyser) {
    activeAnalyser = analyser || null;
    freqData = activeAnalyser ? new Uint8Array(activeAnalyser.frequencyBinCount) : null;
    ringMode = "listening";
    ringProgress = 0;
    ensureRingLoop();
  }

  function stopWaveform() {
    activeAnalyser = null;
    freqData = null;
    if (ringMode === "listening") {
      ringMode = "idle";
      ringProgress = 0;
    }
    drawRingFrame(null);
    ensureRingLoop();
  }

  window.addEventListener("resize", () => drawRingFrame(null));
  document.addEventListener("visibilitychange", () => {
    if (document.hidden) {
      if (ringRaf !== null) {
        window.cancelAnimationFrame(ringRaf);
        ringRaf = null;
      }
    } else {
      ensureRingLoop();
    }
  });
  reducedMotionQuery.addEventListener("change", () => {
    if (isMotionAllowed()) {
      ensureRingLoop();
    } else if (ringRaf !== null) {
      window.cancelAnimationFrame(ringRaf);
      ringRaf = null;
      drawRingFrame(null);
    }
  });

  drawRingFrame(null);
  ensureRingLoop();

  window.BhashaVisuals = {
    setMode,
    setProgress,
    startWaveform,
    stopWaveform,
    drawWaveformIdle: () => setMode("idle"),
  };
})();
