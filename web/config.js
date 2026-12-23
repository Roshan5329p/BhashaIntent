(() => {
  "use strict";

  const STORAGE_KEY = "bhasha_api_base";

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
    try {
      resolved = normalizeBase(window.localStorage.getItem(STORAGE_KEY));
    } catch {
      resolved = null;
    }
  }

  if (resolved) {
    window.BHASHA_API_BASE = resolved;
  } else if (typeof window.BHASHA_API_BASE !== "string") {
    const host = window.location.hostname;
    const isSameOriginHost =
      host === "127.0.0.1" ||
      host === "localhost" ||
      host.endsWith(".onrender.com") ||
      host.endsWith(".up.railway.app");
    window.BHASHA_API_BASE = isSameOriginHost
      ? ""
      : "https://bhashaintent-api.onrender.com";
  }
})();
