(() => {
  "use strict";

  const MAX_RECORDING_SECONDS = 20;

  function pickMimeType() {
    if (typeof MediaRecorder === "undefined" || typeof MediaRecorder.isTypeSupported !== "function") {
      return "";
    }
    const candidates = [
      "audio/webm;codecs=opus",
      "audio/webm",
      "audio/ogg;codecs=opus",
      "audio/ogg",
      "audio/mp4",
    ];
    for (const mime of candidates) {
      if (MediaRecorder.isTypeSupported(mime)) {
        return mime;
      }
    }
    return "";
  }

  function formatTimer(seconds) {
    const clamped = Math.max(0, Math.min(MAX_RECORDING_SECONDS, Math.floor(seconds)));
    const secs = String(clamped).padStart(2, "0");
    return `00:${secs} / 00:${String(MAX_RECORDING_SECONDS).padStart(2, "0")}`;
  }

  class VoiceRecorder {
    constructor({ onTick, onStateChange, onComplete, onError }) {
      this.onTick = onTick || (() => {});
      this.onStateChange = onStateChange || (() => {});
      this.onComplete = onComplete || (() => {});
      this.onError = onError || (() => {});

      this.stream = null;
      this.audioCtx = null;
      this.analyser = null;
      this.mediaRecorder = null;
      this.chunks = [];
      this.timerInterval = null;
      this.autoStopTimeout = null;
      this.startedAt = 0;
      this.stoppedAt = 0;
      this.isRecording = false;
    }

    static isSupported() {
      return Boolean(
        navigator.mediaDevices &&
          typeof navigator.mediaDevices.getUserMedia === "function" &&
          typeof window.MediaRecorder !== "undefined"
      );
    }

    async start() {
      if (this.isRecording) return;

      if (!VoiceRecorder.isSupported()) {
        this.onError(new Error("Audio recording is not supported in this browser."));
        return;
      }

      try {
        this.stream = await navigator.mediaDevices.getUserMedia({
          audio: {
            echoCancellation: true,
            noiseSuppression: true,
            autoGainControl: true,
          },
        });
      } catch (err) {
        this.cleanup();
        this.onError(err);
        return;
      }

      try {
        const AudioCtx = window.AudioContext || window.webkitAudioContext;
        if (AudioCtx) {
          this.audioCtx = new AudioCtx();
          if (this.audioCtx.state === "suspended") {
            await this.audioCtx.resume();
          }
          const source = this.audioCtx.createMediaStreamSource(this.stream);
          this.analyser = this.audioCtx.createAnalyser();
          this.analyser.fftSize = 128;
          this.analyser.smoothingTimeConstant = 0.78;
          source.connect(this.analyser);
        }

        const mimeType = pickMimeType();
        const options = mimeType ? { mimeType } : undefined;
        this.mediaRecorder = options ? new MediaRecorder(this.stream, options) : new MediaRecorder(this.stream);
        this.chunks = [];

        this.mediaRecorder.ondataavailable = (event) => {
          if (event.data && event.data.size > 0) {
            this.chunks.push(event.data);
          }
        };

        this.mediaRecorder.onerror = (event) => {
          const err = event && event.error ? event.error : new Error("Recording failed.");
          this.cleanup();
          this.onStateChange(false, null);
          this.onError(err);
        };

        this.mediaRecorder.onstop = () => {
          const stopPerf = this.stoppedAt || performance.now();
          const durationMs = Math.max(0, Date.now() - this.startedAt);
          const resolvedType =
            (this.mediaRecorder && this.mediaRecorder.mimeType) || mimeType || "audio/webm";
          const blob = new Blob(this.chunks, { type: resolvedType });
          this.cleanup();
          this.onStateChange(false, null);
          this.onComplete({
            blob,
            mimeType: resolvedType,
            durationMs,
            stopPerf,
          });
        };

        this.isRecording = true;
        this.startedAt = Date.now();
        this.stoppedAt = 0;
        this.mediaRecorder.start(200);

        this.onTick(formatTimer(0), 0);
        this.onStateChange(true, this.analyser);

        this.timerInterval = window.setInterval(() => {
          const elapsedSec = (Date.now() - this.startedAt) / 1000;
          this.onTick(formatTimer(elapsedSec), elapsedSec);
        }, 250);

        this.autoStopTimeout = window.setTimeout(() => {
          this.stop();
        }, MAX_RECORDING_SECONDS * 1000);
      } catch (err) {
        this.cleanup();
        this.onStateChange(false, null);
        this.onError(err);
      }
    }

    stop() {
      if (!this.isRecording) return;
      this.stoppedAt = performance.now();
      this.isRecording = false;
      this.clearTimers();

      if (this.mediaRecorder && this.mediaRecorder.state !== "inactive") {
        try {
          this.mediaRecorder.stop();
        } catch (err) {
          this.cleanup();
          this.onStateChange(false, null);
          this.onError(err);
        }
      } else {
        this.cleanup();
        this.onStateChange(false, null);
      }
    }

    clearTimers() {
      if (this.timerInterval !== null) {
        window.clearInterval(this.timerInterval);
        this.timerInterval = null;
      }
      if (this.autoStopTimeout !== null) {
        window.clearTimeout(this.autoStopTimeout);
        this.autoStopTimeout = null;
      }
    }

    cleanup() {
      this.clearTimers();
      this.isRecording = false;

      if (this.stream) {
        for (const track of this.stream.getTracks()) {
          track.stop();
        }
        this.stream = null;
      }

      if (this.audioCtx) {
        this.audioCtx.close().catch(() => {});
        this.audioCtx = null;
      }

      this.analyser = null;
      this.mediaRecorder = null;
      this.chunks = [];
    }
  }

  window.BhashaRecorder = {
    VoiceRecorder,
    MAX_RECORDING_SECONDS,
    formatTimer,
  };
})();
