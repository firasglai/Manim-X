import { fireEvent, render, screen, waitFor } from "@testing-library/react";
import { describe, expect, it, vi } from "vitest";
import { EditWorkspace } from "./EditWorkspace";
import { ProjectSidebar } from "./ProjectSidebar";
import { SettingsWorkspace } from "./SettingsWorkspace";
import type { SceneTask } from "../types/agent";
import { open } from "@tauri-apps/plugin-dialog";
import { approveLatexAttachment, inspectLatexAttachment, readTaskRetrievalEvidence } from "../services/tauriCommands";

vi.mock("@monaco-editor/react", () => ({
  default: ({value,options}: {value:string;options?:{ariaLabel?:string}}) => <textarea aria-label={options?.ariaLabel ?? "Planning JSON"} value={value} readOnly/>,
}));
vi.mock("@tauri-apps/plugin-dialog",()=>({open:vi.fn()}));
vi.mock("../services/tauriCommands", () => ({
  listSceneTaskArtifactRevisions: vi.fn(async () => []),
  inspectLatexAttachment:vi.fn(),
  approveLatexAttachment:vi.fn(),
  readTaskRetrievalEvidence:vi.fn(),
}));

const scene = {id:"scene_1",title:"Existing",className:"ExistingScene",codePath:"scenes/scene_1.py",status:"ready" as const,durationLabel:"12 sec",durationSeconds:12,code:"class ExistingScene(Scene): pass"};
const task: SceneTask = {schemaVersion:1,taskId:"task_1",runId:"task_1",projectId:"project_1",operation:"create",prompt:"Explain derivatives",durationSeconds:30,targetSceneId:"scene_new",status:"waitingEducationalApproval",createdAt:"2026-08-05T00:00:00Z",updatedAt:"2026-08-05T00:00:00Z",approvalGates:{educational:"pending",production:"pending"},artifacts:{"intent-brief":{artifactId:"artifact_1",artifactType:"intent-brief",revision:1,status:"needs_review",contentHash:"a".repeat(64),content:{audience:"Beginners",language:"en",durationSeconds:30,learningObjectives:["Understand slope"],scopeIn:["Basic algebra"]}}},repairAttempts:0,diagnostics:[]};
const callbacks = {onStart:vi.fn(async()=>{}),onApproveEducational:vi.fn(async()=>{}),onApproveProduction:vi.fn(async()=>{}),onAccept:vi.fn(async()=>{}),onReject:vi.fn(async()=>{}),onRepair:vi.fn(async()=>{}),onRetryRender:vi.fn(async()=>{}),onRunVisualQa:vi.fn(async()=>{}),onRunFocusedVisualQa:vi.fn(async()=>{}),onCancelVisualQa:vi.fn(async()=>{}),onVisualQaRepair:vi.fn(async()=>{}),onRegenerate:vi.fn(async()=>{}),onCancelPlanning:vi.fn(async()=>{}),onCancelRender:vi.fn(async()=>{}),onCopyLegacyPrompt:vi.fn()};
const baseProps = {projectOpen:true,scenes:[scene],activeTask:null,legacyOpen:false,legacyPlanning:null,seedPrompt:"",runningTaskId:null,status:"Idle",renderActive:false,renderPercentage:null,renderElapsedMs:0,...callbacks};

describe("project AI chat", () => {
  it("shows category, language, and timer in the new-scene planning options", () => {
    render(<EditWorkspace {...baseProps}/>);
    fireEvent.click(screen.getByRole("button",{name:"Toggle planning options"}));
    expect(screen.getByRole("button",{name:"30s"})).toHaveClass("is-active");
    expect(screen.getByText("Timer")).toBeInTheDocument();
    expect(screen.getByText("Language")).toBeInTheDocument();
    expect(screen.getByRole("button",{name:"French"})).toHaveAttribute("aria-pressed","true");
    expect(screen.getByRole("button",{name:"English"})).toHaveAttribute("aria-pressed","false");
    expect(screen.queryByRole("button",{name:"Create"})).not.toBeInTheDocument();
    expect(screen.queryByRole("button",{name:"Modify"})).not.toBeInTheDocument();
    expect(screen.queryByLabelText("Reference template")).not.toBeInTheDocument();
    expect(screen.getByRole("button",{name:"Start scene task"})).toBeDisabled();
    expect(screen.queryByLabelText(/notes/i)).not.toBeInTheDocument();
    expect(screen.getByRole("button",{name:"Toggle plan mode"})).toHaveAttribute("aria-pressed","true");
    expect(screen.getByRole("button",{name:"Model: GPT-5.6 Sol"})).toBeInTheDocument();
    expect(screen.getByRole("button",{name:"Reasoning effort: Medium"})).toBeInTheDocument();
  });

  it("resolves a copied template reference code into the bounded task request", async () => {
    const onStart=vi.fn(async()=>{});
    const reference={id:"permutations-combinations",version:"1.0.0",title:"Permutations vs combinations",description:"Phased tree",category:"Math" as const,tags:["phases"],sceneClass:"PermutationsCombinations",manimVersion:"0.20.1",sourceHash:"a".repeat(64)};
    render(<EditWorkspace {...baseProps} onStart={onStart} referenceTemplates={[reference]}/>);
    fireEvent.click(screen.getByRole("button",{name:"Toggle planning options"}));
    fireEvent.change(screen.getByLabelText("Video category"),{target:{value:"Math"}});
    fireEvent.click(screen.getByRole("button",{name:"French"}));
    fireEvent.click(screen.getByRole("button",{name:"Model: GPT-5.6 Sol"}));
    fireEvent.click(screen.getByRole("button",{name:"Reasoning effort: Medium"}));
    fireEvent.change(screen.getByLabelText("Scene task prompt"),{target:{value:`@reference:${reference.id}\nExplain combinations`}});
    expect(screen.getByText(reference.title)).toBeInTheDocument();
    fireEvent.click(screen.getByRole("button",{name:"Start scene task"}));
    expect(onStart).toHaveBeenCalledWith({operation:"create",prompt:"Explain combinations",durationSeconds:30,videoCategory:"Math",outputLanguage:"French",referenceTemplateId:reference.id,model:"gpt-5.6-terra",reasoningEffort:"high",planMode:true});
  });

  it("starts from the saved Claude Code default and cycles only that engine's models", async () => {
    const onStart=vi.fn(async()=>{});
    render(<EditWorkspace {...baseProps} onStart={onStart} defaultModel="claude-sonnet" defaultReasoningEffort="low"/>);
    expect(screen.getByRole("button",{name:"Reasoning effort: Low"})).toBeInTheDocument();
    fireEvent.click(screen.getByRole("button",{name:"Model: Claude Sonnet"}));
    fireEvent.click(screen.getByRole("button",{name:"Model: Claude Opus"}));
    fireEvent.click(screen.getByRole("button",{name:"Model: Gemma 4 Visual QA"}));
    expect(screen.queryByRole("button",{name:/GPT-5\.6/})).not.toBeInTheDocument();
    fireEvent.change(screen.getByLabelText("Scene task prompt"),{target:{value:"Explain limits"}});
    fireEvent.click(screen.getByRole("button",{name:"Start scene task"}));
    expect(onStart).toHaveBeenCalledWith(expect.objectContaining({model:"claude-sonnet",reasoningEffort:"low"}));
  });

    it("keeps pinned Preview frames in Sol follow-up chat so a second moment can be attached", () => {
    const onStart=vi.fn(async()=>{});
    const proposal={proposalId:"proposal_1",rootProposalId:"proposal_1",taskId:"task_1",projectId:"project_1",sceneId:"scene_1",baseCodeHash:"a".repeat(64),proposedCodeHash:"b".repeat(64),sourceCode:"class ExistingScene(Scene): pass",className:"ExistingScene",summary:"Accepted",assumptions:[],attempt:0,status:"accepted" as const};
    const completed:SceneTask={...task,schemaVersion:4,operation:"modify",targetSceneId:"scene_1",status:"completed",approvalGates:{educational:"approved",production:"approved"},latestProposal:proposal,visualQaStatus:"idle"};
    const view = render(<EditWorkspace {...baseProps} activeTask={completed} currentPreviewTimeSeconds={4.25} onStart={onStart}/>);
    expect(screen.getByRole("button",{name:"Model: GPT-5.6 Sol"})).toBeInTheDocument();
    expect(screen.getByRole("button",{name:"Pin current preview frame"})).toBeEnabled();
    fireEvent.click(screen.getByRole("button",{name:"Pin current preview frame"}));
    expect(screen.getByText("00:04.250")).toBeInTheDocument();
    expect(screen.getByText("Pin another Preview frame for a second change.")).toBeInTheDocument();
    view.rerender(<EditWorkspace {...baseProps} activeTask={completed} currentPreviewTimeSeconds={8.1} onStart={onStart}/>);
    fireEvent.click(screen.getByRole("button",{name:"Pin current preview frame"}));
    expect(screen.getByText("00:04.250")).toBeInTheDocument();
    expect(screen.getByText("00:08.100")).toBeInTheDocument();
    fireEvent.change(screen.getByLabelText("Scene task prompt"),{target:{value:"Move the equation, then brighten the later label"}});
    fireEvent.click(screen.getByRole("button",{name:"Start scene task"}));
    expect(onStart).toHaveBeenCalledWith(expect.objectContaining({operation:"modify",prompt:"Move the equation, then brighten the later label",targetSceneId:"scene_1",model:"gpt-5.6-sol",visualFocusTimestampsMs:[4250,8100],planMode:false}));
  });

  it("offers Gemma as a visual role and pins the exact Preview moment without starting code generation", () => {
    const onStart=vi.fn(async()=>{});
    const onRunFocusedVisualQa=vi.fn(async()=>{});
    const proposal={proposalId:"proposal_1",rootProposalId:"proposal_1",taskId:"task_1",projectId:"project_1",sceneId:"scene_1",baseCodeHash:"a".repeat(64),proposedCodeHash:"b".repeat(64),sourceCode:"class ExistingScene(Scene): pass",className:"ExistingScene",summary:"Accepted",assumptions:[],attempt:0,status:"accepted" as const};
    const completed:SceneTask={...task,schemaVersion:4,operation:"modify",targetSceneId:"scene_1",status:"completed",approvalGates:{educational:"approved",production:"approved"},latestProposal:proposal,visualQaStatus:"idle"};
    render(<EditWorkspace {...baseProps} activeTask={completed} currentPreviewTimeSeconds={4.25} onStart={onStart} onRunFocusedVisualQa={onRunFocusedVisualQa}/>);
    fireEvent.click(screen.getByRole("button",{name:"Model: GPT-5.6 Sol"}));
    fireEvent.click(screen.getByRole("button",{name:"Model: GPT-5.6 Terra"}));
    expect(screen.getByRole("button",{name:"Model: Gemma 4 Visual QA"})).toBeInTheDocument();
    expect(screen.queryByRole("button",{name:/Reasoning effort/})).not.toBeInTheDocument();
    fireEvent.change(screen.getByLabelText("Scene task prompt"),{target:{value:"Move the equation above the circle here"}});
    expect(screen.getByRole("button",{name:"Run focused Visual QA"})).toBeDisabled();
    fireEvent.click(screen.getByRole("button",{name:"Pin current preview frame"}));
    expect(screen.getByText("00:04.250")).toBeInTheDocument();
    fireEvent.click(screen.getByRole("button",{name:"Run focused Visual QA"}));
    expect(onRunFocusedVisualQa).toHaveBeenCalledWith("task_1",4250,"Move the equation above the circle here");
    expect(onStart).not.toHaveBeenCalled();
  });
  it("inspects, explicitly confirms, replaces, and submits an approved LaTeX attachment", async()=>{
    const onStart=vi.fn(async()=>{});
    const approved={schemaVersion:1 as const,sourceId:"source_latex_abc",citationId:"SRC_LATEX_ABC",title:"lesson.tex",checksum:"a".repeat(64),byteSize:240,lineCount:12,storedRelativePath:`planning/approved-sources/${"a".repeat(64)}.tex`};
    vi.mocked(open).mockResolvedValueOnce("C:\\Docs\\bad.tex").mockResolvedValueOnce("C:\\Docs\\lesson.tex");
    vi.mocked(inspectLatexAttachment).mockResolvedValueOnce({valid:false,title:"bad.tex",checksum:null,byteSize:10,lineCount:1,preview:"",diagnostics:[{code:"LATEX_UNSAFE_COMMAND",message:"unsafe",line:1}]})
      .mockResolvedValueOnce({valid:true,title:"lesson.tex",checksum:"a".repeat(64),byteSize:240,lineCount:12,preview:"\\section{A}",diagnostics:[]});
    vi.mocked(approveLatexAttachment).mockResolvedValueOnce(approved);
    render(<EditWorkspace {...baseProps} onStart={onStart}/>);
    fireEvent.change(screen.getByLabelText("Scene task prompt"),{target:{value:"Explain the theorem"}});
    fireEvent.click(screen.getByRole("button",{name:"Attach LaTeX source"}));
    expect(await screen.findByText(/LATEX_UNSAFE_COMMAND/)).toBeInTheDocument();
    expect(screen.getByRole("button",{name:"Start scene task"})).toBeDisabled();
    fireEvent.click(screen.getByRole("button",{name:"Remove LaTeX attachment"}));
    fireEvent.click(screen.getByRole("button",{name:"Attach LaTeX source"}));
    fireEvent.click(await screen.findByRole("button",{name:"Confirm immutable LaTeX attachment"}));
    await waitFor(()=>expect(screen.getByText("lesson.tex / 12 lines")).toBeInTheDocument());
    fireEvent.click(screen.getByRole("button",{name:"Start scene task"}));
    expect(onStart).toHaveBeenCalledWith(expect.objectContaining({latexSourceRef:approved,prompt:"Explain the theorem",planMode:true}));
  });

  it("reconstructs the persisted attachment and ranked evidence before educational approval", async()=>{
    const withEvidence:SceneTask={...task,sourceRefs:[{schemaVersion:1,sourceId:"source_latex_abc",citationId:"SRC_LATEX_ABC",title:"lesson.tex",checksum:"a".repeat(64),byteSize:240,lineCount:12,storedRelativePath:`planning/approved-sources/${"a".repeat(64)}.tex`}],retrievalEvidenceRefs:[{bundleId:`evidence_${"b".repeat(24)}`,contentHash:"b".repeat(64)}]};
    vi.mocked(readTaskRetrievalEvidence).mockResolvedValueOnce({schemaVersion:1,bundleId:`evidence_${"b".repeat(24)}`,contentHash:"b".repeat(64),sourcePackRef:{artifactId:"source",revision:1,contentHash:"c".repeat(64)},query:"derivative",queryHash:"d".repeat(64),toolVersions:{extractor:"v1"},settings:{method:"lucene"},orderedChunks:[{rank:1,chunkId:"chunk_0001",sourceId:"source_latex_abc",citationId:"SRC_LATEX_ABC",sourceTitle:"lesson.tex",score:1.25,locator:{sectionPath:["Derivative"],startLine:8,endLine:12},excerpt:"The derivative is a local rate.",contentHash:"e".repeat(64)}]});
    render(<EditWorkspace {...baseProps} activeTask={withEvidence}/>);
    expect(screen.getByText("lesson.tex / 12 lines")).toBeInTheDocument();
    expect(await screen.findByText("Source evidence / 1 excerpts")).toBeInTheDocument();
    fireEvent.click(screen.getByText("Source evidence / 1 excerpts"));
    expect(screen.getByText(/lines 8-12/)).toBeInTheDocument();
    expect(screen.getByText(/BM25 1.250000/)).toBeInTheDocument();
  });
  it("infers Modify from a scene session and keeps its timer fixed", () => {
    const onStart=vi.fn(async()=>{});
    const completedTask:SceneTask={...task,operation:"modify",targetSceneId:"scene_1",status:"completed",approvalGates:{educational:"approved",production:"approved"}};
    const view = render(<EditWorkspace {...baseProps} activeTask={completedTask} sceneSessionId="scene_1" onStart={onStart}/>);
    fireEvent.click(screen.getByRole("button",{name:"Toggle planning options"}));
    expect(screen.getByText("12s")).toBeInTheDocument();
    expect(screen.getByText("kept from this scene")).toBeInTheDocument();
    expect(screen.getByText("Code-only follow-up")).toBeInTheDocument();
    expect(screen.queryByRole("button",{name:"Toggle plan mode"})).not.toBeInTheDocument();
    expect(screen.getByText("English (kept)")).toBeInTheDocument();
    expect(screen.queryByLabelText("Video category")).not.toBeInTheDocument();
    expect(screen.queryByRole("button",{name:"Attach LaTeX source"})).not.toBeInTheDocument();
    expect(screen.queryByLabelText("Attach scene")).not.toBeInTheDocument();
    fireEvent.change(screen.getByLabelText("Scene task prompt"),{target:{value:"Make it clearer"}});
    expect(screen.getByRole("button",{name:"Start scene task"})).toBeEnabled();
    fireEvent.click(screen.getByRole("button",{name:"Start scene task"}));
    expect(onStart).toHaveBeenCalledWith(expect.objectContaining({operation:"modify",prompt:"Make it clearer",targetSceneId:"scene_1"}));
    view.rerender(<EditWorkspace {...baseProps} activeTask={task} status="Educational review"/>);
    expect(screen.getByRole("button",{name:"Approve & continue"})).toBeEnabled();
    fireEvent.click(screen.getByText("Inspect educational plan"));
    expect(screen.getByRole("heading", { name: "Intent" })).toBeInTheDocument();
    expect(screen.getByLabelText("educational plan artifact")).toHaveValue("intent-brief");
  });

  it("keeps initial planning in the scene conversation and shows only code stages for a follow-up", () => {
    const initialTask:SceneTask={...task,taskId:"task_initial",runId:"task_initial",operation:"create",targetSceneId:"scene_1",status:"completed",approvalGates:{educational:"approved",production:"approved"}};
    const followUpTask:SceneTask={...task,taskId:"task_follow_up",runId:"task_follow_up",operation:"modify",workflowMode:"code-follow-up",parentTaskId:"task_initial",planningSourceTaskId:"task_initial",prompt:'Replace the title with "Tangent line"',targetSceneId:"scene_1",status:"waitingCodeReview",approvalGates:{educational:"approved",production:"approved"},artifacts:{},latestProposal:{proposalId:"proposal_follow_up",rootProposalId:"proposal_follow_up",taskId:"task_follow_up",projectId:"project_1",sceneId:"scene_1",baseCodeHash:"a".repeat(64),proposedCodeHash:"b".repeat(64),sourceCode:"class ExistingScene(Scene): pass",className:"ExistingScene",summary:"Changed only the title.",assumptions:[],attempt:0,status:"needs_review"}};
    render(<EditWorkspace {...baseProps} activeTask={followUpTask} sceneSessionId="scene_1" sceneTaskHistory={[initialTask,followUpTask]}/>);
    expect(screen.getByText("Explain derivatives")).toBeInTheDocument();
    expect(screen.getByText("Initial approved planning")).toBeInTheDocument();
    expect(screen.getByText('Replace the title with "Tangent line"')).toBeInTheDocument();
    expect(screen.queryByLabelText("Task workflow progress")).not.toBeInTheDocument();
    expect(screen.getByRole("button",{name:/Accept & render/})).toBeEnabled();
  });

  it("keeps the Modify composer available when Preview is ready before task history refreshes", () => {
    const staleRenderingTask:SceneTask={...task,operation:"create",targetSceneId:"scene_1",status:"rendering"};
    render(<EditWorkspace {...baseProps} activeTask={staleRenderingTask} sceneSessionId="scene_1" renderActive={false}/>);
    expect(screen.getByLabelText("Scene task prompt")).toHaveAttribute("placeholder","Message Existing…");
    fireEvent.change(screen.getByLabelText("Scene task prompt"),{target:{value:"Slow down the final explanation"}});
    expect(screen.getByRole("button",{name:"Start scene task"})).toBeEnabled();
  });

  it("shows real indeterminate AI activity without a fabricated percentage", () => {
    const planningTask = {...task,status:"planningEducational" as const,latestJobId:"planning_1"};
    render(<EditWorkspace {...baseProps} activeTask={planningTask} runningTaskId="task_1" status="Checking educational artifacts" reasoningTrace={["Starting the bounded AI task","Organizing the learning goal","Checking educational artifacts"]}/>);
    expect(screen.getByText("Building the educational plan")).toBeInTheDocument();
    expect(screen.getByText("Checking educational artifacts")).toBeInTheDocument();
    expect(screen.getByText("Thinking")).toBeInTheDocument();
    expect(screen.getByText("Organizing the learning goal")).toBeInTheDocument();
    expect(screen.queryByText(/private chain-of-thought is not captured/i)).not.toBeInTheDocument();
    expect(screen.getByRole("button",{name:/Stop generation/})).toBeEnabled();
    expect(screen.queryByRole("progressbar")).not.toBeInTheDocument();
  });

  it("offers a visual-planning retry when validation fails before Manim runs", () => {
    const failedTask:SceneTask={...task,status:"failed",approvalGates:{educational:"approved",production:"pending"},diagnostics:[{code:"AREA_BOUNDS_INVALID",message:"Area header_area is outside the project safe frame.",createdAt:"2026-08-13T00:00:00Z"}]};
    render(<EditWorkspace {...baseProps} activeTask={failedTask}/>);
    expect(screen.getByText("Planning output was rejected before Manim ran.")).toBeInTheDocument();
    fireEvent.click(screen.getByRole("button",{name:/Retry visual planning/}));
    expect(callbacks.onRegenerate).toHaveBeenCalledWith("task_1","style-charter");
  });

  it("shows render percentage only when the render event supplies it", () => {
    render(<EditWorkspace {...baseProps} activeTask={{...task,status:"rendering"}} renderActive renderPercentage={42} renderElapsedMs={3500}/>);
    expect(screen.getByRole("progressbar")).toHaveValue(42);
    expect(screen.getByText(/3.5s/)).toBeInTheDocument();
  });

  it("keeps code proposals behind explicit acceptance or rejection without embedding Manim source", () => {
    const proposalTask: SceneTask = {...task,operation:"modify",targetSceneId:"scene_1",status:"waitingCodeReview",latestProposal:{proposalId:"proposal_1",rootProposalId:"proposal_1",taskId:"task_1",projectId:"project_1",sceneId:"scene_1",baseCodeHash:"a".repeat(64),proposedCodeHash:"b".repeat(64),sourceCode:"class Revised(Scene): pass",className:"Revised",summary:"Clarifies the labels",assumptions:[],attempt:0,status:"needs_review"}};
    render(<EditWorkspace {...baseProps} activeTask={proposalTask} status="Code review"/>);
    expect(screen.getByText("Clarifies the labels")).toBeInTheDocument();
    expect(screen.queryByLabelText("Code diff")).not.toBeInTheDocument();
    expect(screen.queryByText("class Revised(Scene): pass")).not.toBeInTheDocument();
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
    fireEvent.click(screen.getByRole("button",{name:"Retry preview render"}));
    expect(callbacks.onRetryRender).toHaveBeenCalledWith("task_1");
  });

  it("shows explicit Visual QA actions and grounded issue evidence for a successful preview", () => {
    const proposal={proposalId:"proposal_1",rootProposalId:"proposal_1",taskId:"task_1",projectId:"project_1",sceneId:"scene_1",baseCodeHash:"a".repeat(64),proposedCodeHash:"b".repeat(64),sourceCode:"class ExistingScene(Scene): pass",className:"ExistingScene",summary:"Accepted",assumptions:[],attempt:0,status:"accepted" as const};
    const frames=Array.from({length:8},(_,index)=>({frameId:`frame_0${index+1}`,timestampMs:500+index*1000,relativePath:`planning/tasks/task_1/visual-qa/visualqa_one/frames/frame_0${index+1}.png`,sha256:"c".repeat(64)}));
    const completed:SceneTask={...task,schemaVersion:4,operation:"modify",targetSceneId:"scene_1",status:"completed",latestProposal:proposal,visualQaStatus:"issues_found",latestVisualQaRunId:"visualqa_one",latestVisualQa:{schemaVersion:1,runId:"visualqa_one",critiqueId:"critique_one",taskId:"task_1",sceneId:"scene_1",status:"issues_found",acceptedCodeHash:"b".repeat(64),previewRenderHash:"d".repeat(64),planningSourceHash:"e".repeat(64),frames,critique:{verdict:"needs_correction",summary:"The equation overlaps the circle.",issues:[{issueId:"issue_overlap",category:"overlap",severity:"high",confidence:"high",frameIds:["frame_03"],description:"The equation covers the circle.",suggestion:"Move the equation upward."}]},producer:{adapter:"openrouter",model:"google/gemma-4-26b-a4b-it:free",promptTemplateVersion:"visual-qa-v1"},createdAt:"2026-08-14T00:00:00Z",completedAt:"2026-08-14T00:00:02Z"},repairAttempts:0};
    render(<EditWorkspace {...baseProps} activeTask={completed}/>);
    expect(screen.getByText("The equation overlaps the circle.")).toBeInTheDocument();
    expect(screen.getAllByText(/frame_03/).length).toBeGreaterThan(0);
    fireEvent.click(screen.getByRole("button",{name:/Run Visual QA/}));
    fireEvent.click(screen.getByRole("button",{name:/Create reviewed fix proposal/}));
    expect(callbacks.onRunVisualQa).toHaveBeenCalledWith("task_1");
    expect(callbacks.onVisualQaRepair).toHaveBeenCalledWith("task_1","critique_one");
  });

  it("hides resolved render diagnostics on a completed Preview and keeps the Visual QA error on its card", () => {
    const proposal={proposalId:"proposal_1",rootProposalId:"proposal_1",taskId:"task_1",projectId:"project_1",sceneId:"scene_1",baseCodeHash:"a".repeat(64),proposedCodeHash:"b".repeat(64),sourceCode:"class ExistingScene(Scene): pass",className:"ExistingScene",summary:"Accepted",assumptions:[],attempt:0,status:"accepted" as const};
    const completed:SceneTask={...task,schemaVersion:4,operation:"modify",targetSceneId:"scene_1",status:"completed",latestProposal:proposal,visualQaStatus:"inconclusive",latestVisualQaRunId:"visualqa_one",latestVisualQa:{schemaVersion:1,runId:"visualqa_one",critiqueId:"critique_one",taskId:"task_1",sceneId:"scene_1",status:"inconclusive",acceptedCodeHash:"b".repeat(64),previewRenderHash:"d".repeat(64),planningSourceHash:"e".repeat(64),frames:[],producer:{adapter:"openrouter",model:"google/gemma-4-26b-a4b-it:free",promptTemplateVersion:"visual-qa-v2-exact-moment"},error:{category:"VISUAL_CRITIC_RESPONSE_INVALID",message:"The critic response omitted structured content."},createdAt:"2026-08-15T00:00:00Z",completedAt:"2026-08-15T00:00:02Z"},repairAttempts:0,diagnostics:[{code:"LATEX_ERROR",message:"Manim could not render the scene.",createdAt:"2026-08-15T00:00:00Z"},{code:"VISUAL_CRITIC_RATE_LIMITED",message:"OpenRouter returned HTTP 429.",createdAt:"2026-08-15T00:00:01Z"}]};
    render(<EditWorkspace {...baseProps} activeTask={completed}/>);
    expect(screen.getByText("Playable preview is ready.")).toBeInTheDocument();
    expect(screen.getByText(/omitted structured content/)).toBeInTheDocument();
    expect(screen.queryByText(/LATEX_ERROR/)).not.toBeInTheDocument();
    expect(screen.queryByText(/Technical diagnostics/)).not.toBeInTheDocument();
  });

  it("expands project folders and selects scene chats from the main sidebar", () => {
    const onOpenRecent=vi.fn();
    const onNewChat=vi.fn();
    const onSelectScene=vi.fn();
    const onDeleteScene=vi.fn();
    const onDeleteTask=vi.fn();
    const sceneTask:SceneTask={...task,operation:"modify",targetSceneId:"scene_1",status:"completed"};
    const olderTask:SceneTask={...sceneTask,taskId:"task_older",runId:"task_older",createdAt:"2026-08-04T00:00:00Z",updatedAt:"2026-08-04T00:00:00Z"};
    const view=render(<ProjectSidebar activeProject="Physics" activePath={"C:\\Projects\\Physics"} activeSceneId="scene_1" activeTaskId="task_1" rendererReady projectOpen templatesActive={false} recentPaths={["C:\\Projects\\Physics","C:\\Projects\\Biology"]} scenes={[scene]} tasks={[sceneTask,olderTask]} activeWorkTaskIds={[]} legacyAvailable legacyOpen={false} onCreateProject={vi.fn()} onOpenProject={vi.fn()} onOpenTemplates={vi.fn()} onOpenRecent={onOpenRecent} onNewChat={onNewChat} onSelectScene={onSelectScene} onDeleteScene={onDeleteScene} onDeleteTask={onDeleteTask} onSelectTask={vi.fn()} onSelectLegacy={vi.fn()}/>);

    const physics=screen.getByRole("button",{name:"Physics"});
    expect(physics).toHaveAttribute("aria-expanded","true");
    expect(view.container.querySelector(".project-folder-row .lucide-folder-open")).toBeInTheDocument();
    expect(screen.getByText("Existing")).toBeInTheDocument();
    expect(screen.getByRole("button",{name:"Open Existing"})).toBeInTheDocument();
    fireEvent.click(screen.getByText("Existing").closest("button")!);
    expect(onSelectScene).toHaveBeenCalledWith("scene_1","task_1");
    fireEvent.click(screen.getByRole("button",{name:"Delete Existing"}));
    expect(onDeleteScene).toHaveBeenCalledWith("scene_1");
    expect(onSelectScene).toHaveBeenCalledTimes(1);
    fireEvent.click(screen.getByText("New scene chat").closest("button")!);
    expect(onNewChat).toHaveBeenCalled();

    fireEvent.click(physics);
    expect(physics).toHaveAttribute("aria-expanded","false");
    expect(view.container.querySelector(".project-folder-row .lucide-folder")).toBeInTheDocument();
    fireEvent.click(screen.getByRole("button",{name:"Biology"}));
    expect(onOpenRecent).toHaveBeenCalledWith("C:\\Projects\\Biology");
  });

  it("opens Sequence from Play without collapsing the folder and names Trash as recents removal", () => {
    const onOpenSequence=vi.fn();
    const onRemoveProject=vi.fn();
    const view=render(<ProjectSidebar activeProject="Physics" activePath={"C:\\Projects\\Physics"} activeSceneId="scene_1" activeTaskId="task_1" rendererReady projectOpen templatesActive={false} recentPaths={["C:\\Projects\\Physics"]} scenes={[scene]} tasks={[]} activeWorkTaskIds={[]} legacyAvailable={false} legacyOpen={false} onCreateProject={vi.fn()} onOpenProject={vi.fn()} onOpenTemplates={vi.fn()} onOpenSequence={onOpenSequence} onRemoveProject={onRemoveProject} onOpenRecent={vi.fn()} onNewChat={vi.fn()} onSelectScene={vi.fn()} onDeleteScene={vi.fn()} onDeleteTask={vi.fn()} onSelectTask={vi.fn()} onSelectLegacy={vi.fn()}/>);
    const physics=screen.getByRole("button",{name:"Physics"});
    expect(physics).toHaveAttribute("aria-expanded","true");
    fireEvent.click(screen.getByRole("button",{name:"Open sequence layout"}));
    expect(onOpenSequence).toHaveBeenCalled();
    expect(physics).toHaveAttribute("aria-expanded","true");
    expect(view.container.querySelector(".project-folder-row .lucide-folder-open")).toBeInTheDocument();
    expect(screen.getByRole("button",{name:"Remove Physics from Studio"})).toHaveAttribute("title","Remove from Studio");
    fireEvent.click(screen.getByRole("button",{name:"Remove Physics from Studio"}));
    expect(onRemoveProject).toHaveBeenCalledWith("C:\\Projects\\Physics");
  });

  it("orders project chats newest-created-first and truncates long titles before actions", () => {
    const longTitle="A very long explanation of gravitational potential energy and reference frames";
    const newerScene={...scene,id:"scene_2",title:longTitle,createdAt:"2026-08-01T00:00:00Z"};
    const olderSceneTask:SceneTask={...task,taskId:"task_old",runId:"task_old",operation:"modify",targetSceneId:"scene_1",createdAt:"2026-08-05T00:00:00Z",updatedAt:"2026-08-13T00:00:00Z"};
    const newerSceneTask:SceneTask={...task,taskId:"task_new",runId:"task_new",operation:"modify",targetSceneId:"scene_2",createdAt:"2026-08-07T00:00:00Z",updatedAt:"2026-08-07T00:00:00Z"};
    const middleDraftTask:SceneTask={...task,taskId:"task_draft",runId:"task_draft",targetSceneId:"scene_draft",prompt:"Middle draft chat",createdAt:"2026-08-06T00:00:00Z",updatedAt:"2026-08-06T00:00:00Z"};
    const onDeleteTask=vi.fn();
    const view=render(<ProjectSidebar activeProject="Physics" activePath={"C:\\Projects\\Physics"} activeSceneId="scene_1" activeTaskId={null} recentPaths={[]} scenes={[scene,newerScene]} tasks={[olderSceneTask,newerSceneTask,middleDraftTask]} activeWorkTaskIds={[]} legacyAvailable={false} legacyOpen={false} onCreateProject={vi.fn()} onOpenProject={vi.fn()} onOpenRecent={vi.fn()} onNewChat={vi.fn()} onSelectScene={vi.fn()} onDeleteScene={vi.fn()} onDeleteTask={onDeleteTask} onSelectTask={vi.fn()} onSelectLegacy={vi.fn()}/>);

    expect(Array.from(view.container.querySelectorAll(".scene-chat-title"),node=>node.textContent)).toEqual([longTitle,"Middle draft chat","Existing"]);
    expect(screen.getByRole("button",{name:`Open ${longTitle}`})).toHaveAttribute("title",longTitle);
    expect(screen.getByText(longTitle)).toHaveClass("scene-chat-title");
    expect(screen.getByRole("button",{name:`Delete ${longTitle}`})).toBeInTheDocument();
    fireEvent.click(screen.getByRole("button",{name:"Delete Middle draft chat"}));
    expect(onDeleteTask).toHaveBeenCalledWith("task_draft");
    expect(screen.queryByText("Academia Studio")).not.toBeInTheDocument();
  });

  it("keeps the draft-chat trash icon visible but disabled during active work", () => {
    const activeDraft:SceneTask={...task,taskId:"task_active",runId:"task_active",targetSceneId:"scene_draft",prompt:"Active draft chat",status:"planningEducational"};
    render(<ProjectSidebar activeProject="Physics" activePath={"C:\\Projects\\Physics"} activeSceneId="scene_1" activeTaskId={null} recentPaths={[]} scenes={[scene]} tasks={[activeDraft]} activeWorkTaskIds={[]} legacyAvailable={false} legacyOpen={false} onCreateProject={vi.fn()} onOpenProject={vi.fn()} onOpenRecent={vi.fn()} onNewChat={vi.fn()} onSelectScene={vi.fn()} onDeleteScene={vi.fn()} onDeleteTask={vi.fn()} onSelectTask={vi.fn()} onSelectLegacy={vi.fn()}/>);

    expect(screen.getByRole("button",{name:"Delete Active draft chat"})).toBeDisabled();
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

  it("renders phased scene, area, and resource review tables", () => {
    const productionTask: SceneTask = {...task,status:"waitingProductionApproval",artifacts:{...task.artifacts,
      storyboard:{artifactId:"story",artifactType:"storyboard",revision:1,status:"needs_review",contentHash:"b".repeat(64),content:{scenes:[{sceneId:"scene_new",title:"Combinations"}]}},
      "scene-spec":{artifactId:"spec",artifactType:"scene-spec",revision:1,status:"needs_review",contentHash:"c".repeat(64),content:{
        phases:[{phaseNumber:1,name:"Introduction",durationSeconds:4,description:"Pose the question"}],
        areas:[{id:"center",name:"Center",content:"Tree diagram",notes:"Nodes and edges"}],
        timeline:[{step:1,motionRecipe:"field-reconfiguration",lifecycle:"transform",relationship:"Field follows charge position"}],
        resources:{manimVersion:"0.20.1",requiresLatex:true,typographyRoles:["headline","mathPrimary"],assets:[],runtimeCapabilities:["manim-physics"]}
      }}
    }};
    render(<EditWorkspace {...baseProps} activeTask={productionTask}/>);
    expect(screen.getByText("Introduction")).toBeInTheDocument();
    expect(screen.getAllByText("Tree diagram").length).toBeGreaterThan(0);
    expect(screen.getAllByText("field-reconfiguration").length).toBeGreaterThan(0);
    expect(screen.getByText(/Runtime: manim-physics/)).toBeInTheDocument();
    expect(screen.getAllByText(/Manim 0.20.1/).length).toBeGreaterThan(0);
    expect(screen.getByText("Inspect phases, areas, and motion")).toBeInTheDocument();
  });

  it("inspects educational artifacts as readable sections instead of a JSON editor", () => {
    const educational: SceneTask = {...task, artifacts:{
      "intent-brief":{...task.artifacts["intent-brief"], content:{coreClaim:"A derivative is instantaneous slope.",audience:"Beginners",language:"en",durationSeconds:30,learningObjectives:["Understand slope"],priorKnowledge:["Coordinates"],scopeIn:["Secant to tangent"],scopeOut:["Epsilon-delta"]}},
      "source-pack":{artifactId:"sources",artifactType:"source-pack",revision:1,status:"needs_review",contentHash:"b".repeat(64),content:{entries:[{sourceId:"source_prompt",kind:"user-prompt",title:"Lesson request",citationId:"SRC_PROMPT",approvedForUse:true,text:"Explain derivatives visually."}]}},
      "knowledge-map":{artifactId:"map",artifactType:"knowledge-map",revision:1,status:"needs_review",contentHash:"c".repeat(64),content:{target:"Interpret the derivative as instantaneous slope.",nodes:[{id:"average_slope",name:"Average slope",whyNeeded:"A secant is the measurable start.",depth:1,assumed:false,visualSeed:"Two points joined by a secant."},{id:"instant_slope",name:"Instantaneous slope",whyNeeded:"This is the target interpretation.",depth:0,assumed:false,visualSeed:"The secant becomes tangent."}],edges:[["average_slope","instant_slope"]],spine:["average_slope","instant_slope"]}},
      curriculum:{artifactId:"curriculum",artifactType:"curriculum",revision:1,status:"needs_review",contentHash:"d".repeat(64),content:{throughLine:"Start from an average, then shrink the interval.",acts:[{actNumber:1,title:"Measure change",openingQuestion:"How steep is the curve between two points?",teachesNodeId:"average_slope",objective:"Recognize a secant.",headline:"Two points reveal average change.",estimatedSeconds:12},{actNumber:2,title:"Shrink the interval",openingQuestion:"What happens when the points meet?",teachesNodeId:"instant_slope",objective:"Connect the limit to the tangent.",headline:"Instantaneous change appears.",estimatedSeconds:18}]}},
      "math-dossier":{artifactId:"math",artifactType:"math-dossier",revision:1,status:"needs_review",contentHash:"e".repeat(64),content:{claims:[{id:"claim_derivative",statement:"The derivative is the limit of average rates.",citationIds:["SRC_PROMPT"]}],formulas:[{id:"formula_difference_quotient",latexParts:["f'(x)","=","\\\\lim_{h\\\\to 0}"],plainMeaning:"Smaller intervals approach the tangent slope.",derivation:"Start from the secant slope.",citationIds:["SRC_PROMPT"]}],symbols:[{symbol:"h",meaning:"The shrinking interval",color:"#D97757",units:"input units"}],commonMisconceptions:["The interval becomes zero inside the quotient."]}}
    }};
    render(<EditWorkspace {...baseProps} activeTask={educational}/>);
    fireEvent.click(screen.getByText("Inspect educational plan"));
    expect(screen.getByText("A derivative is instantaneous slope.")).toBeInTheDocument();
    expect(screen.getByText("Lesson request")).toBeInTheDocument();
    expect(screen.getAllByText("SRC_PROMPT").length).toBeGreaterThan(0);
    expect(screen.getByRole("heading", { name: "Knowledge path" })).toBeInTheDocument();
    expect(screen.getByText("Average slope")).toBeInTheDocument();
    expect(screen.getByText("Start from an average, then shrink the interval.")).toBeInTheDocument();
    expect(screen.getByText("How steep is the curve between two points?")).toBeInTheDocument();
    expect(screen.getByText("The derivative is the limit of average rates.")).toBeInTheDocument();
    expect(screen.getByText("The shrinking interval")).toBeInTheDocument();
    expect(screen.queryByRole("textbox", { name: "educational plan planning JSON" })).not.toBeInTheDocument();
    fireEvent.click(screen.getByText("Technical JSON"));
    expect(screen.getByLabelText("educational plan planning JSON")).toHaveTextContent("intent-brief");
  });

  it("inspects production theme, storyboard, and canvas without replacing the motion tables", () => {
    const productionTask: SceneTask = {...task,status:"waitingProductionApproval",artifacts:{...task.artifacts,
      "style-charter":{artifactId:"style",artifactType:"style-charter",revision:1,status:"needs_review",contentHash:"s".repeat(64),content:{typography:{fontFamily:"Inter",headlineSize:48,bodySize:28,mathSize:40},palette:{background:"#0C0C0B",text:"#FAF9F5",accents:["#D97757"],tokens:[{id:"primary",label:"Primary",color:"#D97757"}]},composition:{density:"balanced",maxDominantObjects:1},motionGrammar:{recipes:["parameter-morph","reading-hold"],holdSeconds:1.8},accessibility:["Do not rely on color alone."]}},
      storyboard:{artifactId:"story",artifactType:"storyboard",revision:1,status:"needs_review",contentHash:"b".repeat(64),content:{scenes:[{sceneId:"scene_new",title:"Combinations",actNumbers:[1,2],shots:[{shotId:"shot_001",verb:"transform",description:"Move the second point toward the first.",seconds:12,formulaId:"formula_difference_quotient",citationIds:["SRC_NOTES"]}]}]}},
      "scene-spec":{artifactId:"spec",artifactType:"scene-spec",revision:1,status:"needs_review",contentHash:"c".repeat(64),content:{
        sceneClass:"MovingCameraScene",
        phases:[{phaseNumber:1,name:"Introduction",durationSeconds:4,description:"Pose the question"}],
        areas:[{id:"center",name:"Center",content:"Tree diagram",notes:"Nodes and edges",bounds:{xMin:0.2,xMax:0.8,yMin:0.15,yMax:0.85},objectIds:["tree"]}],
        objects:[{id:"tree",kind:"VGroup",styleRole:"focal",specification:{}}],
        timeline:[{step:1,motionRecipe:"field-reconfiguration",lifecycle:"transform",relationship:"Field follows charge position"}],
        acceptanceChecks:["The final line is tangent at the fixed point."],
        resources:{manimVersion:"0.20.1",requiresLatex:true,typographyRoles:["headline","mathPrimary"],assets:[],runtimeCapabilities:["manim-physics"]}
      }}
    }};
    render(<EditWorkspace {...baseProps} activeTask={productionTask}/>);
    expect(screen.getByText("Inspect phases, areas, and motion")).toBeInTheDocument();
    fireEvent.click(screen.getByText("Inspect production plan"));
    expect(screen.getByRole("heading", { name: "Theme" })).toBeInTheDocument();
    expect(screen.getByText("parameter-morph")).toBeInTheDocument();
    expect(screen.getByText("Move the second point toward the first.")).toBeInTheDocument();
    expect(screen.getByLabelText("Canvas areas")).toBeInTheDocument();
    expect(screen.getByText("The final line is tangent at the fixed point.")).toBeInTheDocument();
    expect(screen.getAllByText("Introduction").length).toBe(1);
  });

  it("asks plan-mode questions on the same task before generating artifacts", async () => {
    const onAnswerInterview=vi.fn(async()=>{});
    const onFinishInterview=vi.fn(async()=>{});
    const interviewTask:SceneTask={...task,planMode:true,status:"waitingInterview",interview:{schemaVersion:1,round:1,status:"waiting_user",questions:[{id:"q_phases",topic:"phases",prompt:"How should the scene be phased?",choices:["Three phases, graph on the left.","One continuous take."]}],answers:[]}};
    render(<EditWorkspace {...baseProps} activeTask={interviewTask} onAnswerInterview={onAnswerInterview} onFinishInterview={onFinishInterview}/>);
    expect(screen.getByText("How should the scene be phased?")).toBeInTheDocument();
    expect(screen.queryByLabelText("Task workflow progress")).not.toBeInTheDocument();
    fireEvent.click(screen.getByRole("button",{name:"Three phases, graph on the left."}));
    fireEvent.click(screen.getByRole("button",{name:"Submit answer"}));
    expect(onAnswerInterview).toHaveBeenCalledWith("task_1","Three phases, graph on the left.","q_phases");
    fireEvent.click(screen.getByRole("button",{name:"Skip questions"}));
    await waitFor(()=>expect(onFinishInterview).toHaveBeenCalledWith("task_1",true));
    fireEvent.click(screen.getByRole("button",{name:"Generate plan"}));
    await waitFor(()=>expect(onFinishInterview).toHaveBeenCalledWith("task_1",false));
  });

  it("persists each plan-mode answer immediately on the same task", () => {
    const onAnswerInterview=vi.fn(async()=>{});
    const interviewTask:SceneTask={...task,planMode:true,status:"waitingInterview",interview:{schemaVersion:1,round:1,status:"waiting_user",questions:[{id:"q_phases",topic:"phases",prompt:"How should the scene be phased?",choices:["Three beats"]},{id:"q_areas",topic:"areas",prompt:"Where should the graph live?",choices:["Left of the title"]}],answers:[]}};
    render(<EditWorkspace {...baseProps} activeTask={interviewTask} onAnswerInterview={onAnswerInterview}/>);
    fireEvent.click(screen.getByRole("button",{name:"Three beats"}));
    fireEvent.click(screen.getByRole("button",{name:"Submit answer"}));
    expect(onAnswerInterview).toHaveBeenCalledWith("task_1","Three beats","q_phases");
    expect(screen.getByText("Where should the graph live?")).toBeInTheDocument();
    fireEvent.click(screen.getByRole("button",{name:"Left of the title"}));
    fireEvent.click(screen.getByRole("button",{name:"Submit answer"}));
    expect(onAnswerInterview).toHaveBeenCalledWith("task_1","Left of the title","q_areas");
  });

  it("keeps earlier scene-task prompts and interview answers in the conversation", () => {
    const historyTask:SceneTask={...task,taskId:"task_0",createdAt:"2026-08-16T00:00:00Z",prompt:"Explain slope",interview:{schemaVersion:1,round:1,status:"ready_to_generate",questions:[{id:"q_phases",topic:"phases",prompt:"How many phases?",choices:[]}],answers:[{questionId:"q_phases",text:"Three phases.",createdAt:"2026-08-16T00:01:00Z"}]}};
    const followUp:SceneTask={...task,taskId:"task_1",prompt:"Make the title larger",workflowMode:"code-follow-up"};
    render(<EditWorkspace {...baseProps} activeTask={followUp} sceneTaskHistory={[historyTask,followUp]}/>);
    expect(screen.getByText("Explain slope")).toBeInTheDocument();
    expect(screen.getByText("How many phases?")).toBeInTheDocument();
    expect(screen.getByText("Three phases.")).toBeInTheDocument();
    expect(screen.getByText("Make the title larger")).toBeInTheDocument();
  });

  it("keeps project theming out of global Settings", () => {
    render(<SettingsWorkspace aspectRatio="16:9" exportWidth={1920} exportHeight={1080} exportFps={30} doctor={null} execution={null}
      onCheckCodex={vi.fn()} onAspectRatioChange={vi.fn()} onExportQualityChange={vi.fn()} onExportFpsChange={vi.fn()}/>);
    expect(screen.queryByText("Project theme")).not.toBeInTheDocument();
    expect(screen.queryByRole("button",{name:"Activate immutable revision"})).not.toBeInTheDocument();
  });

  it("shows a pass or fail icon with the engine check result", async () => {
    const ready = {available:true,ready:true,adapter:"codex-cli" as const,binary:"codex",version:"0.146.0",versionSupported:true,authenticated:true,authMethod:"chatgpt",missingFeatures:[],model:"gpt-5.6-sol" as const,message:"Codex CLI is ready for Phase 5 planning.",manualCommands:[]};
    let finish: () => void = () => undefined;
    const onCheckCodex = vi.fn(() => new Promise<void>((resolve) => { finish = resolve; }));
    const props = {aspectRatio:"16:9" as const,exportWidth:1920,exportHeight:1080,exportFps:30,execution:null,onCheckCodex,onAspectRatioChange:vi.fn(),onExportQualityChange:vi.fn(),onExportFpsChange:vi.fn()};
    const view = render(<SettingsWorkspace {...props} doctor={null}/>);
    expect(screen.queryByRole("status")).not.toBeInTheDocument();
    fireEvent.click(screen.getByRole("button",{name:/Check Codex/}));
    expect(await screen.findByRole("button",{name:/Checking Codex/})).toBeDisabled();
    view.rerender(<SettingsWorkspace {...props} doctor={ready}/>);
    finish();
    expect(await screen.findByLabelText("Check passed")).toBeInTheDocument();
    expect(screen.getByRole("status")).toHaveTextContent("Codex CLI is ready");
    const failing = vi.fn(async () => { throw new Error("Renderer agent is not running."); });
    view.rerender(<SettingsWorkspace {...props} doctor={ready} onCheckCodex={failing}/>);
    fireEvent.click(screen.getByRole("button",{name:/Check Codex/}));
    expect(await screen.findByLabelText("Check failed")).toBeInTheDocument();
    expect(screen.getByRole("status")).toHaveTextContent("Renderer agent is not running.");
  });

  it("saves a Claude Code engine default and checks its own CLI", async () => {
    const onSaveAppSettings = vi.fn(async()=>{});
    const onCheckClaudeCode = vi.fn(async()=>{});
    const onCheckCodex = vi.fn(async()=>{});
    render(<SettingsWorkspace aspectRatio="16:9" exportWidth={1920} exportHeight={1080} exportFps={30} doctor={null} execution={null}
      appSettings={{schemaVersion:1,engine:"codex-cli",model:"gpt-5.6-sol",reasoningEffort:"medium"}}
      claudeDoctor={{available:true,ready:false,adapter:"claude-code-cli",binary:"claude",version:"2.1.270",versionSupported:true,authenticated:false,authMethod:null,missingFeatures:[],model:"claude-sonnet",message:"Claude Code is not authenticated.",manualCommands:["claude auth login"]}}
      onSaveAppSettings={onSaveAppSettings} onCheckClaudeCode={onCheckClaudeCode} onCheckCodex={onCheckCodex} onAspectRatioChange={vi.fn()} onExportQualityChange={vi.fn()} onExportFpsChange={vi.fn()}/>);
    expect(screen.getByRole("button",{name:"Save engine default"})).toBeDisabled();
    fireEvent.click(screen.getByRole("button",{name:"Use Claude Code CLI"}));
    expect(screen.getByLabelText("Default model")).toHaveValue("claude-sonnet");
    expect(screen.getByText("Claude Code is not authenticated.")).toBeInTheDocument();
    fireEvent.change(screen.getByLabelText("Default model"),{target:{value:"claude-opus"}});
    fireEvent.change(screen.getByLabelText("Default effort"),{target:{value:"high"}});
    fireEvent.click(screen.getByRole("button",{name:/Check Claude Code/}));
    expect(onCheckClaudeCode).toHaveBeenCalled();
    expect(onCheckCodex).not.toHaveBeenCalled();
    fireEvent.click(screen.getByRole("button",{name:"Save engine default"}));
    await waitFor(()=>expect(onSaveAppSettings).toHaveBeenCalledWith({schemaVersion:1,engine:"claude-code-cli",model:"claude-opus",reasoningEffort:"high"}));
  });

  it("probes the selected Settings model without starting Visual QA", async () => {
    const onProbeModel = vi.fn(async (model: string) => ({ok:true, model, adapter:model.startsWith("gpt-")?"codex-cli" as const:"openrouter" as const, configured:true, message:"Codex CLI is ready for Phase 5 planning.", latencyMs:12, replyPreview:null}));
    render(<SettingsWorkspace aspectRatio="16:9" exportWidth={1920} exportHeight={1080} exportFps={30} doctor={null} execution={null}
      critic={{configured:true,model:"google/gemma-4-26b-a4b-it:free",experimental:true,message:"ready"}}
      onProbeModel={onProbeModel} onCheckCodex={vi.fn()} onAspectRatioChange={vi.fn()} onExportQualityChange={vi.fn()} onExportFpsChange={vi.fn()}/>);
    expect(screen.getByRole("button",{name:"Select Gemma 4 Visual QA"})).toHaveAttribute("aria-pressed","true");
    fireEvent.click(screen.getByRole("button",{name:"Select GPT-5.6 Terra"}));
    fireEvent.click(screen.getByRole("button",{name:"Test model"}));
    await waitFor(()=>expect(onProbeModel).toHaveBeenCalledWith("gpt-5.6-terra"));
    expect(screen.getByText(/Codex CLI is ready for Phase 5 planning/)).toBeInTheDocument();
    expect(screen.queryByText(/sk-or-/)).not.toBeInTheDocument();
  });
});
