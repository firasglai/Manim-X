import { fireEvent, render, screen } from "@testing-library/react";
import { beforeEach, describe, expect, it, vi } from "vitest";
import { usePlaybackStore } from "./state/playbackStore";
import { useRenderStore } from "./state/renderStore";
import { useStudioStore } from "./state/studioStore";
import App from "./App";

vi.mock("@monaco-editor/react", () => ({
  default: ({value,onChange}: {value:string;onChange:(value:string)=>void}) => <textarea aria-label="Python code editor" value={value} onChange={(event) => onChange(event.target.value)}/>,
  DiffEditor: ({modified}: {modified:string}) => <textarea aria-label="Code diff" value={modified} readOnly/>,
}));

beforeEach(() => {
  usePlaybackStore.getState().reset();
  useRenderStore.getState().reset();
  useStudioStore.setState({activeSceneId:"sample-energy",activeTab:"chat",codeDetailOpen:false,dirtySceneIds:[]});
});

describe("Studio workflow", () => {
  it("keeps sample work local while exposing AI Chat, Code, and Settings without a Planning tab", () => {
    render(<App/>);
    const prompt = screen.getByRole("textbox",{name:"Scene task prompt"});
    fireEvent.change(prompt,{target:{value:"Animate the energy equation"}});
    expect(prompt).toHaveValue("Animate the energy equation");
    expect(screen.getByRole("button",{name:"Start scene task"})).toBeDisabled();
    expect(screen.queryByRole("tab",{name:/planning/i})).not.toBeInTheDocument();

    fireEvent.click(screen.getByRole("tab",{name:/code/i}));
    fireEvent.click(screen.getAllByText("Energy equation")[0].closest("button")!);
    const codeEditor = screen.getByRole("textbox",{name:"Python code editor"}) as HTMLTextAreaElement;
    expect(codeEditor.value).toContain("class GenScene");
    expect(screen.getByRole("button",{name:/Render preview/i})).toBeDisabled();

    fireEvent.click(screen.getByRole("tab",{name:/settings/i}));
    fireEvent.click(screen.getByRole("button",{name:/Reels & Shorts/i}));
    expect(screen.getByRole("button",{name:/Reels & Shorts/i})).toHaveClass("is-selected");
    expect(screen.getByText(/Model: gpt-5.6-sol/)).toBeInTheDocument();
  }, 10_000);

  it("toggles Preview with the toolbar and Ctrl+T", () => {
    render(<App/>);
    expect(screen.getByLabelText("Scene preview")).toBeInTheDocument();
    fireEvent.click(screen.getByRole("button",{name:"Hide Preview"}));
    expect(screen.queryByLabelText("Scene preview")).not.toBeInTheDocument();
    expect(screen.getByRole("button",{name:"Show Preview"})).toBeInTheDocument();
    fireEvent.keyDown(window,{key:"t",ctrlKey:true});
    expect(screen.getByLabelText("Scene preview")).toBeInTheDocument();
  });

  it("moves the global playhead to a selected scene and waits for explicit playback", () => {
    render(<App/>);
    fireEvent.click(screen.getByRole("button",{name:"Select Vector explanation"}));
    expect(screen.getByRole("slider",{name:"Timeline playhead"})).toHaveValue("4");
    expect(screen.getByRole("button",{name:"Play timeline"})).toBeDisabled();
    expect(screen.getByRole("button",{name:"Select Vector explanation"})).toHaveClass("is-active");
  });
});
