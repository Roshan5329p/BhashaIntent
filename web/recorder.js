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

  function normalizeMicError(err) {
    const name = err && err.name ? String(err.name) : "";
    if (name === "NotAllowedError" || name === "PermissionDeniedError") {
      const wrapped = new Error(
        "Microphone permission was denied. Allow access in your browser settings, or use Upload Audio / Text Fallback."
      );
      wrapped.code = "PERMISSION_DENIED";
      return wrapped;
    }
    if (name === "NotFoundError" || name === "DevicesNotFoundError") {
      const wrapped = new Error(
        "No microphone device was detected. Connect a microphone or use Upload Audio / Text Fallback."
      );
      wrapped.code = "NO_DEVICE";
      return wrapped;
    }
    if (name === "NotReadableError" || name === "TrackStartError") {
      const wrapped = new Error(
        "Your microphone is busy or unavailable in another app. Close it and retry, or use Upload Audio / Text Fallback."
      );
      wrapped.code = "DEVICE_BUSY";
      return wrapped;
    }
    const msg = err && err.message ? err.message : "Audio recording is unavailable.";
    const wrapped = new Error(msg);
    wrapped.code = name || "RECORDER_ERROR";
    return wrapped;
  }

  class VoiceRecorder {
    constructor({ onTick, onStateChange, onComplete, onCancel, onError }) {
      this.onTick = onTick || (() => {});
      this.onStateChange = onStateChange || (() => {});
      this.onComplete = onComplete || (() => {});
      this.onCancel = onCancel || (() => {});
      this.onError = onError || (() => {});

      this.stream = null;
      this.audioCtx = null;
      this.analyser = null;
      this.mediaRecorder = null;
      this.chunks = [];
      this.timerInterval = null;
      this.autoStopTimeout = null;
      this.startedAtPerf = 0;
      this.startedAtWall = 0;
      this.stoppedAt = 0;
      this.isRecording = false;
      this.isStarting = false;
      this._cancelled = false;

      this._handlePageHide = () => {
        if (this.isRecording || this.isStarting) {
          this._cancelled = true;
          this.cleanup();
        }
      };
      window.addEventListener("pagehide", this._handlePageHide);
    }

    static isSupported() {
      return Boolean(
        navigator.mediaDevices &&
          typeof navigator.mediaDevices.getUserMedia === "function" &&
          typeof window.MediaRecorder !== "undefined"
      );
    }

    async start() {
      if (this.isRecording || this.isStarting) return;

      if (!VoiceRecorder.isSupported()) {
        const err = new Error(
          "Audio recording is not supported in this browser. Use Upload Audio or Text Input Fallback."
        );
        err.code = "UNSUPPORTED";
        this.onError(err);
        return;
      }

      this.isStarting = true;
      this._cancelled = false;

      let stream;
      try {
        stream = await navigator.mediaDevices.getUserMedia({
          audio: {
            echoCancellation: true,
            noiseSuppression: true,
            autoGainControl: true,
          },
        });
      } catch (err) {
        this.isStarting = false;
        this.cleanup();
        this.onError(normalizeMicError(err));
        return;
      }

      // If cancel() was called while waiting for permission prompt, release tracks immediately.
      if (this._cancelled) {
        for (const track of stream.getTracks()) {
          track.stop();
        }
        this.isStarting = false;
        this.cleanup();
        this.onStateChange(false, null);
        this.onCancel();
        return;
      }

      this.stream = stream;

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
        this.mediaRecorder = options
          ? new MediaRecorder(this.stream, options)
          : new MediaRecorder(this.stream);
        this.chunks = [];

        this.mediaRecorder.ondataavailable = (event) => {
          if (event.data && event.data.size > 0) {
            this.chunks.push(event.data);
          }
        };

        this.mediaRecorder.onerror = (event) => {
          const err = event && event.error ? event.error : new Error("Recording failed.");
          this.isStarting = false;
          this.cleanup();
          this.onStateChange(false, null);
          this.onError(normalizeMicError(err));
        };

        this.mediaRecorder.onstop = () => {
          const wasCancelled = this._cancelled;
          const stopPerf = this.stoppedAt || performance.now();
          const durationMs = Math.max(0, Date.now() - this.startedAtWall);
          const resolvedType =
            (this.mediaRecorder && this.mediaRecorder.mimeType) || mimeType || "audio/webm";
          const blob = wasCancelled ? null : new Blob(this.chunks, { type: resolvedType });

          this.cleanup();
          this.onStateChange(false, null);

          if (wasCancelled) {
            this.onCancel();
            return;
          }

          this.onComplete({
            blob,
            mimeType: resolvedType,
            durationMs,
            stopPerf,
          });
        };

        this.isStarting = false;
        this.isRecording = true;
        this.startedAtPerf = performance.now();
        this.startedAtWall = Date.now();
        this.stoppedAt = 0;
        this.mediaRecorder.start(200);

        this.onTick(formatTimer(0), 0, 0);
        this.onStateChange(true, this.analyser);

        this.timerInterval = window.setInterval(() => {
          const elapsedSec = (performance.now() - this.startedAtPerf) / 1000;
          const clampedSec = Math.min(MAX_RECORDING_SECONDS, elapsedSec);
          const progress = clampedSec / MAX_RECORDING_SECONDS;
          this.onTick(formatTimer(clampedSec), clampedSec, progress);
        }, 50);

        this.autoStopTimeout = window.setTimeout(() => {
          this.onTick(formatTimer(MAX_RECORDING_SECONDS), MAX_RECORDING_SECONDS, 1);
          this.stop();
        }, MAX_RECORDING_SECONDS * 1000);
      } catch (err) {
        this.isStarting = false;
        this.cleanup();
        this.onStateChange(false, null);
        this.onError(normalizeMicError(err));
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
          this.onError(normalizeMicError(err));
        }
      } else {
        this.cleanup();
        this.onStateChange(false, null);
      }
    }

    cancel() {
      this._cancelled = true;
      if (this.isStarting && !this.isRecording) {
        return;
      }
      if (!this.isRecording) {
        this.cleanup();
        this.onStateChange(false, null);
        this.onCancel();
        return;
      }

      this.stoppedAt = performance.now();
      this.isRecording = false;
      this.clearTimers();

      if (this.mediaRecorder && this.mediaRecorder.state !== "inactive") {
        try {
          this.mediaRecorder.stop();
        } catch (_) {
          this.cleanup();
          this.onStateChange(false, null);
          this.onCancel();
        }
      } else {
        this.cleanup();
        this.onStateChange(false, null);
        this.onCancel();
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
      this.isStarting = false;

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

    destroy() {
      window.removeEventListener("pagehide", this._handlePageHide);
      this.cancel();
    }
  }

  window.BhashaRecorder = {
    VoiceRecorder,
    MAX_RECORDING_SECONDS,
    formatTimer,
  };
})();
