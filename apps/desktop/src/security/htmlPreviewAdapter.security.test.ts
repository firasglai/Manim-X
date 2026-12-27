// H4 task 3.2 preview security audit: runs the host-injected adapter
// (src-tauri/src/html_preview_adapter.js) inside a child frame and checks that
// forged, misaddressed, replayed or expired control messages are ignored and
// that native authority globals are withheld from the opaque scene document.
import { readFileSync } from "node:fs";
import { dirname, join } from "node:path";
import { fileURLToPath } from "node:url";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";

const ADAPTER = readFileSync(join(dirname(fileURLToPath(import.meta.url)), "../../src-tauri/src/html_preview_adapter.js"), "utf-8");
const capability = "1".repeat(64);
const sceneId = "scene_html";
const sourceHash = "a".repeat(64);
const parentOrigins = ["tauri://localhost", "http://tauri.localhost", "https://tauri.localhost"];
const config = {
  capability, sceneId, sourceHash, objects: [{ objectId: "title", kind: "object" }], beats: [2],
  durationSeconds: 2, expiresInSeconds: 900, parentOrigins,
};

type ChildWindow = Window & typeof globalThis & { eval: (code: string) => unknown; ENGINE: unknown; __evsBootRequested?: boolean };

let iframe: HTMLIFrameElement;
let child: ChildWindow;
let parent: Window;
let post: ReturnType<typeof vi.fn>;
let engine: Record<string, unknown>;

function load(options: { boot?: boolean } = {}) {
  iframe = document.createElement("iframe");
  document.body.appendChild(iframe);
  child = iframe.contentWindow as ChildWindow;
  child.document.body.innerHTML = '<div id="stage"><div data-evs-id="title">Title</div></div>';
  post = vi.fn();
  // jsdom's frame parent is the environment window object, not vitest's global proxy.
  parent = child.parent;
  // The adapter binds the parent's postMessage at start-up.
  Object.defineProperty(parent, "postMessage", { configurable: true, writable: true, value: post });
  engine = { boot: vi.fn(), hideCover: vi.fn(), setPlaying: vi.fn(), seek: vi.fn(), evalTo: vi.fn(), P: { t: 0 } };
  child.ENGINE = engine;
  Object.defineProperty(child.document, "fonts", { configurable: true, value: Object.assign([], { ready: Promise.resolve() }) });
  child.eval(ADAPTER.replace("__EVS_PREVIEW_CONFIG__", JSON.stringify(config)));
  if (options.boot !== false) child.__evsBootRequested = true;
}

async function start() {
  child.dispatchEvent(new child.Event("load"));
  await vi.waitFor(() => expect(post).toHaveBeenCalledWith(expect.objectContaining({ type: "evs:html-ready" }), "*"));
  post.mockClear();
}

function deliver(data: unknown, options: { source?: Window | null; origin?: string } = {}) {
  child.dispatchEvent(new child.MessageEvent("message", {
    data, origin: options.origin ?? "http://tauri.localhost",
    source: options.source === undefined ? parent : options.source,
  }));
}

const pause = { type: "evs:html-control", capability, action: "pause" };

beforeEach(() => { vi.restoreAllMocks(); });
afterEach(() => { iframe?.remove(); if (parent) delete (parent as { postMessage?: unknown }).postMessage; });

describe("HTML preview adapter isolation", () => {
  it("withholds Tauri IPC, storage, popups and workers from the scene document", () => {
    load();
    for (const name of ["__TAURI__", "__TAURI_INTERNALS__", "__TAURI_IPC__", "ipc", "webkit", "localStorage", "sessionStorage", "indexedDB"]) {
      expect(() => (child as unknown as Record<string, unknown>)[name], name).toThrow(/Unavailable in HTML preview/);
      // A scene script cannot redefine the guard to smuggle authority back in.
      expect(() => Object.defineProperty(child, name, { value: {} }), name).toThrow();
    }
    expect(() => child.document.cookie).toThrow(/Unavailable/);
    expect(child.open("https://example.com")).toBeNull();
    expect(child.Worker).toBeUndefined();
    expect(child.SharedWorker).toBeUndefined();
    expect((child as unknown as Record<string, unknown>).RTCPeerConnection).toBeUndefined();
  });

  it("accepts a well-formed control only from the editor window, origin and current capability", async () => {
    load();
    deliver(pause);
    expect(post).not.toHaveBeenCalled(); // not ready yet
    await start();

    const forged: Array<[unknown, { source?: Window | null; origin?: string }]> = [
      [pause, { source: null }],
      [pause, { source: child }],
      [pause, { origin: "null" }],
      [pause, { origin: "http://evs-preview.localhost" }],
      [pause, { origin: "evs-preview://localhost" }],
      [pause, { origin: "https://example.com" }],
      [pause, { origin: "http://tauri.localhost.example.com" }],
      [{ ...pause, capability: "2".repeat(64) }, {}],
      [{ ...pause, capability: undefined }, {}],
      [{ ...pause, extra: true }, {}],
      [{ ...pause, type: "evs:html-other" }, {}],
      [{ type: "evs:html-control", capability, action: "seek", timeSeconds: Number.NaN }, {}],
      [{ type: "evs:html-control", capability, action: "seek", timeSeconds: -1 }, {}],
      [{ type: "evs:html-control", capability, action: "seek", timeSeconds: 3 }, {}],
      [{ type: "evs:html-control", capability, action: "highlight", objectId: "unknown" }, {}],
      [{ type: "evs:html-control", capability, action: "invoke", cmd: "plugin:process|restart" }, {}],
      [JSON.stringify(pause), {}],
      [[pause], {}],
      [null, {}],
    ];
    const renders = (engine.evalTo as ReturnType<typeof vi.fn>).mock.calls.length;
    for (const [data, options] of forged) deliver(data, options);
    expect(post).not.toHaveBeenCalled();
    expect((engine.evalTo as ReturnType<typeof vi.fn>).mock.calls.length).toBe(renders);

    deliver(pause);
    expect(post).toHaveBeenCalledWith({ type: "evs:html-time", capability, timeSeconds: 0, playing: false }, "*");
    for (const [message] of post.mock.calls) expect(message.capability).toBe(capability);
  });

  it("rejects combined preview controls for another scene, source or malformed selection", async () => {
    load();
    await start();
    const update = {
      type: "evs:html-preview-control", capability, sceneId, sourceHash, action: "pause", timeSeconds: 0, playing: false,
      selectionMode: "object", selection: null, overlays: { areas: [], findings: [] },
    };
    for (const data of [
      { ...update, sceneId: "other" },
      { ...update, sourceHash: "d".repeat(64) },
      { ...update, selection: { schemaVersion: 1, sceneId, sourceHash, kind: "group", objectId: "title", timeSeconds: 0 } },
      { ...update, selection: { schemaVersion: 1, sceneId, sourceHash, kind: "object", objectId: "title", timeSeconds: 0, html: "<b>" } },
      { ...update, overlays: { areas: new Array(257).fill({}), findings: [] } },
      { ...update, action: "navigate" },
    ]) deliver(data);
    expect(post).not.toHaveBeenCalled();
    deliver(update);
    expect(post).toHaveBeenCalledWith(expect.objectContaining({ type: "evs:html-time", capability }), "*");
  });

  it("does not report selections from synthetic clicks and goes silent once expired", async () => {
    load();
    await start();
    child.document.querySelector("[data-evs-id=title]")!.dispatchEvent(new child.MouseEvent("click", { bubbles: true }));
    expect(post).not.toHaveBeenCalled();

    vi.spyOn(child.performance, "now").mockReturnValue(Number.MAX_SAFE_INTEGER);
    deliver(pause);
    expect(post).not.toHaveBeenCalled();
  });

  it("never becomes ready when the scene does not boot through the host", async () => {
    load({ boot: false });
    vi.spyOn(console, "error").mockImplementation(() => {});
    child.dispatchEvent(new child.Event("load"));
    await new Promise((resolve) => setTimeout(resolve, 20));
    deliver(pause);
    expect(post).not.toHaveBeenCalled();
    expect(engine.boot).not.toHaveBeenCalled();
  });
});
