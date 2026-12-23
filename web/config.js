(() => {
  "use strict";
  const host = window.location.hostname;
  const isSameOriginHost =
    host === "127.0.0.1" ||
    host === "localhost" ||
    host.endsWith(".up.railway.app");
  // Set BHASHA_API_BASE to the deployed HTTPS backend URL (updated after Railway deploy).
  if (typeof window.BHASHA_API_BASE !== "string") {
    window.BHASHA_API_BASE = isSameOriginHost ? "" : "";
  }
})();
