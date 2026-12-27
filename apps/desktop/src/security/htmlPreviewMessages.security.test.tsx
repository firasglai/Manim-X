// H4 task 3.2 preview security audit: editor-side message authority.
// Messages are trusted only from the current opaque frame window, origin "null",
// the current capability and a live lease; anything replayed from an earlier
// frame or capability, or arriving after release, is ignored.
import { act, cleanup, fireEvent, render, screen } from "@testing-library/react";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";
import { HtmlLayoutPreview, type HtmlLayoutPreviewProps } from "../components/HtmlLayoutPreview";
import * as commands from "../services/tauriCommands";
import { useHtmlLayoutStore } from "../state/htmlLayoutStore";
import type { HtmlLayoutPreviewSession, HtmlSelection } from "../types/htmlLayout";

vi.mock("../services/tauriCommands", async (importOriginal) => ({
  ...await importOriginal<typeof import("../services/tauriCommands")>(),
  openHtmlLayoutPreview: vi.fn(),
  closeHtmlLayoutPreview: vi.fn(),
}));

const hash = "a".repeat(64);
const first = "1".repeat(64);
const second = "3".repeat(64);
const code = `<main><div data-evs-id="title">Title</div></main><script type="application/json" id="evs-scene">${JSON.stringify({
  beats: [], resources: [], objects: [{ id: "title" }], groups: [],
})}</script>`;
const scene: HtmlLayoutPreviewProps["scene"] = {
  id: "scene_html", title: "Demo", engineKind: "html", entryPoint: "BEATS", manifestPath: "scenes/demo.manifest.json",
  codePath: "scenes/demo.html", status: "ready", durationLabel: "12 sec", durationSeconds: 12, code,
};
const sessionFor = (capability: string): HtmlLayoutPreviewSession => ({
  url: `http://evs-preview.localhost/${capability}/scene.html`, capability, sceneId: scene.id, sourceHash: hash,
  areas: [], objects: [{ objectId: "title", kind: "object" }], durationSeconds: 12, expiresInSeconds: 900,
});
const selection: HtmlSelection = { schemaVersion: 1, sceneId: scene.id, sourceHash: hash, kind: "object", objectId: "title", timeSeconds: 0 };
const props: HtmlLayoutPreviewProps = {
  scene, projectKey: "project_1", sourceHash: hash, previewIdentity: "video_1", dirty: false, aspectRatio: "16:9", onExport: vi.fn(),
};

beforeEach(() => {
  vi.clearAllMocks();
  useHtmlLayoutStore.setState({ activeCapability: null, draft: null, notice: null, revoke: null });
  vi.mocked(commands.closeHtmlLayoutPreview).mockResolvedValue(undefined);
});
afterEach(() => { cleanup(); vi.restoreAllMocks(); });

async function open(capability: string) {
  vi.mocked(commands.openHtmlLayoutPreview).mockResolvedValueOnce(sessionFor(capability));
  fireEvent.click(screen.getByRole("button", { name: "Open live HTML preview" }));
  const iframe = await screen.findByTitle("Live HTML preview of Demo") as HTMLIFrameElement;
  const post = vi.fn();
  Object.defineProperty(iframe.contentWindow!, "postMessage", { configurable: true, value: post });
  fireEvent.load(iframe);
  return { iframe, frame: iframe.contentWindow!, post };
}

function send(data: unknown, source: MessageEventSource | null, origin = "null") {
  act(() => { window.dispatchEvent(new MessageEvent("message", { data, source, origin })); });
}
const select = (capability: string) => ({ type: "evs:html-selection", capability, selection });
const draft = () => useHtmlLayoutStore.getState().draft;

describe("live HTML preview message authority", () => {
  it("frames the preview opaque, scripts-only, without referrer or permission delegation", async () => {
    render(<HtmlLayoutPreview {...props}/>);
    const { iframe } = await open(first);
    expect(iframe.getAttribute("sandbox")).toBe("allow-scripts");
    expect(iframe.getAttribute("referrerpolicy")).toBe("no-referrer");
    expect(iframe.hasAttribute("allow")).toBe(false);
    expect(iframe.hasAttribute("srcdoc")).toBe(false);
    expect(new URL(iframe.src).origin).toBe("http://evs-preview.localhost");
  });

  it("ignores selections replayed from an earlier frame or capability after reopening", async () => {
    render(<HtmlLayoutPreview {...props}/>);
    const old = await open(first);
    send(select(first), old.frame);
    expect(draft()?.capability).toBe(first);

    fireEvent.click(screen.getByRole("button", { name: "Close live HTML preview" }));
    expect(commands.closeHtmlLayoutPreview).toHaveBeenCalledWith(first);
    expect(draft()).toBeNull();
    // After release, even the right frame and capability carry no authority.
    send(select(first), old.frame);
    expect(draft()).toBeNull();

    const current = await open(second);
    expect(current.frame).not.toBe(old.frame);
    send(select(first), current.frame);       // replayed capability, current frame
    send(select(second), old.frame);          // current capability, stale frame
    send(select(second), window);             // editor window itself
    send(select(second), current.frame, "http://evs-preview.localhost"); // frame claiming an addressable origin
    send(select(second), current.frame, "http://tauri.localhost");       // frame claiming the editor origin
    expect(draft()).toBeNull();

    send(select(second), current.frame);
    expect(draft()?.capability).toBe(second);
  });

  it("does not let the frame drive host commands or follow-ups by message", async () => {
    render(<HtmlLayoutPreview {...props}/>);
    const { frame, post } = await open(first);
    vi.mocked(commands.openHtmlLayoutPreview).mockClear();
    for (const data of [
      { type: "evs:html-invoke", capability: first, cmd: "open_html_layout_preview" },
      { type: "evs:html-close", capability: first },
      { type: "evs:html-control", capability: first, action: "play" },
      { type: "__TAURI_IPC__", cmd: "plugin:process|restart", callback: 1, error: 2 },
      { cmd: "plugin:dialog|open", __tauriModule: "Dialog" },
    ]) send(data, frame);
    expect(commands.openHtmlLayoutPreview).not.toHaveBeenCalled();
    expect(commands.closeHtmlLayoutPreview).not.toHaveBeenCalled();
    expect(draft()).toBeNull();
    // Outgoing controls target only the specific frame window and carry its capability.
    for (const [message] of post.mock.calls) expect(message.capability).toBe(first);
  });
});
