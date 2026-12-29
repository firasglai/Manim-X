(() => {
  "use strict";
  const config = __EVS_PREVIEW_CONFIG__;
  const parentWindow = window.parent;
  const post = parentWindow.postMessage.bind(parentWindow);
  // WebView2 always runs Tauri's start-up scripts in child frames, so on Windows the
  // __TAURI_INTERNALS__ override below fails: the page object already exists and is locked.
  // It grants nothing: the CSP blocks the IPC request and the host installs no frame
  // message handler. See docs/html-preview-security.md.
  const denied = () => { throw new DOMException("Unavailable in HTML preview", "SecurityError"); };
  for (const name of ["localStorage", "sessionStorage", "indexedDB", "caches", "cookieStore",
                      "__TAURI__", "__TAURI_INTERNALS__", "__TAURI_IPC__", "ipc", "webkit"]) {
    try { Object.defineProperty(window, name, {get: denied, set: denied, configurable: false}); } catch (_) {}
  }
  try { Object.defineProperty(Document.prototype, "cookie", {get: denied, set: denied, configurable: false}); } catch (_) {}
  try { Object.defineProperty(window, "open", {value: () => null, writable: false, configurable: false}); } catch (_) {}
  for (const name of ["RTCPeerConnection", "webkitRTCPeerConnection", "Worker", "SharedWorker"]) {
    try { Object.defineProperty(window, name, {value: undefined, writable: false, configurable: false}); } catch (_) {}
  }
  if (window === parentWindow) return;

  const registry = new Map(config.objects.map((entry) => [entry.objectId, entry]));
  const duration = config.durationSeconds;
  const expiresAt = performance.now() + config.expiresInSeconds * 1000;
  let ready = false;
  let expired = false;
  let time = 0;
  let playing = false;
  let currentBeat = -1;
  let lastLocal = 0;
  let lastFrame = 0;
  let lastReport = 0;
  let selection = null;
  let selectionMode = null;
  let areas = [];
  let findings = [];
  let overlay = null;

  const active = () => !expired && performance.now() < expiresAt;
  const send = (message) => {
    if (active()) post({...message, capability: config.capability}, "*");
  };
  const sendTime = () => {
    send({type: "evs:html-time", capability: config.capability, timeSeconds: time, playing});
    send({type: "evs:html-preview-time", sceneId: config.sceneId, sourceHash: config.sourceHash, timeSeconds: time, playing});
  };
  const record = (value) => value !== null && typeof value === "object" && !Array.isArray(value);
  const exact = (value, keys) => record(value) && Object.keys(value).length === keys.length
    && keys.every((key) => Object.prototype.hasOwnProperty.call(value, key));
  const validTime = (value) => typeof value === "number" && Number.isFinite(value) && value >= 0 && value <= duration;

  function visible(node) {
    if (!node || !node.isConnected || getComputedStyle(node).visibility !== "visible") return false;
    for (let current = node; current; current = current.parentElement) {
      const style = getComputedStyle(current);
      if (style.display === "none" || Number(style.opacity) === 0) return false;
    }
    const box = node.getBoundingClientRect();
    return box.width > 0 && box.height > 0;
  }

  function nodeFor(id) {
    const stage = document.getElementById("stage");
    if (!stage || !registry.has(id)) return null;
    const matches = Array.from(stage.querySelectorAll("[data-evs-id]"))
      .filter((node) => node.getAttribute("data-evs-id") === id);
    return matches.length === 1 && visible(matches[0]) ? matches[0] : null;
  }

  // A group may be declared only by its members, without an element of its own.
  const memberIds = (id) => (registry.get(id) || {}).objectIds || [];

  function boundsFor(id) {
    const node = nodeFor(id);
    if (node) return node.getBoundingClientRect();
    const boxes = memberIds(id).map(nodeFor).filter(Boolean).map((member) => member.getBoundingClientRect());
    if (!boxes.length) return null;
    return {
      left: Math.min(...boxes.map((item) => item.left)),
      top: Math.min(...boxes.map((item) => item.top)),
      right: Math.max(...boxes.map((item) => item.right)),
      bottom: Math.max(...boxes.map((item) => item.bottom)),
    };
  }

  function memberGroup(id) {
    const groups = config.objects.filter((entry) => entry.kind === "group" && memberIds(entry.objectId).includes(id));
    return groups.length === 1 ? groups[0] : null;
  }

  function box(bounds, color, label, dashed) {
    if (!overlay || !record(bounds)) return;
    const values = [bounds.left, bounds.top, bounds.right, bounds.bottom];
    if (!values.every((value) => typeof value === "number" && Number.isFinite(value))) return;
    const element = document.createElement("div");
    element.style.position = "fixed";
    element.style.left = `${bounds.left}px`;
    element.style.top = `${bounds.top}px`;
    element.style.width = `${Math.max(0, bounds.right - bounds.left)}px`;
    element.style.height = `${Math.max(0, bounds.bottom - bounds.top)}px`;
    element.style.border = `2px ${dashed ? "dashed" : "solid"} ${color}`;
    element.style.boxSizing = "border-box";
    element.style.pointerEvents = "none";
    if (label) {
      const text = document.createElement("span");
      text.textContent = String(label).slice(0, 256);
      text.style.position = "absolute";
      text.style.left = "0";
      text.style.top = "0";
      text.style.background = "#111827";
      text.style.color = "#ffffff";
      text.style.font = "12px sans-serif";
      text.style.padding = "1px 4px";
      text.style.whiteSpace = "nowrap";
      element.appendChild(text);
    }
    overlay.appendChild(element);
  }

  function normalized(frame, bounds) {
    if (!record(bounds)) return null;
    return {
      left: frame.left + bounds.left * frame.width,
      right: frame.left + bounds.right * frame.width,
      top: frame.bottom - bounds.top * frame.height,
      bottom: frame.bottom - bounds.bottom * frame.height,
    };
  }

  function drawOverlays() {
    if (!overlay) return;
    overlay.replaceChildren();
    const stage = document.getElementById("stage");
    if (!stage) return;
    const frame = stage.getBoundingClientRect();
    for (const area of areas) box(normalized(frame, area.bounds), "#2563eb", area.name, true);
    for (const finding of findings) {
      for (const bounds of finding.bounds) box(normalized(frame, bounds), "#dc2626", finding.ruleId, true);
    }
    if (selection) {
      const bounds = boundsFor(selection.objectId);
      if (bounds) {
        const entry = registry.get(selection.objectId);
        box(bounds, "#f59e0b", entry && entry.name ? `${entry.name} (${selection.objectId})` : selection.objectId, false);
      }
    }
  }

  function render(value, force = false) {
    time = Math.min(duration, Math.max(0, value));
    let index = 0;
    let offset = 0;
    for (let i = 0; i < config.beats.length; i++) {
      index = i;
      if (time < offset + config.beats[i] || i === config.beats.length - 1) break;
      offset += config.beats[i];
    }
    const local = Math.min(config.beats[index], Math.max(0, time - offset));
    if (force || index !== currentBeat || local < lastLocal) {
      ENGINE.seek(index, false);
      currentBeat = index;
    }
    ENGINE.setPlaying(false);
    ENGINE.P.t = local;
    ENGINE.evalTo(local);
    lastLocal = local;
    drawOverlays();
  }

  function pause() {
    playing = false;
    if (ready) ENGINE.setPlaying(false);
  }

  function play(value) {
    if (time >= duration && value === undefined) time = 0;
    if (value !== undefined) time = value;
    render(time);
    playing = duration > 0;
    lastFrame = performance.now();
  }

  function validSelection(value) {
    return exact(value, ["schemaVersion", "sceneId", "sourceHash", "kind", "objectId", "timeSeconds"])
      && value.schemaVersion === 1 && value.sceneId === config.sceneId && value.sourceHash === config.sourceHash
      && registry.has(value.objectId) && registry.get(value.objectId).kind === value.kind
      && validTime(value.timeSeconds);
  }

  function control(event) {
    if (!ready || !active() || event.source !== parentWindow || !config.parentOrigins.includes(event.origin)) return;
    const data = event.data;
    if (!record(data) || data.capability !== config.capability) return;
    try {
      if (data.type === "evs:html-control") {
        if (exact(data, ["type", "capability", "action"]) && data.action === "pause") {
          pause();
        } else if (exact(data, ["type", "capability", "action"]) && data.action === "play") {
          play();
        } else if (exact(data, ["type", "capability", "action", "timeSeconds"]) && data.action === "seek" && validTime(data.timeSeconds)) {
          pause();
          render(data.timeSeconds);
        } else if (exact(data, ["type", "capability", "action", "objectId"]) && data.action === "highlight"
                   && (data.objectId === null || (typeof data.objectId === "string" && registry.has(data.objectId)))) {
          selection = data.objectId === null ? null : {objectId: data.objectId};
          drawOverlays();
        } else {
          return;
        }
        sendTime();
        return;
      }
      // Compatibility with the editor's combined preview-control message.
      if (data.type === "evs:html-preview-control"
          && exact(data, ["type", "capability", "sceneId", "sourceHash", "action", "timeSeconds", "playing", "selectionMode", "selection", "overlays"])
          && data.sceneId === config.sceneId && data.sourceHash === config.sourceHash
          && ["sync", "pause", "play", "seek", "update"].includes(data.action)
          && validTime(data.timeSeconds) && typeof data.playing === "boolean"
          && ["object", "group"].includes(data.selectionMode)
          && (data.selection === null || validSelection(data.selection))
          && exact(data.overlays, ["areas", "findings"])
          && Array.isArray(data.overlays.areas) && data.overlays.areas.length <= 256
          && Array.isArray(data.overlays.findings) && data.overlays.findings.length <= 256) {
        selectionMode = data.selectionMode;
        selection = data.selection;
        areas = data.overlays.areas.filter(record);
        findings = data.overlays.findings.filter((item) => record(item) && Array.isArray(item.bounds))
          .map((item) => ({ruleId: item.ruleId, bounds: item.bounds.slice(0, 16)}));
        if (data.action === "play" || (data.action === "sync" && data.playing)) {
          play(data.timeSeconds);
        } else if (data.action === "pause") {
          pause();
          sendTime();
        } else if (data.action === "seek" || data.action === "sync") {
          pause();
          render(data.timeSeconds);
        }
        drawOverlays();
      }
    } catch (_) {
      pause();
    }
  }

  function click(event) {
    event.preventDefault();
    event.stopImmediatePropagation();
    if (!ready || !active() || !event.isTrusted) return;
    const stage = document.getElementById("stage");
    let target = event.target;
    if (!stage || !(target instanceof Element) || !stage.contains(target)) return;
    let chosen = null;
    let fallback = null;
    while (target && stage.contains(target)) {
      if (target.hasAttribute("data-evs-id")) {
        const id = target.getAttribute("data-evs-id");
        const entry = registry.get(id);
        if (entry && (!selectionMode || entry.kind === selectionMode) && nodeFor(id) === target) {
          chosen = entry;
          if (!event.altKey || selectionMode) break;
        } else if (entry && selectionMode === "group" && entry.kind === "object" && !fallback && nodeFor(id) === target) {
          fallback = memberGroup(id);
        }
      }
      if (target === stage) break;
      target = target.parentElement;
    }
    chosen = chosen || fallback;
    if (!chosen) return;
    pause();
    const selected = {
      schemaVersion: 1,
      sceneId: config.sceneId,
      sourceHash: config.sourceHash,
      kind: chosen.kind,
      objectId: chosen.objectId,
      timeSeconds: time,
    };
    selection = selected;
    drawOverlays();
    send({type: "evs:html-selection", selection: selected});
  }

  function tick(now) {
    if (!active()) {
      expired = true;
      playing = false;
      if (overlay) overlay.remove();
      return;
    }
    if (ready && playing) {
      const elapsed = Math.max(0, Math.min(0.25, (now - lastFrame) / 1000));
      lastFrame = now;
      const next = Math.min(duration, time + elapsed);
      if (next >= duration) playing = false;
      try { render(next); } catch (_) { pause(); }
      if (!playing || now - lastReport >= 100) {
        lastReport = now;
        sendTime();
      }
    }
    requestAnimationFrame(tick);
  }

  window.addEventListener("message", control);
  window.addEventListener("click", click, true);
  for (const type of ["auxclick", "dblclick", "submit", "dragstart", "contextmenu"]) {
    window.addEventListener(type, (event) => { event.preventDefault(); event.stopImmediatePropagation(); }, true);
  }
  window.addEventListener("keydown", (event) => {
    // Playback and selection are controlled by the editor.
    event.stopImmediatePropagation();
  }, true);
  // The runtime reserves space for its own bar and shows a paused badge. The editor owns
  // the controls, so the stage fills the frame exactly as it fills the rendered video.
  function fitStage() {
    const stage = getComputedStyle(document.getElementById("stage"));
    const scale = Math.min(window.innerWidth / parseFloat(stage.width), window.innerHeight / parseFloat(stage.height));
    if (Number.isFinite(scale) && scale > 0) document.documentElement.style.setProperty("--evs-preview-k", String(scale));
  }
  window.addEventListener("resize", () => {
    if (!ready) return;
    fitStage();
    drawOverlays();
  });

  window.addEventListener("load", async () => {
    try {
      if (window.__evsBootRequested !== true) throw new Error("HTML scene must call boot()");
      const style = document.createElement("style");
      style.textContent = "#frame {border-radius:0!important;box-shadow:none!important;top:50%!important;height:var(--sh,900px)!important;"
        + "transform:translate(-50%,-50%) scale(var(--evs-preview-k,1))!important} #bar,#cover,.paused-mark{display:none!important}";
      document.head.appendChild(style);
      await Promise.all(Array.from(document.fonts, (face) => face.load()));
      await document.fonts.ready;
      if (window.MathJax && window.MathJax.startup) await window.MathJax.startup.promise;
      ENGINE.boot();
      ENGINE.hideCover();
      ENGINE.setPlaying(false);
      fitStage();
      overlay = document.createElement("div");
      overlay.setAttribute("data-evs-editor-overlay", "");
      overlay.style.position = "fixed";
      overlay.style.inset = "0";
      overlay.style.pointerEvents = "none";
      overlay.style.zIndex = "2147483647";
      overlay.style.overflow = "hidden";
      document.documentElement.appendChild(overlay);
      ready = true;
      render(0, true);
      send({type: "evs:html-ready", sceneId: config.sceneId, sourceHash: config.sourceHash});
      send({type: "evs:html-preview-ready", sceneId: config.sceneId, sourceHash: config.sourceHash});
      requestAnimationFrame(tick);
    } catch (error) {
      ready = false;
      console.error("HTML preview could not start", error);
    }
  }, {once: true});
})();
