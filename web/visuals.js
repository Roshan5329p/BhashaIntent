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
  let waveformRaf = null;
  let activeAnalyser = null;
  let freqData = null;

  let targetGlowX = -9999;
  let targetGlowY = -9999;
  let currentGlowX = -9999;
  let currentGlowY = -9999;
  let glowDirty = false;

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

  function initParticles() {
    const width = window.innerWidth;
    const height = window.innerHeight;
    particles = Array.from({ length: PARTICLE_COUNT }, (_, idx) => ({
      x: Math.random() * width,
      y: Math.random() * height,
      vx: (Math.random() - 0.5) * 0.28,
      vy: (Math.random() - 0.5) * 0.28,
      radius: 1.1 + Math.random() * 1.6,
      alpha: 0.14 + Math.random() * 0.22,
      color: idx % 3 === 0 ? "45, 212, 191" : "169, 177, 214",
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

    currentGlowX += (targetGlowX - currentGlowX) * 0.16;
    currentGlowY += (targetGlowY - currentGlowY) * 0.16;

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

  function drawWaveformRing(levelData, isActive) {
    if (!waveformCanvas) return;
    const ctx = waveformCanvas.getContext("2d");
    if (!ctx) return;

    const size = waveformCanvas.width;
    const cx = size / 2;
    const cy = size / 2;
    const baseRadius = size * 0.34;
    const bars = 64;

    ctx.clearRect(0, 0, size, size);

    // Subtle outer guide ring
    ctx.beginPath();
    ctx.arc(cx, cy, baseRadius, 0, Math.PI * 2);
    ctx.strokeStyle = isActive ? "rgba(45, 212, 191, 0.45)" : "rgba(169, 177, 214, 0.2)";
    ctx.lineWidth = 2;
    ctx.stroke();

    if (!levelData || !isActive) {
      return;
    }

    const step = Math.max(1, Math.floor(levelData.length / bars));
    for (let i = 0; i < bars; i += 1) {
      const angle = (i / bars) * Math.PI * 2 - Math.PI / 2;
      const sample = levelData[(i * step) % levelData.length] || 0;
      const normalized = sample / 255;
      const barLen = 4 + normalized * (size * 0.13);

      const x1 = cx + Math.cos(angle) * (baseRadius + 4);
      const y1 = cy + Math.sin(angle) * (baseRadius + 4);
      const x2 = cx + Math.cos(angle) * (baseRadius + 4 + barLen);
      const y2 = cy + Math.sin(angle) * (baseRadius + 4 + barLen);

      ctx.beginPath();
      ctx.moveTo(x1, y1);
      ctx.lineTo(x2, y2);
      ctx.strokeStyle = normalized > 0.55 ? "#5EE6A8" : "#2DD4BF";
      ctx.lineWidth = 3;
      ctx.lineCap = "round";
      ctx.stroke();
    }
  }

  function stepWaveform() {
    if (document.hidden || !activeAnalyser) {
      waveformRaf = null;
      return;
    }
    if (!isMotionAllowed()) {
      drawWaveformRing(null, true);
      waveformRaf = null;
      return;
    }

    activeAnalyser.getByteFrequencyData(freqData);
    drawWaveformRing(freqData, true);
    waveformRaf = window.requestAnimationFrame(stepWaveform);
  }

  function startWaveform(analyser) {
    activeAnalyser = analyser || null;
    if (activeAnalyser) {
      freqData = new Uint8Array(activeAnalyser.frequencyBinCount);
    } else {
      freqData = null;
    }
    if (waveformRaf !== null) {
      window.cancelAnimationFrame(waveformRaf);
      waveformRaf = null;
    }
    if (!activeAnalyser) {
      drawWaveformRing(null, true);
      return;
    }
    if (!document.hidden) {
      waveformRaf = window.requestAnimationFrame(stepWaveform);
    }
  }

  function stopWaveform() {
    activeAnalyser = null;
    freqData = null;
    if (waveformRaf !== null) {
      window.cancelAnimationFrame(waveformRaf);
      waveformRaf = null;
    }
    drawWaveformRing(null, false);
  }

  function handleVisibilityChange() {
    if (document.hidden) {
      stopAmbient();
      if (glowRaf !== null) {
        window.cancelAnimationFrame(glowRaf);
        glowRaf = null;
      }
      if (waveformRaf !== null) {
        window.cancelAnimationFrame(waveformRaf);
        waveformRaf = null;
      }
    } else {
      startAmbient();
      if (activeAnalyser && waveformRaf === null) {
        waveformRaf = window.requestAnimationFrame(stepWaveform);
      }
    }
  }

  function handleMotionPreferenceChange() {
    if (isMotionAllowed()) {
      startAmbient();
      if (activeAnalyser && waveformRaf === null && !document.hidden) {
        waveformRaf = window.requestAnimationFrame(stepWaveform);
      }
    } else {
      stopAmbient();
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
  });
  window.addEventListener("pointermove", handlePointerMove, { passive: true });
  document.addEventListener("visibilitychange", handleVisibilityChange);
  reducedMotionQuery.addEventListener("change", handleMotionPreferenceChange);

  resizeAmbientCanvas();
  initParticles();
  drawWaveformRing(null, false);
  startAmbient();

  window.BhashaVisuals = {
    startWaveform,
    stopWaveform,
    drawWaveformIdle: () => drawWaveformRing(null, false),
  };
})();
