import { fireEvent, render, screen } from "@testing-library/react";
import { describe, expect, it, vi } from "vitest";
import { EditWorkspace } from "./EditWorkspace";
import { ProjectChatSidebar } from "./ProjectChatSidebar";
import { SettingsWorkspace } from "./SettingsWorkspace";
import type { SceneTask } from "../types/agent";

vi.mock("@monaco-editor/react", () => ({
  default: ({value,options}: {value:string;options?:{ariaLabel?:string}}) => <textarea aria-label={options?.ariaLabel ?? "Planning JSON"} value={value} readOnly/>,
  DiffEditor: ({modified}: {modified:string}) => <textarea aria-label="Code diff" value={modified} readOnly/>,
}));
vi.mock("../services/tauriCommands", () => ({
  listSceneTaskArtifactRevisions: vi.fn(async () => []),
}));

const scene = {id:"scene_1",title:"Existing",className:"ExistingScene",codePath:"scenes/scene_1.py",status:"ready" as const,durationLabel:"12 sec",durationSeconds:12,code:"class ExistingScene(Scene): pass"};
const task: SceneTask = {schemaVersion:1,taskId:"task_1",runId:"task_1",projectId:"project_1",operation:"create",prompt:"Explain derivatives",durationSeconds:30,targetSceneId:"scene_new",status:"waitingEducationalApproval",createdAt:"2026-08-05T00:00:00Z",updatedAt:"2026-08-05T00:00:00Z",approvalGates:{educational:"pending",production:"pending"},artifacts:{"intent-brief":{artifactId:"artifact_1",artifactType:"intent-brief",revision:1,status:"needs_review",contentHash:"a".repeat(64),content:{audience:"Beginners",language:"en",durationSeconds:30,learningObjectives:["Understand slope"],scopeIn:["Basic algebra"]}}},repairAttempts:0,diagnostics:[]};
const callbacks = {onStart:vi.fn(async()=>{}),onApproveEducational:vi.fn(async()=>{}),onApproveProduction:vi.fn(async()=>{}),onAccept:vi.fn(async()=>{}),onReject:vi.fn(async()=>{}),onRepair:vi.fn(async()=>{}),onRegenerate:vi.fn(async()=>{}),onCancelPlanning:vi.fn(async()=>{}),onCancelRender:vi.fn(async()=>{}),onCopyLegacyPrompt:vi.fn()};
const baseProps = {projectOpen:true,scenes:[scene],activeTask:null,legacyOpen:false,legacyPlanning:null,seedPrompt:"",runningTaskId:null,status:"Idle",renderActive:false,renderPercentage:null,renderElapsedMs:0,...callbacks};

describe("project AI chat", () => {
  it("shows the single Create/Modify composer only for New chat", () => {
    render(<EditWorkspace {...baseProps}/>);
    expect(screen.getByRole("button",{name:"30s"})).toHaveClass("is-active");
    expect(screen.getByRole("button",{name:"Start scene task"})).toBeDisabled();
    expect(screen.queryByLabelText(/notes/i)).not.toBeInTheDocument();
  });

  it("requires one attached scene in Modify and keeps educational approval in chat", () => {
    const view = render(<EditWorkspace {...baseProps}/>);
    fireEvent.click(screen.getByRole("button",{name:"Modify"}));
    fireEvent.change(screen.getByLabelText("Scene task prompt"),{target:{value:"Make it clearer"}});
    expect(screen.getByRole("button",{name:"Start scene task"})).toBeDisabled();
    fireEvent.change(screen.getByLabelText("Attach scene"),{target:{value:"scene_1"}});
    expect(screen.getByRole("button",{name:"Start scene task"})).toBeEnabled();
    view.rerender(<EditWorkspace {...baseProps} activeTask={task} status="Educational review"/>);
    expect(screen.getByRole("button",{name:"Approve & continue"})).toBeEnabled();
    fireEvent.click(screen.getByText("View educational plan details"));
    expect(screen.getByLabelText("educational plan artifact")).toHaveValue("intent-brief");
  });

  it("shows real indeterminate AI activity without a fabricated percentage", () => {
    const planningTask = {...task,status:"planningEducational" as const,latestJobId:"planning_1"};
    render(<EditWorkspace {...baseProps} activeTask={planningTask} runningTaskId="task_1" status="Building educational plan"/>);
    expect(screen.getByText("Building the educational plan")).toBeInTheDocument();
    expect(screen.getAllByText("Building educational plan")).toHaveLength(2);
    expect(screen.getByRole("button",{name:/Stop generation/})).toBeEnabled();
    expect(screen.queryByRole("progressbar")).not.toBeInTheDocument();
  });

  it("shows render percentage only when the render event supplies it", () => {
    render(<EditWorkspace {...baseProps} activeTask={{...task,status:"rendering"}} renderActive renderPercentage={42} renderElapsedMs={3500}/>);
    expect(screen.getByRole("progressbar")).toHaveValue(42);
    expect(screen.getByText(/3.5s/)).toBeInTheDocument();
  });

  it("keeps code proposals behind explicit diff acceptance or rejection", () => {
    const proposalTask: SceneTask = {...task,operation:"modify",targetSceneId:"scene_1",status:"waitingCodeReview",latestProposal:{proposalId:"proposal_1",rootProposalId:"proposal_1",taskId:"task_1",projectId:"project_1",sceneId:"scene_1",baseCodeHash:"a".repeat(64),proposedCodeHash:"b".repeat(64),sourceCode:"class Revised(Scene): pass",className:"Revised",summary:"Clarifies the labels",assumptions:[],attempt:0,status:"needs_review"}};
    render(<EditWorkspace {...baseProps} activeTask={proposalTask} status="Code review"/>);
    expect(screen.getByLabelText("Code diff")).toHaveValue("class Revised(Scene): pass");
    fireEvent.click(screen.getByRole("button",{name:/Accept & render/}));
    fireEvent.click(screen.getByRole("button",{name:"Reject"}));
    expect(callbacks.onAccept).toHaveBeenCalledWith("task_1");
    expect(callbacks.onReject).toHaveBeenCalledWith("task_1");
  });

  it("offers reviewed repair only for eligible stored failures", () => {
    const failedTask: SceneTask = {...task,status:"failed",repairAttempts:1,latestProposal:{proposalId:"proposal_1",rootProposalId:"proposal_1",taskId:"task_1",projectId:"project_1",sceneId:"scene_new",baseCodeHash:"a".repeat(64),proposedCodeHash:"b".repeat(64),sourceCode:"class Revised(Scene): pass",className:"Revised",summary:"Repair",assumptions:[],attempt:0,status:"accepted"},lastRenderFailure:{category:"LATEX_ERROR",message:"Formula failed"}};
    render(<EditWorkspace {...baseProps} activeTask={failedTask} status="Failed"/>);
    fireEvent.click(screen.getByRole("button",{name:/Repair \(1 left\)/}));
    expect(callbacks.onRepair).toHaveBeenCalledWith("task_1");
  });

  it("lists project tasks newest-first, highlights active work, and exposes New chat", () => {
    const onNewChat = vi.fn(); const onSelectTask = vi.fn();
    const newer = {...task,taskId:"task_2",runId:"task_2",prompt:"Animate vectors",createdAt:"2026-08-06T00:00:00Z",updatedAt:"2026-08-06T00:00:00Z",status:"planningEducational" as const};
    const {rerender} = render(<ProjectChatSidebar projectName="Physics" tasks={[newer,task]} activeTaskId="task_1" activeWorkTaskIds={["task_2"]} legacyAvailable legacyOpen={false} onNewChat={onNewChat} onSelectTask={onSelectTask} onSelectLegacy={vi.fn()}/>);
    expect(screen.getByText("Animate vectors")).toBeInTheDocument();
    fireEvent.click(screen.getByText("New chat").closest("button")!);
    expect(onNewChat).toHaveBeenCalled();
    fireEvent.click(screen.getByText("Explain derivatives"));
    expect(onSelectTask).toHaveBeenCalledWith("task_1");
    expect(screen.getByText("Legacy planning")).toBeInTheDocument();

    const projectBTask = {...task,taskId:"task_b",runId:"task_b",prompt:"Animate cell division"};
    rerender(<ProjectChatSidebar projectName="Biology" tasks={[projectBTask]} activeTaskId="task_b" activeWorkTaskIds={[]} legacyAvailable={false} legacyOpen={false} onNewChat={onNewChat} onSelectTask={onSelectTask} onSelectLegacy={vi.fn()}/>);
    expect(screen.getByText("Animate cell division")).toBeInTheDocument();
    expect(screen.queryByText("Animate vectors")).not.toBeInTheDocument();
    expect(screen.queryByText("Explain derivatives")).not.toBeInTheDocument();
  });

  it("keeps legacy project planning read-only and seeds a new chat", () => {
    render(<EditWorkspace {...baseProps} legacyOpen legacyPlanning={{run:{status:"failed"},prompt:"legacy prompt"}}/>);
    expect(screen.queryByLabelText("Scene task prompt")).not.toBeInTheDocument();
    fireEvent.click(screen.getByRole("button",{name:"Copy prompt to new chat"}));
    expect(callbacks.onCopyLegacyPrompt).toHaveBeenCalledWith("legacy prompt");
  });

  it("shows logged-out manual authentication without application login", () => {
    render(<SettingsWorkspace aspectRatio="16:9" exportWidth={1920} exportHeight={1080} exportFps={30} doctor={{available:true,ready:false,binary:"codex",version:"0.146.0",versionSupported:true,authenticated:false,authMethod:null,missingFeatures:[],model:"gpt-5.6-sol",message:"Login required",manualCommands:["codex login","codex login --device-auth"]}} execution={null} onCheckCodex={vi.fn()} onAspectRatioChange={vi.fn()} onExportQualityChange={vi.fn()} onExportFpsChange={vi.fn()}/>);
    expect(screen.getByText(/Login: missing/)).toBeInTheDocument();
    expect(screen.queryByRole("button",{name:/^Login$/})).not.toBeInTheDocument();
  });
});
