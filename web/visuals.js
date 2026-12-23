(() => {
  "use strict";

  const reducedMotionQuery = window.matchMedia("(prefers-reduced-motion: reduce)");
  const coarsePointerQuery = window.matchMedia("(pointer: coarse)");

  const ambientCanvas = document.getElementById("ambientCanvas");
  const pointerGlow = document.getElementById("pointerGlow");
  const waveformCanvas = document.getElementById("waveformCanvas");

  const PARTICLE_COUNT = 36; // <= 50 particles
  let particles = [];
  let ambientRaf = null;
  let glowRaf = null;
  let ringRaf = null;

  let activeAnalyser = null;
  let freqData = null;
  let ringMode = "idle";
  let ringProgress = 0;
  let phase = 0;
  let lastRingFrameMs = 0;

  let targetGlowX = -9999;
  let targetGlowY = -9999;
  let currentGlowX = -9999;
  let currentGlowY = -9999;
  let glowDirty = false;

  const MODE_COLORS = {
    idle: { rgb: "45, 212, 191", hex: "#2DD4BF", secondary: "#5EE6A8" },
    listening: { rgb: "45, 212, 191", hex: "#2DD4BF", secondary: "#5EE6A8" },
    processing: { rgb: "245, 177, 76", hex: "#F5B14C", secondary: "#2DD4BF" },
    ready: { rgb: "94, 230, 168", hex: "#5EE6A8", secondary: "#2DD4BF" },
    confirm: { rgb: "45, 212, 191", hex: "#2DD4BF", secondary: "#5EE6A8" },
    clarify: { rgb: "245, 177, 76", hex: "#F5B14C", secondary: "#FFD08A" },
    unknown: { rgb: "169, 177, 214", hex: "#A9B1D6", secondary: "#6E79A8" },
    error: { rgb: "255, 122, 112", hex: "#FF7A70", secondary: "#F5B14C" },
  };

  function isMotionAllowed() {
    return !reducedMotionQuery.matches;
  }

  function resizeAmbientCanvas() {
    if (!ambientCanvas) return;
    const dpr = Math.min(window.devicePixelRatio || 1, 2);
    const width = window.innerWidth;
    const height = window.innerHeight;
    ambientCanvas.width = Math.floor(width * dpr);
    ambientCanvas.height = Math.floor(height * dpr);
    const ctx = ambientCanvas.getContext("2d");
    if (ctx) {
      ctx.setTransform(dpr, 0, 0, dpr, 0, 0);
    }
  }

  function resizeWaveformCanvas() {
    if (!waveformCanvas) return { size: 280, ctx: null };
    const rect = waveformCanvas.getBoundingClientRect();
    const cssSize = Math.max(200, Math.round(rect.width || 280));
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

  function initParticles() {
    const width = window.innerWidth;
    const height = window.innerHeight;
    particles = Array.from({ length: PARTICLE_COUNT }, (_, idx) => ({
      x: Math.random() * width,
      y: Math.random() * height,
      vx: (Math.random() - 0.5) * 0.24,
      vy: (Math.random() - 0.5) * 0.24,
      radius: 1 + Math.random() * 1.6,
      alpha: 0.12 + Math.random() * 0.22,
      color: idx % 4 === 0 ? "45, 212, 191" : idx % 7 === 0 ? "245, 177, 76" : "169, 177, 214",
    }));
  }

  function stepAmbient() {
    if (document.hidden || !isMotionAllowed() || !ambientCanvas) {
      ambientRaf = null;
      return;
    }

    const ctx = ambientCanvas.getContext("2d");
    if (!ctx) return;

    const width = window.innerWidth;
    const height = window.innerHeight;
    ctx.clearRect(0, 0, width, height);

    for (let i = 0; i < particles.length; i += 1) {
      const p = particles[i];
      p.x += p.vx;
      p.y += p.vy;

      if (p.x < -8) p.x = width + 8;
      if (p.x > width + 8) p.x = -8;
      if (p.y < -8) p.y = height + 8;
      if (p.y > height + 8) p.y = -8;

      ctx.beginPath();
      ctx.arc(p.x, p.y, p.radius, 0, Math.PI * 2);
      ctx.fillStyle = `rgba(${p.color}, ${p.alpha})`;
      ctx.fill();
    }

    ambientRaf = window.requestAnimationFrame(stepAmbient);
  }

  function startAmbient() {
    if (!ambientCanvas || !isMotionAllowed() || document.hidden) return;
    if (ambientRaf !== null) return;
    if (particles.length === 0) {
      resizeAmbientCanvas();
      initParticles();
    }
    ambientRaf = window.requestAnimationFrame(stepAmbient);
  }

  function stopAmbient() {
    if (ambientRaf !== null) {
      window.cancelAnimationFrame(ambientRaf);
      ambientRaf = null;
    }
    if (ambientCanvas) {
      const ctx = ambientCanvas.getContext("2d");
      if (ctx) {
        ctx.clearRect(0, 0, window.innerWidth, window.innerHeight);
      }
    }
  }

  function stepGlow() {
    if (document.hidden || !isMotionAllowed() || coarsePointerQuery.matches || !pointerGlow) {
      glowRaf = null;
      return;
    }

    currentGlowX += (targetGlowX - currentGlowX) * 0.14;
    currentGlowY += (targetGlowY - currentGlowY) * 0.14;

    pointerGlow.style.transform = `translate3d(${currentGlowX - 220}px, ${currentGlowY - 220}px, 0)`;

    const settled =
      Math.abs(targetGlowX - currentGlowX) < 0.4 &&
      Math.abs(targetGlowY - currentGlowY) < 0.4;

    if (settled && !glowDirty) {
      glowRaf = null;
      return;
    }

    glowDirty = false;
    glowRaf = window.requestAnimationFrame(stepGlow);
  }

  function handlePointerMove(event) {
    if (document.hidden || !isMotionAllowed() || coarsePointerQuery.matches || !pointerGlow) {
      return;
    }
    targetGlowX = event.clientX;
    targetGlowY = event.clientY;
    if (currentGlowX < -1000) {
      currentGlowX = targetGlowX;
      currentGlowY = targetGlowY;
    }
    glowDirty = true;
    if (glowRaf === null) {
      glowRaf = window.requestAnimationFrame(stepGlow);
    }
  }

  function drawRingFrame(levelData) {
    const { size, ctx } = resizeWaveformCanvas();
    if (!ctx) return;

    const cx = size / 2;
    const cy = size / 2;
    const innerR = size * 0.305;
    const trackR = size * 0.345;
    const barBaseR = size * 0.375;
    const maxBarLen = size * 0.105;
    const palette = MODE_COLORS[ringMode] || MODE_COLORS.idle;
    const animate = isMotionAllowed();

    ctx.clearRect(0, 0, size, size);

    // Subtle concentric guide ring
    ctx.beginPath();
    ctx.arc(cx, cy, trackR, 0, Math.PI * 2);
    ctx.strokeStyle =
      ringMode === "listening"
        ? "rgba(45, 212, 191, 0.22)"
        : `rgba(${palette.rgb}, 0.18)`;
    ctx.lineWidth = ringMode === "listening" ? 4 : 1.75;
    ctx.stroke();

    if (ringMode === "listening") {
      // 20-second clockwise progress arc
      const progress = Math.max(0, Math.min(1, ringProgress));
      const startAngle = -Math.PI / 2;
      const endAngle = startAngle + progress * Math.PI * 2;
      const isFinalSeconds = progress >= 0.8;

      if (progress > 0.002) {
        ctx.save();
        ctx.beginPath();
        ctx.arc(cx, cy, trackR, startAngle, endAngle);
        ctx.strokeStyle = isFinalSeconds ? "#F5B14C" : "#2DD4BF";
        ctx.lineWidth = 4.5;
        ctx.lineCap = "round";
        ctx.shadowColor = isFinalSeconds
          ? "rgba(245, 177, 76, 0.55)"
          : "rgba(45, 212, 191, 0.55)";
        ctx.shadowBlur = animate ? 10 : 0;
        ctx.stroke();
        ctx.restore();
      }

      // Real audio-reactive radial waveform bars (64 bars)
      const bars = 64;
      const step = levelData ? Math.max(1, Math.floor(levelData.length / bars)) : 1;
      for (let i = 0; i < bars; i += 1) {
        const angle = (i / bars) * Math.PI * 2 - Math.PI / 2;
        const raw = levelData ? (levelData[(i * step) % levelData.length] || 0) / 255 : 0;
        const idleRipple = animate ? 0.06 + 0.04 * Math.sin(phase * 3 + i * 0.45) : 0.08;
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
            ? "#F5B14C"
            : normalized > 0.52
              ? "#5EE6A8"
              : "#2DD4BF";
        ctx.lineWidth = 2.6;
        ctx.lineCap = "round";
        ctx.stroke();
      }
      return;
    }

    if (ringMode === "processing") {
      const startAngle = animate ? phase * 3.1 : -Math.PI / 2;
      const arcSpan = Math.PI * 0.72;

      ctx.save();
      ctx.beginPath();
      ctx.arc(cx, cy, trackR, startAngle, startAngle + arcSpan);
      ctx.strokeStyle = "#F5B14C";
      ctx.lineWidth = 4;
      ctx.lineCap = "round";
      ctx.shadowColor = "rgba(245, 177, 76, 0.5)";
      ctx.shadowBlur = animate ? 12 : 0;
      ctx.stroke();

      ctx.beginPath();
      ctx.arc(cx, cy, trackR + 9, -startAngle * 0.75, -startAngle * 0.75 + Math.PI * 0.45);
      ctx.strokeStyle = "rgba(45, 212, 191, 0.72)";
      ctx.lineWidth = 2.5;
      ctx.lineCap = "round";
      ctx.stroke();
      ctx.restore();
      return;
    }

    // Idle / Result / Clarify / Confirm / Error soft breathing halo ring
    const breath = animate ? 0.5 + 0.5 * Math.sin(phase * 1.4) : 0.5;
    const haloRadius = innerR + 18 + breath * 10;
    const haloAlpha = ringMode === "idle" ? 0.14 + breath * 0.16 : 0.18 + breath * 0.18;

    const grad = ctx.createRadialGradient(cx, cy, innerR * 0.9, cx, cy, haloRadius + 24);
    grad.addColorStop(0, `rgba(${palette.rgb}, ${haloAlpha.toFixed(3)})`);
    grad.addColorStop(0.65, `rgba(${palette.rgb}, ${(haloAlpha * 0.35).toFixed(3)})`);
    grad.addColorStop(1, "rgba(11, 16, 38, 0)");

    ctx.beginPath();
    ctx.arc(cx, cy, haloRadius + 24, 0, Math.PI * 2);
    ctx.fillStyle = grad;
    ctx.fill();

    // Crisp outer accent arc
    ctx.beginPath();
    ctx.arc(cx, cy, trackR + (animate ? breath * 2.5 : 0), 0, Math.PI * 2);
    ctx.strokeStyle = `rgba(${palette.rgb}, ${(0.22 + breath * 0.2).toFixed(3)})`;
    ctx.lineWidth = ringMode === "clarify" || ringMode === "confirm" ? 2.5 : 1.5;
    ctx.stroke();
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

  function stopRingLoop() {
    if (ringRaf !== null) {
      window.cancelAnimationFrame(ringRaf);
      ringRaf = null;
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
      if (!isMotionAllowed()) {
        drawRingFrame(null);
      }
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

  function handleVisibilityChange() {
    if (document.hidden) {
      stopAmbient();
      stopRingLoop();
      if (glowRaf !== null) {
        window.cancelAnimationFrame(glowRaf);
        glowRaf = null;
      }
    } else {
      startAmbient();
      ensureRingLoop();
    }
  }

  function handleMotionPreferenceChange() {
    if (isMotionAllowed()) {
      startAmbient();
      ensureRingLoop();
    } else {
      stopAmbient();
      stopRingLoop();
      drawRingFrame(null);
      if (pointerGlow) {
        pointerGlow.style.transform = "translate3d(-9999px, -9999px, 0)";
      }
    }
  }

  window.addEventListener("resize", () => {
    resizeAmbientCanvas();
    if (particles.length === 0 && isMotionAllowed()) {
      initParticles();
    }
    drawRingFrame(null);
  });
  window.addEventListener("pointermove", handlePointerMove, { passive: true });
  document.addEventListener("visibilitychange", handleVisibilityChange);
  reducedMotionQuery.addEventListener("change", handleMotionPreferenceChange);

  resizeAmbientCanvas();
  initParticles();
  drawRingFrame(null);
  startAmbient();
  ensureRingLoop();

  window.BhashaVisuals = {
    setMode,
    setProgress,
    startWaveform,
    stopWaveform,
    drawWaveformIdle: () => setMode("idle"),
  };
})();
