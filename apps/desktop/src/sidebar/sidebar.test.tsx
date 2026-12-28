import { fireEvent, render, screen, waitFor, within } from "@testing-library/react";
import { describe, expect, it, vi } from "vitest";
import { ProjectSidebar } from "../components/ProjectSidebar";
import type { SceneSummary } from "../state/studioStore";
import type { SceneTask } from "../types/agent";
import { buildSidebarTree, filterSidebarTree } from "./sidebarTree";

const scene = (id: string, title: string, status: SceneSummary["status"], day: number, engineKind?: "html") => ({
  id, title, status, codePath: "", durationLabel: "", durationSeconds: 5, code: "", createdAt: `2026-12-0${day}T00:00:00Z`,
  ...(engineKind ? { engineKind, entryPoint: "BEATS", manifestPath: "m" } : { className: "GenScene" }),
}) as SceneSummary;
const task = (taskId: string, targetSceneId: string, prompt: string, status: SceneTask["status"], day: number, extra: Partial<SceneTask> = {}) => ({
  taskId, targetSceneId, prompt, status, createdAt: `2026-12-0${day}T00:00:00Z`, updatedAt: `2026-12-0${day}T00:00:00Z`, ...extra,
}) as SceneTask;

const input = {
  activePath: "C:\\Videos\\Orbits", activeProject: "Orbits", recentPaths: ["C:\\Videos\\Orbits", "D:\\Old\\Fractions"],
  scenes: [scene("s1", "Gravity", "ready", 1), scene("s2", "Speed", "failed", 2, "html")],
  tasks: [task("t1", "s1", "x", "completed", 4), task("t0", "s1", "x", "completed", 1), task("d1", "new", "Draft idea\nmore", "planningProduction", 3), task("p1", "plan", "plan", "completed", 5, { workflowMode: "project-education" })],
  activeWorkTaskIds: [] as string[], planStatus: "review" as const,
};
const titles = (tree: ReturnType<typeof buildSidebarTree>) => tree.map((project) => [project.title, ...project.children.map((node) => node.title)]);

describe("buildSidebarTree", () => {
  it("nests the plan, then scenes and drafts newest first, only in the open project", () => {
    const tree = buildSidebarTree(input);
    expect(titles(tree)).toEqual([["Orbits", "Project plan", "Gravity", "Draft idea", "Speed"], ["Fractions"]]);
    expect(tree[0].children.map((node) => node.kind)).toEqual(["plan", "scene", "draft", "scene"]);
    expect(tree[0].children[1]).toMatchObject({ engine: "manim", status: "Ready", taskId: "t1", working: false });
    expect(tree[0].children[2]).toMatchObject({ status: "Working", working: true });
    expect(tree[0].children[3]).toMatchObject({ engine: "html", status: "Failed", tone: "danger", taskId: null });
  });

  it.each([["empty", "Not rendered"], ["modified", "Edited"], ["queued", "Queued"], ["rendering", "Rendering"], ["ready", "Ready"], ["failed", "Failed"], ["cancelled", "Cancelled"]] as const)("names the %s status", (status, label) => {
    const tree = buildSidebarTree({ ...input, scenes: [scene("s", "S", status, 1)], tasks: [] });
    expect(tree[0].children[1]).toMatchObject({ status: label });
  });

  it("shows a running task as Working and omits the plan when it cannot be opened", () => {
    const tree = buildSidebarTree({ ...input, activeWorkTaskIds: ["t1"], planStatus: undefined });
    expect(tree[0].children[0]).toMatchObject({ kind: "scene", title: "Gravity", status: "Working" });
  });

  it("is empty without projects", () => {
    expect(buildSidebarTree({ ...input, activePath: null, recentPaths: [] })).toEqual([]);
  });
});

describe("filterSidebarTree", () => {
  const tree = buildSidebarTree(input);
  it.each([
    ["GRAV", [["Orbits", "Gravity"]]],
    ["draft", [["Orbits", "Draft idea"]]],
    ["d:\\old", [["Fractions"]]],
    ["orbits", [["Orbits", "Project plan", "Gravity", "Draft idea", "Speed"]]],
    ["project plan", []],
    ["  ", titles(tree)],
  ])("filters by %s", (query, expected) => expect(titles(filterSidebarTree(tree, query))).toEqual(expected));
});

function setup(overrides: Partial<React.ComponentProps<typeof ProjectSidebar>> = {}) {
  const props = {
    activeProject: input.activeProject, activePath: input.activePath as string | null, activeSceneId: "s1", activeTaskId: null, recentPaths: input.recentPaths, scenes: input.scenes, tasks: input.tasks,
    activeWorkTaskIds: [], projectPlanStatus: "review" as const, onOpenProjectPlan: vi.fn(), onCreateProject: vi.fn(), onOpenProject: vi.fn(), onOpenRecent: vi.fn(), onNewChat: vi.fn(), onCreateScene: vi.fn(),
    onEditScene: vi.fn(), onSelectScene: vi.fn(), onDeleteScene: vi.fn(), onDeleteTask: vi.fn(), onSelectTask: vi.fn(), onRemoveProject: vi.fn(), onOpenSequence: vi.fn(), onOpenSettings: vi.fn(), ...overrides,
  };
  return { props, ...render(<ProjectSidebar {...props}/>) };
}
const searchBox = () => screen.getByRole("textbox", { name: "Search projects and scenes" });

describe("ProjectSidebar", () => {
  it("marks New scene chat only when no scene is open, even for a scene without an AI chat", () => {
    const { props, rerender } = setup({ openSceneId: null });
    expect(screen.getByRole("button", { name: "New scene chat" })).toHaveAttribute("aria-current", "true");
    rerender(<ProjectSidebar {...props} openSceneId="s2"/>);
    expect(screen.getByRole("button", { name: "New scene chat" })).not.toHaveAttribute("aria-current");
    expect(screen.getByRole("button", { name: "Open Speed" })).toHaveAttribute("aria-current", "true");
    expect(screen.getByRole("button", { name: "Open Gravity" })).not.toHaveAttribute("aria-current");
  });
  it("describes each scene with its status and engine", () => {
    setup();
    expect(screen.getByRole("button", { name: "Open Speed" })).toHaveAccessibleDescription("Failed HTML");
    expect(screen.getByRole("button", { name: "Open Gravity" })).toHaveAccessibleDescription("Ready Manim");
    expect(document.body.textContent).not.toMatch(/\.mp4/);
  });

  it("shows one message and no items without projects", () => {
    setup({ activePath: null, recentPaths: [], scenes: [], tasks: [] });
    expect(screen.getByText("No projects yet. Create one or open a project folder.")).toBeInTheDocument();
    expect(within(screen.getByRole("navigation", { name: "Projects" })).queryAllByRole("listitem")).toHaveLength(0);
  });

  it("opens a match in a collapsed project and restores the collapsed state after clearing", () => {
    const { props } = setup();
    fireEvent.click(screen.getByRole("button", { name: "Orbits" }));
    expect(screen.queryByRole("button", { name: "Open Speed" })).not.toBeInTheDocument();
    fireEvent.change(searchBox(), { target: { value: "spee" } });
    expect(screen.getByRole("button", { name: "Open Speed" })).toBeInTheDocument();
    expect(screen.queryByRole("button", { name: "Open Gravity" })).not.toBeInTheDocument();
    expect(screen.queryByRole("button", { name: "New scene chat" })).not.toBeInTheDocument();
    fireEvent.change(searchBox(), { target: { value: "zzz" } });
    expect(screen.getByRole("status")).toHaveTextContent("No matching projects or scenes.");
    fireEvent.keyDown(searchBox(), { key: "Escape" });
    expect(searchBox()).toHaveValue("");
    expect(screen.getByRole("button", { name: "Orbits" })).toHaveAttribute("aria-expanded", "false");
    expect(props.onOpenRecent).not.toHaveBeenCalled();
  });

  it("closing a project during search does not change the restored state", () => {
    setup();
    fireEvent.change(searchBox(), { target: { value: "spee" } });
    fireEvent.click(screen.getByRole("button", { name: "Orbits" }));
    expect(screen.queryByRole("button", { name: "Open Speed" })).not.toBeInTheDocument();
    fireEvent.click(screen.getByRole("button", { name: "Clear search" }));
    expect(searchBox()).toHaveFocus();
    expect(screen.getByRole("button", { name: "Open Gravity" })).toBeInTheDocument();
  });

  it("collapses All projects, and search still finds items", () => {
    setup();
    fireEvent.click(screen.getByRole("button", { name: "All projects" }));
    expect(screen.queryByRole("button", { name: "Orbits" })).not.toBeInTheDocument();
    fireEvent.change(searchBox(), { target: { value: "grav" } });
    expect(screen.getByRole("button", { name: "Open Gravity" })).toBeInTheDocument();
  });

  it("opens a row menu from the keyboard, edits the scene, and returns focus without selecting the row", async () => {
    const { props } = setup();
    const more = screen.getByRole("button", { name: "More actions for Gravity" });
    more.focus();
    fireEvent.keyDown(more, { key: "ArrowDown" });
    const edit = await screen.findByRole("menuitem", { name: "Edit source" });
    fireEvent.keyDown(edit, { key: "Escape" });
    await waitFor(() => expect(more).toHaveFocus());
    fireEvent.keyDown(more, { key: "ArrowDown" });
    fireEvent.keyDown(await screen.findByRole("menuitem", { name: "Edit source" }), { key: "Enter" });
    await waitFor(() => expect(props.onEditScene).toHaveBeenCalledWith("s1"));
    expect(props.onSelectScene).not.toHaveBeenCalled();
  });

  it("keeps the search and expanded rows while collapsed to the rail", () => {
    const { props, rerender } = setup();
    fireEvent.change(searchBox(), { target: { value: "grav" } });
    rerender(<ProjectSidebar {...props} collapsed/>);
    expect(screen.queryByLabelText("Main sidebar")).not.toBeInTheDocument();
    expect(screen.getAllByRole("button")).toHaveLength(1);
    rerender(<ProjectSidebar {...props}/>);
    expect(searchBox()).toHaveValue("grav");
  });
});
