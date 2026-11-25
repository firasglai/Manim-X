import { fireEvent, render, screen } from "@testing-library/react";
import { beforeEach, describe, expect, it, vi } from "vitest";
import { usePlaybackStore } from "./state/playbackStore";
import { useRenderStore } from "./state/renderStore";
import { useStudioStore } from "./state/studioStore";
import App from "./App";
import { resolveSceneConversation } from "./sceneConversation";
import type { SceneTask } from "./types/agent";

vi.mock("@monaco-editor/react", () => ({
  default: ({value,onChange}: {value:string;onChange?: (value:string)=>void}) => <textarea aria-label="Manim code editor" value={value} readOnly={!onChange} onChange={(event) => onChange?.(event.target.value)}/>,
}));

beforeEach(() => {
  localStorage.removeItem("evs.recent-projects.v1");
  usePlaybackStore.getState().reset();
  useRenderStore.getState().reset();
  useStudioStore.setState({activeSceneId:"sample-energy",activeTab:"chat",codeDetailOpen:false,dirtySceneIds:[]});
});

describe("Academia Studio workflow", () => {
  it("keeps the initial scene task when a follow-up becomes active before a scene session is set", () => {
    const initialTask = {
      taskId:"task_initial", targetSceneId:"scene_1", createdAt:"2026-08-13T10:00:00Z",
    } as SceneTask;
    const followUpTask = {
      taskId:"task_follow_up", targetSceneId:"scene_1", createdAt:"2026-08-13T11:00:00Z",
    } as SceneTask;

    const conversation = resolveSceneConversation(
      [followUpTask, initialTask],
      null,
      followUpTask,
      ["scene_1"],
    );

    expect(conversation.sceneId).toBe("scene_1");
    expect(conversation.tasks.map((task) => task.taskId)).toEqual(["task_initial", "task_follow_up"]);
  });

  it("shows the minimal chat composer with LaTeX, model, effort, and current Manim code", () => {
    render(<App/>);
    fireEvent.click(screen.getByRole("button",{name:"Lancer un projectile et décomposer son mouvement"}));
    expect(screen.getByRole("textbox",{name:"Scene task prompt"})).toHaveValue("Lancer un projectile et décomposer son mouvement");
    expect(screen.getByRole("button",{name:"Attach LaTeX source"})).toBeInTheDocument();
    expect(screen.getByRole("combobox",{name:"Model: GPT-6.1 Sol"})).toBeInTheDocument();
    expect(screen.getByRole("button",{name:"Reasoning effort: Medium"})).toBeInTheDocument();
    expect((screen.getByRole("textbox",{name:"Manim code editor"}) as HTMLTextAreaElement).value).toContain("class GenScene");
    expect(screen.queryByLabelText("Timeline playhead")).not.toBeInTheDocument();
    expect(document.querySelector(".project-bar")).not.toBeInTheDocument();
  }, 15000);

  it("pages empty-chat suggestions with the arrow controls", () => {
    render(<App/>);
    expect(screen.getByRole("button",{name:"Lancer un projectile et décomposer son mouvement"})).toBeInTheDocument();
    expect(screen.queryByRole("button",{name:"Visualiser les permutations et les combinaisons"})).not.toBeInTheDocument();
    fireEvent.click(screen.getByRole("button",{name:"Suggestions suivantes"}));
    expect(screen.getByRole("button",{name:"Visualiser les permutations et les combinaisons"})).toBeInTheDocument();
    expect(screen.queryByRole("button",{name:"Lancer un projectile et décomposer son mouvement"})).not.toBeInTheDocument();
    fireEvent.click(screen.getByRole("button",{name:"Suggestions suivantes"}));
    expect(screen.getByRole("button",{name:"Animer un circuit électrique simple"})).toBeInTheDocument();
    fireEvent.click(screen.getByRole("button",{name:"Suggestions précédentes"}));
    expect(screen.getByRole("button",{name:"Visualiser les permutations et les combinaisons"})).toBeInTheDocument();
  });

  it("toggles Preview with the header control and Ctrl+T", () => {
    render(<App/>);
    expect(screen.getByLabelText("Scene preview")).toBeInTheDocument();
    fireEvent.click(screen.getAllByRole("button",{name:"Hide Preview"})[0]);
    expect(screen.queryByLabelText("Scene preview")).not.toBeInTheDocument();
    expect(screen.getByRole("button",{name:"Show Preview"})).toBeInTheDocument();
    fireEvent.keyDown(window,{key:"t",ctrlKey:true});
    expect(screen.getByLabelText("Scene preview")).toBeInTheDocument();
  });

  it("switches the selected scene, preview identity, playhead, and Manim code together", () => {
    render(<App/>);
    fireEvent.click(screen.getByRole("button",{name:"Open Vector explanation"}));
    expect(usePlaybackStore.getState().projectTimeSeconds).toBe(4);
    expect((screen.getByRole("textbox",{name:"Manim code editor"}) as HTMLTextAreaElement).value).toContain("axes = Axes");
    expect(screen.getAllByText("Vector explanation").length).toBeGreaterThan(1);
  });

  it("toggles the main sidebar with the folder-header control and Ctrl+B", () => {
    render(<App/>);
    expect(screen.getByLabelText("Main sidebar")).toBeInTheDocument();
    fireEvent.keyDown(window,{key:"b",ctrlKey:true});
    expect(screen.queryByLabelText("Main sidebar")).not.toBeInTheDocument();
    fireEvent.click(screen.getByRole("button",{name:"Show main sidebar"}));
    expect(screen.getByLabelText("Main sidebar")).toBeInTheDocument();
    expect(screen.getByRole("button",{name:"Hide main sidebar"})).toBeInTheDocument();
  });

  it("uses Command, not Control, for the sidebar and Preview shortcuts on a Mac", () => {
    const platform = vi.spyOn(window.navigator, "platform", "get").mockReturnValue("MacIntel");
    try {
      render(<App/>);
      // Control on a Mac is left to the system.
      fireEvent.keyDown(window,{key:"b",ctrlKey:true});
      expect(screen.getByLabelText("Main sidebar")).toBeInTheDocument();
      fireEvent.keyDown(window,{key:"b",metaKey:true});
      expect(screen.queryByLabelText("Main sidebar")).not.toBeInTheDocument();
      fireEvent.keyDown(window,{key:"t",metaKey:true});
      expect(screen.queryByLabelText("Scene preview")).not.toBeInTheDocument();
      expect(screen.getByRole("button",{name:"Show Preview"})).toHaveAttribute("title", "Show Preview (⌘T)");
    } finally {
      platform.mockRestore();
    }
  });

  it("opens Parameters as a modal without exposing a sign-in action", () => {
    render(<App/>);
    fireEvent.click(screen.getByRole("button",{name:"Open Parameters"}));
    expect(screen.getByRole("dialog",{name:"Parameters"})).toBeInTheDocument();
    expect(screen.queryByRole("button",{name:/sign in/i})).not.toBeInTheDocument();
    fireEvent.click(screen.getByRole("button",{name:"Close Parameters"}));
    expect(screen.queryByRole("dialog",{name:"Parameters"})).not.toBeInTheDocument();
  });

  it("opens Sequence from project-row Play and leaves it when a scene chat is selected", () => {
    render(<App/>);
    expect(screen.getByRole("button",{name:"Open sequence layout"})).toBeEnabled();
    fireEvent.click(screen.getByRole("button",{name:"Open sequence layout"}));
    expect(screen.getByLabelText("Sequence page")).toBeInTheDocument();
    expect(screen.queryByLabelText("Scene preview")).not.toBeInTheDocument();
    expect(screen.getByRole("button",{name:"Open sequence layout"})).toHaveAttribute("aria-pressed","true");
    fireEvent.click(screen.getByRole("button",{name:"Open Vector explanation"}));
    expect(screen.queryByLabelText("Sequence page")).not.toBeInTheDocument();
    expect(screen.getByLabelText("Scene preview")).toBeInTheDocument();
  });

  it("asks before deleting a project and names Recycle Bin as the disk-delete action", () => {
    localStorage.setItem("evs.recent-projects.v1", JSON.stringify(["C:\\Projects\\Physics"]));
    render(<App/>);
    fireEvent.click(screen.getByRole("button",{name:"Remove Physics from Studio"}));
    expect(screen.getByRole("dialog",{name:"Delete project?"})).toBeInTheDocument();
    expect(screen.getByRole("button",{name:"Move to Recycle Bin"})).toBeInTheDocument();
    expect(screen.getByRole("button",{name:"Remove from Studio"})).toBeInTheDocument();
    fireEvent.click(screen.getByRole("button",{name:"Cancel"}));
    expect(screen.queryByRole("dialog",{name:"Delete project?"})).not.toBeInTheDocument();
    expect(screen.getByRole("button",{name:"Remove Physics from Studio"})).toBeInTheDocument();
    localStorage.removeItem("evs.recent-projects.v1");
  });
});
