import { act, fireEvent, render, screen } from "@testing-library/react";
import { useState } from "react";
import { beforeEach, describe, expect, it, vi } from "vitest";
import App from "../App";
import { ComposerPopover, ComposerSelect, ComposerTooltipButton } from "../components/ui/composer";
import { Dialog, DialogContent, DialogTitle } from "../components/ui/dialog";
import { Menu, MenuContent, MenuItem, MenuTrigger } from "../components/ui/menu";
import { createProject, openProject } from "../services/tauriCommands";
import { legacySnapshot } from "../test/course";
import type { ProjectSnapshot } from "../types/project";
import { SurfaceContext } from "./surface";
import { useThemeStore, type SurfaceName } from "./themeStore";

vi.mock("@tauri-apps/plugin-dialog", () => ({ open: vi.fn() }));
vi.mock("../services/tauriCommands", async (importOriginal) => ({
  ...await importOriginal<typeof import("../services/tauriCommands")>(),
  isDesktopRuntime: vi.fn(() => false), openProject: vi.fn(), createProject: vi.fn(),
  readSceneCode: vi.fn(async () => "class GenScene(Scene): pass"),
}));
vi.mock("@monaco-editor/react", () => ({ default: ({ theme }: { theme: string }) => <div data-testid="monaco" data-theme={theme}/> }));

function OpenPopover() {
  const [open, setOpen] = useState(false);
  return <ComposerPopover open={open} onOpenChange={setOpen} label="Options" icon={null}><p>Popup body</p></ComposerPopover>;
}

const popups: Array<[string, () => React.ReactElement, () => void, () => Promise<HTMLElement>]> = [
  ["menu", () => <Menu><MenuTrigger>More</MenuTrigger><MenuContent><MenuItem>Delete</MenuItem></MenuContent></Menu>,
    () => fireEvent.click(screen.getByRole("button", { name: "More" })), () => screen.findByRole("menuitem", { name: "Delete" })],
  ["select", () => <ComposerSelect label="Model" value="a" onValueChange={() => {}} items={[{ value: "a", label: "First" }, { value: "b", label: "Second" }]}/>,
    () => fireEvent.click(screen.getByRole("combobox", { name: "Model" })), () => screen.findByRole("option", { name: "Second" })],
  ["popover", () => <OpenPopover/>, () => fireEvent.click(screen.getByRole("button", { name: "Options" })), () => screen.findByText("Popup body")],
  ["tooltip", () => <ComposerTooltipButton tip="Helpful tip" aria-label="Info">i</ComposerTooltipButton>,
    () => act(() => screen.getByRole("button", { name: "Info" }).focus()), () => screen.findByText("Helpful tip")],
  ["dialog", () => <Dialog defaultOpen><DialogContent aria-describedby={undefined}><DialogTitle>Dialog title</DialogTitle></DialogContent></Dialog>,
    () => {}, () => screen.findByText("Dialog title")],
];

describe("popups keep the token group of the region that opened them", () => {
  for (const surface of ["chrome", "editor"] as SurfaceName[]) {
    it.each(popups)(`%s opened from the ${surface}`, async (_name, ui, open, find) => {
      const { container } = render(<SurfaceContext.Provider value={surface}>{ui()}</SurfaceContext.Provider>);
      open();
      const content = await find();
      expect(container.contains(content)).toBe(false);
      expect(content.closest("[data-surface]")).toHaveAttribute("data-surface", surface);
    });
  }
});

describe("changing the theme while working", () => {
  const snapshot: ProjectSnapshot = legacySnapshot({ rootPath: "/Users/me/Physics", project: {
    schemaVersion: 1, id: "project_1", title: "Physics", createdAt: "", updatedAt: "", engine: { name: "manim-ce", version: "0.22.0" },
    renderSettings: { aspectRatio: "16:9", width: 1920, height: 1080, fps: 30, backgroundColor: "#000000" },
    sceneOrder: ["scene-1"], scenes: [{ id: "scene-1", title: "Energy", order: 0, durationSeconds: 4, className: "GenScene", codePath: "scenes/1.py", previewPath: null, finalPath: null,
      thumbnailPath: null, currentCodeHash: "", lastRenderHash: null, status: "empty", createdAt: "", updatedAt: "" }],
  } });

  beforeEach(() => {
    localStorage.setItem("evs.recent-projects.v1", JSON.stringify([snapshot.rootPath]));
    vi.mocked(openProject).mockResolvedValue(snapshot);
    vi.mocked(createProject).mockReset();
    useThemeStore.setState({ preference: "dark", theme: "dark" });
  });

  it("recolours code views without remounting the workspace or losing the prompt", async () => {
    render(<App/>);
    fireEvent.click(screen.getByRole("button", { name: "Physics" }));
    // The home screen has a prompt too, so wait for the project first.
    const editor = await screen.findByTestId("monaco");
    const prompt = screen.getByRole("textbox", { name: "Scene task prompt" });
    fireEvent.change(prompt, { target: { value: "Unsent idea" } });
    expect(editor).toHaveAttribute("data-theme", "vs-dark");
    act(() => useThemeStore.getState().setPreference("light"));
    expect(screen.getByRole("textbox", { name: "Scene task prompt" })).toBe(prompt);
    expect(prompt).toHaveValue("Unsent idea");
    expect(screen.getByTestId("monaco")).toBe(editor);
    expect(editor).toHaveAttribute("data-theme", "vs");
    act(() => useThemeStore.getState().setPreference("dark"));
  });

  it("switches the sidebar and the editor together, from the sidebar and from the rail", async () => {
    render(<App/>);
    const tones = () => [document.documentElement.dataset.chrome, document.documentElement.dataset.editor];
    fireEvent.click(await screen.findByRole("switch", { name: "Dark mode", checked: true }));
    expect(tones()).toEqual(["light", "light"]);
    expect(localStorage.getItem("evs.settings.theme")).toBe("light");
    fireEvent.click(screen.getByRole("button", { name: "Hide main sidebar" }));
    fireEvent.click(screen.getByRole("switch", { name: "Dark mode", checked: false }));
    expect(tones()).toEqual(["dark", "dark"]);
  });
});
