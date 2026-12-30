// Runs before every other script of an exercise preview (H5). The exercise needs none of these.
// The response policy and the opaque sandbox are the real boundary; this removes the names too.
// On Windows, Tauri's start-up object is already locked here: docs/html-preview-security.md
// records why it grants nothing.
(() => {
  "use strict";
  const denied = () => { throw new DOMException("Unavailable in exercise preview", "SecurityError"); };
  for (const name of ["localStorage", "sessionStorage", "indexedDB", "caches", "cookieStore",
                      "__TAURI__", "__TAURI_INTERNALS__", "__TAURI_IPC__", "ipc", "webkit"]) {
    try { Object.defineProperty(window, name, {get: denied, set: denied, configurable: false}); } catch (_) {}
  }
  try { Object.defineProperty(Document.prototype, "cookie", {get: denied, set: denied, configurable: false}); } catch (_) {}
  try { Object.defineProperty(window, "open", {value: () => null, writable: false, configurable: false}); } catch (_) {}
  for (const name of ["RTCPeerConnection", "webkitRTCPeerConnection", "Worker", "SharedWorker"]) {
    try { Object.defineProperty(window, name, {value: undefined, writable: false, configurable: false}); } catch (_) {}
  }
})();
