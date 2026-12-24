(() => {
  "use strict";

  const STORAGE_KEY = "bhasha_api_base";

  // Set this to your permanent Named Cloudflare Tunnel hostname once configured,
  // e.g. "https://api.yourdomain.com". Never put temporary *.trycloudflare.com URLs here.
  const DEFAULT_STABLE_API_BASE = "";

  function normalizeBase(raw) {
    if (typeof raw !== "string") return null;
    const trimmed = raw.trim().replace(/\/+$/, "");
    if (!trimmed) return null;
    if (
      trimmed.startsWith("https://") ||
      trimmed.startsWith("http://localhost") ||
      trimmed.startsWith("http://127.0.0.1")
    ) {
      return trimmed;
    }
    return null;
  }

  function isSameOriginHost() {
    const host = window.location.hostname;
    return (
      host === "127.0.0.1" ||
      host === "localhost" ||
      host === "bhashaintent.pages.dev" ||
      host.endsWith(".bhashaintent.pages.dev") ||
      host.endsWith(".trycloudflare.com")
    );
  }

  function readStoredBase() {
    try {
      const val = normalizeBase(window.localStorage.getItem(STORAGE_KEY));
      // Auto-clear stale temporary Quick Tunnel URLs so visitors always use the cloud backend.
      if (val && val.includes(".trycloudflare.com")) {
        window.localStorage.removeItem(STORAGE_KEY);
        return null;
      }
      return val;
    } catch {
      return null;
    }
  }

  function setApiBase(raw) {
    const clean = normalizeBase(raw);
    if (!clean) return false;
    window.BHASHA_API_BASE = clean;
    try {
      window.localStorage.setItem(STORAGE_KEY, clean);
    } catch {
      // Ignore storage errors in restricted contexts.
    }
    return true;
  }

  function clearApiBase() {
    window.BHASHA_API_BASE = "";
    try {
      window.localStorage.removeItem(STORAGE_KEY);
    } catch {
      // Ignore storage errors in restricted contexts.
    }
  }

  function getApiBase() {
    const current = normalizeBase(window.BHASHA_API_BASE);
    if (current) return current;
    return isSameOriginHost() ? "" : "";
  }

  let resolved = null;
  try {
    const params = new URLSearchParams(window.location.search);
    const paramVal = params.get("api");
    if (paramVal !== null) {
      const clean = normalizeBase(paramVal);
      if (clean) {
        resolved = clean;
        try {
          window.localStorage.setItem(STORAGE_KEY, clean);
        } catch {
          // Ignore storage errors in restricted contexts.
        }
      }
    }
  } catch {
    // Ignore URL parsing issues.
  }

  if (!resolved) {
    resolved = readStoredBase();
  }

  if (!resolved && !isSameOriginHost()) {
    resolved = normalizeBase(DEFAULT_STABLE_API_BASE);
  }

  if (resolved) {
    window.BHASHA_API_BASE = resolved;
  } else if (typeof window.BHASHA_API_BASE !== "string") {
    // Never hardcode temporary Quick Tunnel URLs.
    // On localhost / *.trycloudflare.com use same-origin "".
    // On Cloudflare Pages set DEFAULT_STABLE_API_BASE (for a Named Tunnel),
    // pass ?api=https://<tunnel>.trycloudflare.com, or use the Connect Backend bar.
    window.BHASHA_API_BASE = "";
  }

  window.BhashaConfig = {
    getApiBase,
    setApiBase,
    clearApiBase,
    normalizeBase,
    isSameOriginHost,
    DEFAULT_STABLE_API_BASE,
    hasStableDefault: Boolean(normalizeBase(DEFAULT_STABLE_API_BASE)),
  };
})();
