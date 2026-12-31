import { fireEvent, render, screen, waitFor, within } from "@testing-library/react";
import { describe, expect, it, vi } from "vitest";
import { ProjectSidebar } from "../components/ProjectSidebar";
import { chapterRecord, lessonRecord, sidebarCourse } from "../test/course";
import type { SceneSummary } from "../state/studioStore";
import type { SceneTask } from "../types/agent";
import { buildSidebarTree, filterSidebarTree, type SidebarNode } from "./sidebarTree";

const scene = (id: string, title: string, status: SceneSummary["status"], day: number, engineKind?: "html") => ({
  id, title, status, codePath: "", durationLabel: "", durationSeconds: 5, code: "", createdAt: `2026-12-0${day}T00:00:00Z`,
  ...(engineKind ? { engineKind, entryPoint: "BEATS", manifestPath: "m" } : { className: "GenScene" }),
}) as SceneSummary;
const task = (taskId: string, targetSceneId: string, prompt: string, status: SceneTask["status"], day: number, extra: Partial<SceneTask> = {}) => ({
  taskId, targetSceneId, prompt, status, createdAt: `2026-12-0${day}T00:00:00Z`, updatedAt: `2026-12-0${day}T00:00:00Z`, ...extra,
}) as SceneTask;

const lessonOf = (sceneOrder: string[]) => ({
  upgradeRequired: false, lessonsNeedingPlan: [] as string[],
  chapters: [chapterRecord({ chapterId: "c1", title: "Motion", origin: "legacy", lessons: [lessonRecord({ lessonId: "l1", title: "First lesson", sceneOrder })] })],
});
const input = {
  course: lessonOf(["s1", "s2"]),
  activePath: "C:\\Videos\\Orbits", activeProject: "Orbits", recentPaths: ["C:\\Videos\\Orbits", "D:\\Old\\Fractions"],
  scenes: [scene("s1", "Gravity", "ready", 1), scene("s2", "Speed", "failed", 2, "html")],
  tasks: [task("t1", "s1", "x", "completed", 4), task("t0", "s1", "x", "completed", 1), task("d1", "new", "Draft idea\nmore", "planningProduction", 3), task("p1", "plan", "plan", "waitingEducationalApproval", 5, { workflowMode: "project-education" })],
  activeWorkTaskIds: [] as string[],
};
const flat = (nodes: SidebarNode[]): string[] => nodes.flatMap((node) => [node.title, ...("children" in node ? flat(node.children) : [])]);
const titles = (tree: ReturnType<typeof buildSidebarTree>) => tree.map((project) => flat([project]));
const lessonNodes = (tree: ReturnType<typeof buildSidebarTree>) => {
  const [chapter] = tree[0].children;
  const lesson = chapter.kind === "chapter" ? chapter.children.find((node) => node.kind === "lesson") : undefined;
  return lesson?.kind === "lesson" ? lesson.children : [];
};

describe("buildSidebarTree", () => {
  it("nests chapters, their plan and lessons, then scenes and drafts newest first, only in the open project", () => {
    const tree = buildSidebarTree(input);
    expect(titles(tree)).toEqual([["Orbits", "Motion", "Teaching plan", "First lesson", "Gravity", "Draft idea", "Speed"], ["Fractions"]]);
    expect(tree[0].children[0]).toMatchObject({ kind: "chapter", children: [{ kind: "plan", status: "review" }, { kind: "lesson" }] });
    expect(lessonNodes(tree).map((node) => node.kind)).toEqual(["scene", "draft", "scene"]);
    expect(lessonNodes(tree)[0]).toMatchObject({ engine: "manim", status: "Ready", taskId: "t1", working: false });
    expect(lessonNodes(tree)[1]).toMatchObject({ status: "Working", working: true });
    expect(lessonNodes(tree)[2]).toMatchObject({ engine: "html", status: "Failed", tone: "danger", taskId: null });
  });

  it.each([["empty", "Not rendered"], ["modified", "Edited"], ["queued", "Queued"], ["rendering", "Rendering"], ["ready", "Ready"], ["failed", "Failed"], ["cancelled", "Cancelled"]] as const)("names the %s status", (status, label) => {
    const tree = buildSidebarTree({ ...input, course: lessonOf(["s"]), scenes: [scene("s", "S", status, 1)], tasks: [] });
    expect(lessonNodes(tree)[0]).toMatchObject({ status: label });
  });

  it("shows a running task as Working", () => {
    const tree = buildSidebarTree({ ...input, activeWorkTaskIds: ["t1"] });
    expect(lessonNodes(tree)[0]).toMatchObject({ kind: "scene", title: "Gravity", status: "Working" });
  });

  it("is empty without projects", () => {
    expect(buildSidebarTree({ ...input, activePath: null, recentPaths: [] })).toEqual([]);
  });
});

describe("filterSidebarTree", () => {
  const tree = buildSidebarTree(input);
  it.each([
    ["GRAV", [["Orbits", "Motion", "First lesson", "Gravity"]]],
    ["draft", [["Orbits", "Motion", "First lesson", "Draft idea"]]],
    ["first less", [["Orbits", "Motion", "First lesson", "Gravity", "Draft idea", "Speed"]]],
    ["d:\\old", [["Fractions"]]],
    ["orbits", [["Orbits", "Motion", "Teaching plan", "First lesson", "Gravity", "Draft idea", "Speed"]]],
    ["teaching plan", []],
    ["  ", titles(tree)],
  ])("filters by %s", (query, expected) => expect(titles(filterSidebarTree(tree, query))).toEqual(expected));
});

function setup(overrides: Partial<React.ComponentProps<typeof ProjectSidebar>> = {}) {
  const props = {
    ...sidebarCourse([]), course: input.course, lessonId: "l1",
    activeProject: input.activeProject, activePath: input.activePath as string | null, activeSceneId: "s1", activeTaskId: null, recentPaths: input.recentPaths, scenes: input.scenes, tasks: input.tasks,
    activeWorkTaskIds: [], onOpenProjectPlan: vi.fn(), onCreateProject: vi.fn(), onOpenProject: vi.fn(), onOpenRecent: vi.fn(), onNewChat: vi.fn(), onCreateScene: vi.fn(),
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

  it("moves, renames and deletes lessons through application IDs, and explains a changed source", async () => {
    const changed = lessonRecord({ lessonId: "l2", title: "Second lesson", stale: { reasons: ["content"], baselineEffectiveHash: "", sourceChecksum: "", markedAt: "", work: { scenes: {}, educationPackageHash: null } } });
    const [chapter] = input.course.chapters;
    const course = { ...input.course, chapters: [chapterRecord({ chapterId: "c1", title: "Motion", lessons: [...chapter.lessons, changed], items: [{ kind: "lesson", id: "l1" }, { kind: "exercise", id: "e1" }, { kind: "lesson", id: "l2" }] })] };
    const { props } = setup({ course, exerciseTitles: { e1: "Slopes" }, onOpenExercises: vi.fn() });
    expect(screen.getByRole("button", { name: "Lesson Second lesson" })).toHaveAccessibleDescription("Source changed");
    const menu = async (row: string, item: string) => {
      fireEvent.click(screen.getByRole("button", { name: `More actions for ${row}` }));
      fireEvent.click(await screen.findByRole("menuitem", { name: item }));
    };
    await menu("lesson Second lesson", "Move up");
    await waitFor(() => expect(props.chapterActions.reorderItems).toHaveBeenCalledWith("c1", [{ kind: "lesson", id: "l1" }, { kind: "lesson", id: "l2" }, { kind: "exercise", id: "e1" }]));
    await menu("lesson Second lesson", "Mark as reviewed");
    await waitFor(() => expect(props.chapterActions.markReviewed).toHaveBeenCalledWith("l2"));
    await menu("lesson Second lesson", "Delete lesson");
    await waitFor(() => expect(props.chapterActions.deleteLesson).toHaveBeenCalledWith("l2"));
    fireEvent.keyDown(screen.getByRole("button", { name: "More actions for lesson First lesson" }), { key: "ArrowDown" });
    expect(await screen.findByRole("menuitem", { name: /Delete lesson/ })).toHaveAttribute("aria-disabled", "true");
    fireEvent.keyDown(screen.getByRole("menuitem", { name: /Delete lesson/ }), { key: "Escape" });
    fireEvent.click(screen.getByRole("button", { name: "Open exercise Slopes" }));
    expect(props.onOpenExercises).toHaveBeenCalledWith("c1", "e1");
    fireEvent.click(screen.getByRole("button", { name: "Lesson Second lesson" }));
    expect(props.onSelectLesson).toHaveBeenCalledWith("l2");
  });

  it("offers only the upgrade for an older project", () => {
    const { props } = setup({ course: { ...input.course, upgradeRequired: true } });
    expect(screen.queryByRole("button", { name: "Add chapter" })).not.toBeInTheDocument();
    expect(screen.queryByRole("button", { name: /More actions for (lesson|chapter)/ })).not.toBeInTheDocument();
    fireEvent.click(screen.getByRole("button", { name: "Upgrade to chapters" }));
    expect(props.chapterActions.upgrade).toHaveBeenCalled();
  });
});
