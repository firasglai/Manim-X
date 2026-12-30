import { render, screen, fireEvent, waitFor, cleanup } from "@testing-library/react";
import { afterEach, describe, expect, it, vi } from "vitest";
import { invoke } from "@tauri-apps/api/core";
import { SceneFitReview } from "./SceneFitReview";
import type { SceneRecord } from "../types/project";
import { StrictMode } from "react";

vi.mock("@tauri-apps/api/core", () => ({ invoke: vi.fn(), convertFileSrc: (path: string) => `asset://${path}` }));
const scene = { id: "scene_1", title: "Equation", engineKind: "html", previewPath: "renders/previews/old.mp4" } as SceneRecord;
afterEach(async () => { cleanup(); await Promise.resolve(); vi.resetAllMocks(); });

describe("reviewed scene fit", () => {
  it("shows both previews and source/timing revisions before ID-only acceptance", async () => {
    const accepted = vi.fn();
    const close = vi.fn();
    vi.mocked(invoke).mockImplementation(async (command) => {
      if (command === "fit_scene_to_slot") return { fitId: "fit_1" };
      if (command === "get_scene_fit") return { fitId:"fit_1", request:{sourceDurationSeconds:12,targetDurationSeconds:8,fps:15,engineKind:"html"},
        state:{status:"needs_review",previewPath:"renders/previews/fit-proposals/fit_1.mp4",proof:{frames:120,durationSeconds:8,fps:15}},
        proposal:{sourceCode:"tw(t,{o:1},2,1);",pairedTiming:{content:{seconds:8}},producer:{adapter:"application-transform"}}, baseSource:"tw(t,{o:1},3,1.5);",baseSpec:{seconds:12}};
      if (command === "accept_scene_fit") return {project:{id:"project_1"}};
      return {};
    });
    render(<SceneFitReview scene={scene} rootPath="C:/disposable" onAccepted={accepted} onClose={close} onFollowUp={vi.fn()} />);
    await screen.findByLabelText("Proposed fit preview");
    expect(screen.getByLabelText("Accepted preview").getAttribute("src")).toContain("old.mp4");
    expect(screen.getByLabelText("Accepted source").textContent).toContain("3,1.5");
    expect(screen.getByLabelText("Proposed source").textContent).toContain("2,1");
    expect(invoke).not.toHaveBeenCalledWith("accept_scene_fit", expect.anything());
    expect(screen.queryByRole("note")).not.toBeInTheDocument();
    fireEvent.click(screen.getByRole("button", {name:"Timing/spec diff"}));
    expect(screen.getByLabelText("Proposed timing").textContent).toContain("8");
    fireEvent.click(screen.getByRole("button", {name:"Accept timing and source"}));
    await waitFor(() => expect(accepted).toHaveBeenCalled());
    expect(invoke).toHaveBeenCalledWith("fit_scene_to_slot", {sceneId:"scene_1"});
    expect(invoke).toHaveBeenCalledWith("accept_scene_fit", {fitId:"fit_1"});
    expect(close).toHaveBeenCalled();
  });

  it("shows the approved-plan normalization notice before acceptance", async () => {
    const notice = "The approved plan said 15 s but the current clip is 16 s. The new plan is adjusted to match the 12 s slot.";
    vi.mocked(invoke).mockImplementation(async (command) => {
      if (command === "fit_scene_to_slot") return {fitId:"fit_drift"};
      if (command === "get_scene_fit") return {request:{sourceDurationSeconds:16,targetDurationSeconds:12,fps:15,engineKind:"manim"},
        state:{status:"needs_review"},proposal:{sourceCode:"self.wait(12)",pairedTiming:{content:{seconds:12}},timingAdjustment:{notice}},baseSource:"self.wait(16)",baseSpec:{seconds:15}};
      return {};
    });
    render(<SceneFitReview scene={scene} rootPath="C:/disposable" onAccepted={vi.fn()} onClose={vi.fn()} onFollowUp={vi.fn()} />);
    expect(await screen.findByRole("note")).toHaveTextContent(notice);
    expect(screen.getByRole("button", {name:"Accept timing and source"})).toBeEnabled();
    expect(invoke).not.toHaveBeenCalledWith("accept_scene_fit", expect.anything());
  });

  it("asks the teacher to compare the pacing when the code cannot prove it (re-review finding 4)", async () => {
    const notice = "The code does not show whether every animation and pause was scaled evenly. Compare the pacing of both previews before accepting.";
    vi.mocked(invoke).mockImplementation(async (command) => {
      if (command === "fit_scene_to_slot") return {fitId:"fit_drift"};
      if (command === "get_scene_fit") return {request:{sourceDurationSeconds:16,targetDurationSeconds:12,fps:15,engineKind:"manim"},
        state:{status:"needs_review"},proposal:{sourceCode:"self.wait(12)",pairedTiming:{content:{seconds:12}},timingAdjustment:{pacingNotice:notice}},baseSource:"self.wait(16)",baseSpec:{seconds:15}};
      return {};
    });
    render(<SceneFitReview scene={scene} rootPath="C:/disposable" onAccepted={vi.fn()} onClose={vi.fn()} onFollowUp={vi.fn()} />);
    expect(await screen.findByRole("note")).toHaveTextContent(notice);
    expect(screen.getByRole("button", {name:"Accept timing and source"})).toBeEnabled();
    expect(invoke).not.toHaveBeenCalledWith("accept_scene_fit", expect.anything());
  });

  it("highlights exactly the lines a fit changes, in both views (M3)", async () => {
    vi.mocked(invoke).mockImplementation(async (command) => {
      if (command === "fit_scene_to_slot") return {fitId:"fit_diff"};
      if (command === "get_scene_fit") return {request:{sourceDurationSeconds:6,targetDurationSeconds:4,fps:15,engineKind:"manim"},
        state:{status:"needs_review"},proposal:{sourceCode:"a = Circle()\nself.wait(4)\nb = Dot()\nself.wait(1)",pairedTiming:{content:{keep:1,seconds:4}}},
        baseSource:"a = Circle()\nself.wait(6)\nb = Dot()",baseSpec:{keep:1,seconds:6}};
      return {};
    });
    render(<SceneFitReview scene={scene} rootPath="C:/disposable" onAccepted={vi.fn()} onClose={vi.fn()} onFollowUp={vi.fn()} />);
    const marked = (label: string) => Array.from(screen.getByLabelText(label).querySelectorAll("mark"), (node) => node.textContent?.trim());
    await screen.findByLabelText("Proposed source");
    expect(marked("Accepted source")).toEqual(["self.wait(6)"]);
    expect(marked("Proposed source")).toEqual(["self.wait(4)", "self.wait(1)"]);
    expect(screen.getByText("3 changed lines are highlighted.")).toBeInTheDocument();
    fireEvent.click(screen.getByRole("button", {name:"Timing/spec diff"}));
    expect(marked("Accepted timing")).toEqual(['"seconds": 6']);
    expect(marked("Proposed timing")).toEqual(['"seconds": 4']);
  });

  it("says when it reopened an earlier unreviewed fit and still waits for the teacher (H1)", async () => {
    vi.mocked(invoke).mockImplementation(async (command) => {
      if (command === "fit_scene_to_slot") return {fitId:"fit_old",resumed:true};
      if (command === "get_scene_fit") return {request:{sourceDurationSeconds:6,targetDurationSeconds:4,fps:15,engineKind:"html"},
        state:{status:"needs_review"},proposal:{sourceCode:"new",pairedTiming:{content:{}}},baseSource:"old",baseSpec:{}};
      return {};
    });
    render(<SceneFitReview scene={scene} rootPath="C:/disposable" onAccepted={vi.fn()} onClose={vi.fn()} onFollowUp={vi.fn()} />);
    expect(await screen.findByRole("note")).toHaveTextContent("finished earlier but not reviewed");
    expect(invoke).not.toHaveBeenCalledWith("accept_scene_fit", expect.anything());
  });

  it("preserves accepted media on failure and offers an ordinary follow-up", async () => {
    const follow = vi.fn();
    vi.mocked(invoke).mockRejectedValue("Unsupported custom timing: camera");
    render(<SceneFitReview scene={scene} rootPath="C:/disposable" onAccepted={vi.fn()} onClose={vi.fn()} onFollowUp={follow} />);
    expect(await screen.findByRole("alert")).toHaveTextContent("Unsupported custom timing");
    expect(screen.getByRole("button", {name:"Accept timing and source"})).toBeDisabled();
    fireEvent.click(screen.getByRole("button", {name:"Open ordinary follow-up"}));
    expect(follow).toHaveBeenCalled();
  });

  it("starts one fit under StrictMode and cancels it when review closes", async () => {
    vi.mocked(invoke).mockImplementation(async (command) => {
      if (command === "fit_scene_to_slot") return {fitId:"fit_strict"};
      if (command === "get_scene_fit") return {fitId:"fit_strict",request:{sourceDurationSeconds:6,targetDurationSeconds:4,engineKind:"html",fps:15},state:{status:"failed",message:"Fixture ended"},proposal:null};
      return {};
    });
    const view = render(<StrictMode><SceneFitReview scene={scene} rootPath="C:/disposable" onAccepted={vi.fn()} onClose={vi.fn()} onFollowUp={vi.fn()} /></StrictMode>);
    await screen.findByRole("alert");
    expect(vi.mocked(invoke).mock.calls.filter(([command]) => command === "fit_scene_to_slot")).toHaveLength(1);
    expect(vi.mocked(invoke).mock.calls.filter(([command]) => command === "dismiss_scene_fit")).toHaveLength(0);
    view.unmount();
    await Promise.resolve();
    expect(invoke).toHaveBeenCalledWith("dismiss_scene_fit", {fitId:"fit_strict"});
  });
});
