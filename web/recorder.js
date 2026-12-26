(() => {
  "use strict";

  const MAX_RECORDING_SECONDS = 20;
  const MIN_RECORDING_MS = 350;
  const SILENCE_PEAK_RMS = 0.008;
  const TARGET_SAMPLE_RATE = 16000;

  function writeAscii(view, offset, str) {
    for (let i = 0; i < str.length; i += 1) {
      view.setUint8(offset + i, str.charCodeAt(i));
    }
  }

  function audioBufferToWav16(buffer) {
    const numSamples = buffer.length;
    const sampleRate = buffer.sampleRate;
    const dataBytes = numSamples * 2;
    const out = new ArrayBuffer(44 + dataBytes);
    const view = new DataView(out);
    writeAscii(view, 0, "RIFF");
    view.setUint32(4, 36 + dataBytes, true);
    writeAscii(view, 8, "WAVE");
    writeAscii(view, 12, "fmt ");
    view.setUint32(16, 16, true);
    view.setUint16(20, 1, true); // PCM
    view.setUint16(22, 1, true); // mono
    view.setUint32(24, sampleRate, true);
    view.setUint32(28, sampleRate * 2, true);
    view.setUint16(32, 2, true);
    view.setUint16(34, 16, true);
    writeAscii(view, 36, "data");
    view.setUint32(40, dataBytes, true);

    const ch0 = buffer.getChannelData(0);
    let offset = 44;
    for (let i = 0; i < numSamples; i += 1) {
      const s = Math.max(-1, Math.min(1, ch0[i]));
      view.setInt16(offset, s < 0 ? s * 0x8000 : s * 0x7fff, true);
      offset += 2;
    }
    return new Blob([out], { type: "audio/wav" });
  }

  async function encodeWav16kMono(blob) {
    const AudioCtx = window.AudioContext || window.webkitAudioContext;
    const OfflineCtx = window.OfflineAudioContext || window.webkitOfflineAudioContext;
    if (!AudioCtx || !OfflineCtx || !blob || typeof blob.arrayBuffer !== "function") {
      return blob;
    }
    const arrayBuf = await blob.arrayBuffer();
    const decodeCtx = new AudioCtx();
    try {
      const decoded = await decodeCtx.decodeAudioData(arrayBuf.slice(0));
      const length = Math.max(1, Math.ceil(decoded.duration * TARGET_SAMPLE_RATE));
      const offline = new OfflineCtx(1, length, TARGET_SAMPLE_RATE);
      const src = offline.createBufferSource();
      src.buffer = decoded;
      src.connect(offline.destination);
      src.start(0);
      const rendered = await offline.startRendering();
      return audioBufferToWav16(rendered);
    } finally {
      decodeCtx.close().catch(() => {});
    }
  }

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
      this._rmsBuffer = null;
      this.timerInterval = null;
      this.autoStopTimeout = null;
      this.startedAtPerf = 0;
      this.startedAtWall = 0;
      this.stoppedAt = 0;
      this.isRecording = false;
      this.isStarting = false;
      this._cancelled = false;
      this._peakRms = 0;
      this._rmsBuffer = null;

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

        this.mediaRecorder.onstop = async () => {
          const wasCancelled = this._cancelled;
          const stopPerf = this.stoppedAt || performance.now();
          const durationMs = Math.max(0, Date.now() - this.startedAtWall);
          const peakRms = this._peakRms;
          const resolvedType =
            (this.mediaRecorder && this.mediaRecorder.mimeType) || mimeType || "audio/webm";
          const rawBlob = wasCancelled ? null : new Blob(this.chunks, { type: resolvedType });

          this.cleanup();
          this.onStateChange(false, null);

          if (wasCancelled) {
            this.onCancel();
            return;
          }

          if (!rawBlob || rawBlob.size === 0 || durationMs < MIN_RECORDING_MS) {
            const err = new Error(
              "Recording is too short. Hold and speak your full sentence before stopping."
            );
            err.code = "TOO_SHORT";
            this.onError(err);
            return;
          }

          if (this._rmsSampled && peakRms < SILENCE_PEAK_RMS) {
            const err = new Error(
              "No speech detected in the recording. Please check your microphone and speak clearly."
            );
            err.code = "SILENCE";
            this.onError(err);
            return;
          }

          let finalBlob = rawBlob;
          let finalMime = resolvedType;
          try {
            const wavBlob = await encodeWav16kMono(rawBlob);
            if (wavBlob && wavBlob.size > 44 && wavBlob.size <= 3 * 1024 * 1024) {
              finalBlob = wavBlob;
              finalMime = "audio/wav";
            }
          } catch (_) {
            // Fall back to the raw MediaRecorder blob if decoding fails.
          }

          this.onComplete({
            blob: finalBlob,
            mimeType: finalMime,
            durationMs,
            stopPerf,
          });
        };

        this.isStarting = false;
        this.isRecording = true;
        this._peakRms = 0;
        this._rmsSampled = false;
        this._rmsBuffer = this.analyser ? new Uint8Array(this.analyser.fftSize) : null;
        this.startedAtPerf = performance.now();
        this.startedAtWall = Date.now();
        this.stoppedAt = 0;
        this.mediaRecorder.start(200);

        this.onTick(formatTimer(0), 0, 0);
        this.onStateChange(true, this.analyser);

        this.timerInterval = window.setInterval(() => {
          if (this.analyser && this._rmsBuffer) {
            this.analyser.getByteTimeDomainData(this._rmsBuffer);
            let sumSq = 0;
            for (let i = 0; i < this._rmsBuffer.length; i += 1) {
              const norm = (this._rmsBuffer[i] - 128) / 128;
              sumSq += norm * norm;
            }
            const rms = Math.sqrt(sumSq / this._rmsBuffer.length);
            this._rmsSampled = true;
            if (rms > this._peakRms) this._peakRms = rms;
          }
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
      this._rmsBuffer = null;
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
