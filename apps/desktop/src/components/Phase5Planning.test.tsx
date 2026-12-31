import { fireEvent, render, screen, waitFor, within } from "@testing-library/react";
import { describe, expect, it, vi } from "vitest";
import { EditWorkspace } from "./EditWorkspace";
import { LEGACY_CHAPTER, sidebarCourse } from "../test/course";
import { ProjectSidebar } from "./ProjectSidebar";
import { SettingsWorkspace } from "./SettingsWorkspace";
import type { SceneTask } from "../types/agent";
import { DEFAULT_APP_SETTINGS } from "../settings/modelCatalog";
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
const callbacks = {onStart:vi.fn(async()=>{}),onApproveEducational:vi.fn(async()=>{}),onApproveProduction:vi.fn(async()=>{}),onAccept:vi.fn(async()=>{}),onReject:vi.fn(async()=>{}),onRepair:vi.fn(async()=>{}),onRetryRender:vi.fn(async()=>{}),onRegenerate:vi.fn(async()=>{}),onCancelPlanning:vi.fn(async()=>{}),onCancelRender:vi.fn(async()=>{})};
const baseProps = {projectOpen:true,scenes:[scene],activeTask:null,runningTaskId:null,status:"Idle",renderActive:false,renderPercentage:null,renderElapsedMs:0,...callbacks};

const openSection = (name:string) => fireEvent.mouseDown(screen.getByRole("tab",{name:new RegExp(name)}),{button:0,ctrlKey:false});

// Attachments, plan mode and planning options are inside the + panel; reasoning effort is inside the Models selector.
const openOptions = () => fireEvent.click(screen.getByRole("button",{name:"Attachments and options"}));
const openModels = (name:string) => fireEvent.click(screen.getByRole("button",{name}));

describe("project AI chat", () => {
  it("offers a reviewed update for one outdated scene without a style selector", () => {
    const onStart = vi.fn(async () => {});
    const view = render(<EditWorkspace {...baseProps} sceneSessionId={scene.id} themeOutdated onStart={onStart}/>);
    expect(screen.getByRole("heading", {name:"Theme outdated"})).toBeInTheDocument();
    expect(screen.queryByRole("combobox", {name:/style|preset/i})).not.toBeInTheDocument();
    expect(screen.queryByRole("button", {name:"Dark grid"})).not.toBeInTheDocument();
    fireEvent.click(screen.getByRole("button", {name:"Update this scene to project style"}));
    expect(onStart).toHaveBeenCalledWith(expect.objectContaining({operation:"modify",targetSceneId:scene.id,updateProjectStyle:true}));
    view.rerender(<EditWorkspace {...baseProps} sceneSessionId={scene.id} themeOutdated={false} onStart={onStart}/>);
    expect(screen.queryByRole("heading", {name:"Theme outdated"})).not.toBeInTheDocument();
    expect(screen.queryByRole("button", {name:"Update this scene to project style"})).not.toBeInTheDocument();
  });

  it("shows category, language, and timer in the new-scene planning options", () => {
    render(<EditWorkspace {...baseProps}/>);
    openOptions();
    expect(screen.getByLabelText("New scene engine")).toBeInTheDocument();
    expect(screen.getByText("Language")).toBeInTheDocument();
    expect(screen.getByRole("radio",{name:"French"})).toBeChecked();
    expect(screen.getByRole("radio",{name:"English"})).not.toBeChecked();
    expect(screen.getByRole("radio",{name:"30s"})).toBeChecked();
    expect(screen.getByText("Timer")).toBeInTheDocument();
    expect(screen.queryByRole("button",{name:"Create"})).not.toBeInTheDocument();
    expect(screen.queryByRole("button",{name:"Modify"})).not.toBeInTheDocument();
    expect(screen.getByRole("button",{name:"Start scene task"})).toBeDisabled();
    expect(screen.queryByLabelText(/notes/i)).not.toBeInTheDocument();
    expect(screen.getByRole("button",{name:"Toggle plan mode"})).toHaveAttribute("aria-pressed","true");
    openModels("Model: GPT-6.1 Sol, medium effort");
    expect(screen.getByRole("radio",{name:"GPT-6.1 Sol"})).toBeChecked();
    expect(screen.getByRole("radio",{name:"Medium"})).toBeChecked();
  });

  it("submits a reference-shaped token as ordinary prose without resolving it", async () => {
    const onStart=vi.fn(async()=>{});
    render(<EditWorkspace {...baseProps} onStart={onStart}/>);
    const prompt="@reference:permutations-combinations and @reference:never-existed explain combinations";
    fireEvent.change(screen.getByLabelText("Scene task prompt"),{target:{value:prompt}});
    expect(screen.queryByText(/unknown template reference/i)).not.toBeInTheDocument();
    fireEvent.click(screen.getByRole("button",{name:"Start scene task"}));
    expect(onStart).toHaveBeenCalledWith(expect.objectContaining({prompt}));
    expect(onStart).toHaveBeenCalledWith(expect.not.objectContaining({referenceTemplateId:expect.anything()}));
  });

  it("starts from the saved Claude Code default and cycles only that engine's models", async () => {
    const onStart=vi.fn(async()=>{});
    render(<EditWorkspace {...baseProps} onStart={onStart} defaultModel="claude-haiku-5-5" defaultCompositionModel="claude-opus-5-5" defaultReasoningEffort="low"/>);
    openModels("Model: Claude Haiku 5.5, low effort");
    expect(screen.getByRole("radio",{name:"Low"})).toBeChecked();
    expect(screen.queryByRole("radio",{name:/GPT/})).not.toBeInTheDocument();
    expect(within(screen.getByRole("radiogroup",{name:"Model"})).getAllByRole("radio").map((item)=>item.textContent)).toEqual(["Claude Haiku 5.5","Claude Sonnet 5.5"]);
    fireEvent.click(screen.getByRole("radio",{name:"Claude Sonnet 5.5"}));
    expect(screen.getByRole("button",{name:"Model: Claude Sonnet 5.5, low effort"})).toBeInTheDocument();
    fireEvent.click(screen.getByRole("radio",{name:"Claude Haiku 5.5"}));
    fireEvent.change(screen.getByLabelText("Scene task prompt"),{target:{value:"Explain limits"}});
    fireEvent.click(screen.getByRole("button",{name:"Start scene task"}));
    expect(onStart).toHaveBeenCalledWith(expect.objectContaining({model:"claude-haiku-5-5",compositionModel:"claude-opus-5-5",reasoningEffort:"low"}));
  });

    it("keeps pinned Preview frames in Sol follow-up chat so a second moment can be attached", () => {
    const onStart=vi.fn(async()=>{});
    const proposal={proposalId:"proposal_1",rootProposalId:"proposal_1",taskId:"task_1",projectId:"project_1",sceneId:"scene_1",baseCodeHash:"a".repeat(64),proposedCodeHash:"b".repeat(64),sourceCode:"class ExistingScene(Scene): pass",className:"ExistingScene",summary:"Accepted",assumptions:[],attempt:0,status:"accepted" as const};
    const completed:SceneTask={...task,schemaVersion:4,operation:"modify",targetSceneId:"scene_1",status:"completed",approvalGates:{educational:"approved",production:"approved"},latestProposal:proposal};
    const view = render(<EditWorkspace {...baseProps} activeTask={completed} currentPreviewTimeSeconds={4.25} onStart={onStart}/>);
    expect(screen.getByRole("button",{name:"Model: GPT-6.1 Sol, medium effort"})).toBeInTheDocument();
    openOptions();
    expect(screen.getByRole("button",{name:"Pin current preview frame"})).toBeEnabled();
    fireEvent.click(screen.getByRole("button",{name:"Pin current preview frame"}));
    expect(screen.getByText("00:04.250")).toBeInTheDocument();
    expect(screen.getByText("Pin another Preview frame for a second change.")).toBeInTheDocument();
    view.rerender(<EditWorkspace {...baseProps} activeTask={completed} currentPreviewTimeSeconds={8.1} onStart={onStart}/>);
    openOptions();
    fireEvent.click(screen.getByRole("button",{name:"Pin current preview frame"}));
    expect(screen.getByText("00:04.250")).toBeInTheDocument();
    expect(screen.getByText("00:08.100")).toBeInTheDocument();
    fireEvent.change(screen.getByLabelText("Scene task prompt"),{target:{value:"Move the equation, then brighten the later label"}});
    fireEvent.click(screen.getByRole("button",{name:"Start scene task"}));
    expect(onStart).toHaveBeenCalledWith(expect.objectContaining({operation:"modify",prompt:"Move the equation, then brighten the later label",targetSceneId:"scene_1",model:"gpt-6.1-sol",visualFocusTimestampsMs:[4250,8100],planMode:false}));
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
    openOptions();
    fireEvent.click(screen.getByRole("button",{name:"Attach LaTeX source"}));
    expect(await screen.findByText(/LATEX_UNSAFE_COMMAND/)).toBeInTheDocument();
    expect(screen.getByRole("button",{name:"Start scene task"})).toBeDisabled();
    fireEvent.click(screen.getByRole("button",{name:"Remove LaTeX attachment"}));
    openOptions();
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
    openOptions();
    expect(screen.getByText("Code-only follow-up")).toBeInTheDocument();
    expect(screen.queryByRole("button",{name:"Toggle plan mode"})).not.toBeInTheDocument();
    expect(screen.getByText("English (kept)")).toBeInTheDocument();
    expect(screen.getByText("12s")).toBeInTheDocument();
    expect(screen.getByText("kept from this scene")).toBeInTheDocument();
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

  it("keeps v1 and grounded v2 proposals reviewable and preserves their API provenance", () => {
    const base = {proposalId:"proposal_2",rootProposalId:"proposal_2",taskId:"task_1",projectId:"project_1",sceneId:"scene_1",baseCodeHash:"a".repeat(64),proposedCodeHash:"b".repeat(64),sourceCode:"class Revised(Scene): pass",className:"Revised",summary:"Grounded update",assumptions:[],attempt:0,status:"needs_review" as const};
    const bundle={bundleId:"evidence_"+"a".repeat(24),contentHash:"c".repeat(64)};
    const v2: SceneTask = {...task,operation:"modify",targetSceneId:"scene_1",status:"waitingCodeReview",apiEvidenceRefs:[bundle],latestProposal:{...base,schemaVersion:2,engineIdentity:{engineId:"manimgx",engineVersion:"0.1.1"},apiEvidenceRefs:[bundle],apiCitations:[{bundleId:bundle.bundleId,chunkId:"chunk_"+"b".repeat(16),citationId:"API_MANIMGX_"+"c".repeat(12)}]}};
    const view = render(<EditWorkspace {...baseProps} activeTask={v2} status="Code review"/>);
    expect(screen.getByText("Grounded update")).toBeInTheDocument();
    expect(v2.latestProposal?.apiCitations).toHaveLength(1);
    expect(v2.apiEvidenceRefs?.[0].bundleId).toBe(v2.latestProposal?.apiEvidenceRefs?.[0].bundleId);
    // Reopening a task as plain JSON keeps the typed provenance intact (no silent source replacement).
    const reopened = JSON.parse(JSON.stringify(v2)) as SceneTask;
    expect(reopened.latestProposal?.schemaVersion).toBe(2);
    expect(reopened.latestProposal?.sourceCode).toBe("class Revised(Scene): pass");
    view.unmount();
    const v1: SceneTask = {...task,operation:"modify",targetSceneId:"scene_1",status:"waitingCodeReview",latestProposal:{...base,summary:"Historical update"}};
    render(<EditWorkspace {...baseProps} activeTask={v1} status="Code review"/>);
    expect(screen.getByText("Historical update")).toBeInTheDocument();
    expect(v1.latestProposal?.apiCitations).toBeUndefined();
  });

  it("surfaces an API preparation failure through the existing diagnostics without a launch", () => {
    const failed: SceneTask = {...task,operation:"modify",targetSceneId:"scene_1",status:"failed",approvalGates:{educational:"approved",production:"approved"},diagnostics:[{code:"API_SNAPSHOT_MISSING",message:"No bundled API snapshot exists for manimgx 0.1.1.",createdAt:"2026-08-05T00:00:00Z"}]};
    render(<EditWorkspace {...baseProps} activeTask={failed} status="Failed"/>);
    expect(screen.getByText("Diagnostics")).toBeInTheDocument();
    expect(screen.getByText(/API_SNAPSHOT_MISSING: No bundled API snapshot exists/)).toBeInTheDocument();
  });

  it("offers reviewed repair only for eligible stored failures", () => {
    const failedTask: SceneTask = {...task,status:"failed",repairAttempts:1,latestProposal:{proposalId:"proposal_1",rootProposalId:"proposal_1",taskId:"task_1",projectId:"project_1",sceneId:"scene_new",baseCodeHash:"a".repeat(64),proposedCodeHash:"b".repeat(64),sourceCode:"class Revised(Scene): pass",className:"Revised",summary:"Repair",assumptions:[],attempt:0,status:"accepted"},lastRenderFailure:{category:"LATEX_ERROR",message:"Formula failed"}};
    render(<EditWorkspace {...baseProps} activeTask={failedTask} status="Failed"/>);
    fireEvent.click(screen.getByRole("button",{name:/Repair \(1 left\)/}));
    expect(callbacks.onRepair).toHaveBeenCalledWith("task_1");
    fireEvent.click(screen.getByRole("button",{name:"Retry preview render"}));
    expect(callbacks.onRetryRender).toHaveBeenCalledWith("task_1");
  });

  it("expands project folders and selects scene chats from the main sidebar", async () => {
    const onOpenRecent=vi.fn();
    const onNewChat=vi.fn();
    const onSelectScene=vi.fn();
    const onDeleteScene=vi.fn();
    const onDeleteTask=vi.fn();
    const sceneTask:SceneTask={...task,operation:"modify",targetSceneId:"scene_1",status:"completed"};
    const olderTask:SceneTask={...sceneTask,taskId:"task_older",runId:"task_older",createdAt:"2026-08-04T00:00:00Z",updatedAt:"2026-08-04T00:00:00Z"};
    const view=render(<ProjectSidebar activeProject="Physics" activePath={"C:\\Projects\\Physics"} activeSceneId="scene_1" activeTaskId="task_1" rendererReady projectOpen recentPaths={["C:\\Projects\\Physics","C:\\Projects\\Biology"]} {...sidebarCourse(["scene_1"])} scenes={[scene]} tasks={[sceneTask,olderTask]} activeWorkTaskIds={[]}  onCreateProject={vi.fn()} onOpenProject={vi.fn()} onOpenRecent={onOpenRecent} onNewChat={onNewChat} onSelectScene={onSelectScene} onDeleteScene={onDeleteScene} onDeleteTask={onDeleteTask} onSelectTask={vi.fn()}/>);

    const physics=screen.getByRole("button",{name:"Physics"});
    expect(physics).toHaveAttribute("aria-expanded","true");
    expect(view.container.querySelector(".project-folder-row .lucide-folder-open")).toBeInTheDocument();
    expect(screen.getByText("Existing")).toBeInTheDocument();
    expect(screen.getByRole("button",{name:"Open Existing"})).toBeInTheDocument();
    fireEvent.click(screen.getByText("Existing").closest("button")!);
    expect(onSelectScene).toHaveBeenCalledWith("scene_1","task_1");
    fireEvent.click(screen.getByRole("button",{name:"More actions for Existing"}));
    fireEvent.click(await screen.findByRole("menuitem",{name:"Delete scene"}));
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

  it("opens Sequence from Play without collapsing the folder and names the menu action as recents removal", async () => {
    const onOpenSequence=vi.fn();
    const onRemoveProject=vi.fn();
    const view=render(<ProjectSidebar activeProject="Physics" activePath={"C:\\Projects\\Physics"} activeSceneId="scene_1" activeTaskId="task_1" rendererReady projectOpen recentPaths={["C:\\Projects\\Physics"]} {...sidebarCourse(["scene_1"])} scenes={[scene]} tasks={[]} activeWorkTaskIds={[]}  onCreateProject={vi.fn()} onOpenProject={vi.fn()} onOpenSequence={onOpenSequence} onRemoveProject={onRemoveProject} onOpenRecent={vi.fn()} onNewChat={vi.fn()} onSelectScene={vi.fn()} onDeleteScene={vi.fn()} onDeleteTask={vi.fn()} onSelectTask={vi.fn()}/>);
    const physics=screen.getByRole("button",{name:"Physics"});
    expect(physics).toHaveAttribute("aria-expanded","true");
    fireEvent.click(screen.getByRole("button",{name:"Open sequence layout"}));
    expect(onOpenSequence).toHaveBeenCalled();
    expect(physics).toHaveAttribute("aria-expanded","true");
    expect(view.container.querySelector(".project-folder-row .lucide-folder-open")).toBeInTheDocument();
    fireEvent.click(screen.getByRole("button",{name:"More actions for Physics"}));
    fireEvent.click(await screen.findByRole("menuitem",{name:"Remove from Studio"}));
    expect(physics).toHaveAttribute("aria-expanded","true");
    expect(onRemoveProject).toHaveBeenCalledWith("C:\\Projects\\Physics");
  });

  it("orders project chats newest-created-first and truncates long titles before actions", async () => {
    const longTitle="A very long explanation of gravitational potential energy and reference frames";
    const newerScene={...scene,id:"scene_2",title:longTitle,createdAt:"2026-08-01T00:00:00Z"};
    const olderSceneTask:SceneTask={...task,taskId:"task_old",runId:"task_old",operation:"modify",targetSceneId:"scene_1",createdAt:"2026-08-05T00:00:00Z",updatedAt:"2026-08-13T00:00:00Z"};
    const newerSceneTask:SceneTask={...task,taskId:"task_new",runId:"task_new",operation:"modify",targetSceneId:"scene_2",createdAt:"2026-08-07T00:00:00Z",updatedAt:"2026-08-07T00:00:00Z"};
    const middleDraftTask:SceneTask={...task,taskId:"task_draft",runId:"task_draft",targetSceneId:"scene_draft",prompt:"Middle draft chat",createdAt:"2026-08-06T00:00:00Z",updatedAt:"2026-08-06T00:00:00Z"};
    const onDeleteTask=vi.fn();
    const view=render(<ProjectSidebar activeProject="Physics" activePath={"C:\\Projects\\Physics"} activeSceneId="scene_1" activeTaskId={null} recentPaths={[]} {...sidebarCourse(["scene_1","scene_2"])} scenes={[scene,newerScene]} tasks={[olderSceneTask,newerSceneTask,middleDraftTask]} activeWorkTaskIds={[]}  onCreateProject={vi.fn()} onOpenProject={vi.fn()} onOpenRecent={vi.fn()} onNewChat={vi.fn()} onSelectScene={vi.fn()} onDeleteScene={vi.fn()} onDeleteTask={onDeleteTask} onSelectTask={vi.fn()}/>);

    expect(Array.from(view.container.querySelectorAll(".scene-chat-title"),node=>node.textContent)).toEqual([longTitle,"Middle draft chat","Existing"]);
    expect(screen.getByRole("button",{name:`Open ${longTitle}`})).toHaveAttribute("title",longTitle);
    expect(screen.getByText(longTitle)).toHaveClass("scene-chat-title");
    expect(screen.getByRole("button",{name:`More actions for ${longTitle}`})).toBeInTheDocument();
    fireEvent.click(screen.getByRole("button",{name:"More actions for Middle draft chat"}));
    fireEvent.click(await screen.findByRole("menuitem",{name:"Delete draft chat"}));
    expect(onDeleteTask).toHaveBeenCalledWith("task_draft");
    expect(screen.queryByText("Academia Studio")).not.toBeInTheDocument();
  });

  it("keeps draft-chat deletion visible but disabled during active work", async () => {
    const activeDraft:SceneTask={...task,taskId:"task_active",runId:"task_active",targetSceneId:"scene_draft",prompt:"Active draft chat",status:"planningEducational"};
    const onDeleteTask=vi.fn();
    render(<ProjectSidebar activeProject="Physics" activePath={"C:\\Projects\\Physics"} activeSceneId="scene_1" activeTaskId={null} recentPaths={[]} {...sidebarCourse(["scene_1"])} scenes={[scene]} tasks={[activeDraft]} activeWorkTaskIds={[]}  onCreateProject={vi.fn()} onOpenProject={vi.fn()} onOpenRecent={vi.fn()} onNewChat={vi.fn()} onSelectScene={vi.fn()} onDeleteScene={vi.fn()} onDeleteTask={onDeleteTask} onSelectTask={vi.fn()}/>);

    fireEvent.click(screen.getByRole("button",{name:"More actions for Active draft chat"}));
    const remove=await screen.findByRole("menuitem",{name:/Delete draft chat/});
    expect(remove).toHaveAttribute("aria-disabled","true");
    expect(remove).toHaveTextContent("Cancel the running task first");
    fireEvent.click(remove);
    expect(onDeleteTask).not.toHaveBeenCalled();
  });

  it("shows logged-out manual authentication without application login", () => {
    render(<SettingsWorkspace aspectRatio="16:9" exportWidth={1920} exportHeight={1080} exportFps={30} doctor={{available:true,ready:false,binary:"codex",version:"0.146.0",versionSupported:true,authenticated:false,authMethod:null,missingFeatures:[],model:"gpt-5.6-sol",message:"Login required",manualCommands:["codex login","codex login --device-auth"]}} execution={null} onCheckCodex={vi.fn()} onAspectRatioChange={vi.fn()} onExportQualityChange={vi.fn()} onExportFpsChange={vi.fn()}/>);
    openSection("Engine & health");
    expect(screen.getByText(/login missing/)).toBeInTheDocument();
    expect(screen.queryByRole("button",{name:/^Login$/})).not.toBeInTheDocument();
  });

  it("renders phased scene, area, and resource review tables", () => {
    const productionTask: SceneTask = {...task,status:"waitingProductionApproval",artifacts:{...task.artifacts,
      storyboard:{artifactId:"story",artifactType:"storyboard",revision:1,status:"needs_review",contentHash:"b".repeat(64),content:{scenes:[{sceneId:"scene_new",title:"Combinations"}]}},
      "scene-spec":{artifactId:"spec",artifactType:"scene-spec",revision:1,status:"needs_review",contentHash:"c".repeat(64),content:{
        phases:[{phaseNumber:1,name:"Introduction",durationSeconds:4,description:"Pose the question"}],
        areas:[{id:"center",name:"Center",content:"Tree diagram",notes:"Nodes and edges"}],
        timeline:[{step:1,motionRecipe:"field-reconfiguration",lifecycle:"transform",relationship:"Field follows charge position"}],
        resources:{manimVersion:"0.22.0",requiresLatex:true,typographyRoles:["headline","mathPrimary"],assets:[],runtimeCapabilities:[]}
      }}
    }};
    render(<EditWorkspace {...baseProps} activeTask={productionTask}/>);
    expect(screen.getByText("Introduction")).toBeInTheDocument();
    expect(screen.getAllByText("Tree diagram").length).toBeGreaterThan(0);
    expect(screen.getAllByText("field-reconfiguration").length).toBeGreaterThan(0);
    expect(screen.getByText(/Runtime: Manim core only/)).toBeInTheDocument();
    expect(screen.getAllByText(/Engine 0.22.0/).length).toBeGreaterThan(0);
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
        resources:{manimVersion:"0.22.0",requiresLatex:true,typographyRoles:["headline","mathPrimary"],assets:[],runtimeCapabilities:[]}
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
    openSection("Engine & health");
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

  it("saves per-role models for Claude Code and checks its own CLI", async () => {
    const onSaveAppSettings = vi.fn(async()=>{});
    const onCheckClaudeCode = vi.fn(async()=>{});
    const onCheckCodex = vi.fn(async()=>{});
    render(<SettingsWorkspace aspectRatio="16:9" exportWidth={1920} exportHeight={1080} exportFps={30} doctor={null} execution={null}
      appSettings={DEFAULT_APP_SETTINGS}
      claudeDoctor={{available:true,ready:false,adapter:"claude-code-cli",binary:"claude",version:"2.1.270",versionSupported:true,authenticated:false,authMethod:null,missingFeatures:[],model:"claude-sonnet",message:"Claude Code is not authenticated.",manualCommands:["claude auth login"]}}
      onSaveAppSettings={onSaveAppSettings} onCheckClaudeCode={onCheckClaudeCode} onCheckCodex={onCheckCodex} onAspectRatioChange={vi.fn()} onExportQualityChange={vi.fn()} onExportFpsChange={vi.fn()}/>);
    expect(screen.getByRole("button",{name:"Save defaults"})).toBeDisabled();
    fireEvent.click(screen.getByRole("radio",{name:"Provider: Claude Code"}));
    expect(screen.getByRole("radio",{name:"Planning Claude Haiku 5.5"})).toBeChecked();
    expect(screen.getByRole("radio",{name:"Composition Claude Sonnet 5.5"})).toBeChecked();
    fireEvent.click(screen.getByRole("radio",{name:"Composition Claude Opus 5.5"}));
    fireEvent.click(screen.getByRole("radio",{name:"Effort: High"}));
    openSection("Engine & health");
    expect(screen.getByText("Claude Code is not authenticated.")).toBeInTheDocument();
    fireEvent.click(screen.getByRole("button",{name:/Check Claude Code/}));
    expect(onCheckClaudeCode).toHaveBeenCalled();
    expect(onCheckCodex).not.toHaveBeenCalled();
    fireEvent.click(screen.getByRole("button",{name:"Save defaults"}));
    await waitFor(()=>expect(onSaveAppSettings).toHaveBeenCalledWith({schemaVersion:2,engine:"claude-code-cli",roleModels:{"codex-cli":{planning:"gpt-5.6-terra",composition:"gpt-6.1-sol"},"claude-code-cli":{planning:"claude-haiku-5-5",composition:"claude-opus-5-5"}},reasoningEffort:"high"}));
  });

  it("offers only role-allowed models and defaults Codex composition to GPT-6.1 Sol", () => {
    render(<SettingsWorkspace aspectRatio="16:9" exportWidth={1920} exportHeight={1080} exportFps={30} doctor={null} execution={null}
      appSettings={DEFAULT_APP_SETTINGS} onCheckCodex={vi.fn()} onAspectRatioChange={vi.fn()} onExportQualityChange={vi.fn()} onExportFpsChange={vi.fn()}/>);
    expect(screen.getByRole("radio",{name:"Planning GPT-5.6 Terra"})).toBeChecked();
    const gpt61 = screen.getByRole("radio",{name:"Composition GPT-6.1 Sol"});
    expect(gpt61).toBeChecked();
    expect(gpt61).not.toHaveTextContent("unverified");
    fireEvent.click(screen.getByRole("radio",{name:"Provider: Claude Code"}));
    expect(screen.queryByRole("radio",{name:"Planning Claude Opus 5.5"})).not.toBeInTheDocument();
    expect(screen.queryByRole("radio",{name:"Composition Claude Haiku 5.5"})).not.toBeInTheDocument();
  });

  it("probes the selected Settings model against its own CLI", async () => {
    const onProbeModel = vi.fn(async (model: string) => ({ok:true, model, adapter:"codex-cli" as const, configured:true, message:"Codex CLI is ready for Phase 5 planning.", latencyMs:12, replyPreview:null}));
    render(<SettingsWorkspace aspectRatio="16:9" exportWidth={1920} exportHeight={1080} exportFps={30} doctor={null} execution={null}
      onProbeModel={onProbeModel} onCheckCodex={vi.fn()} onAspectRatioChange={vi.fn()} onExportQualityChange={vi.fn()} onExportFpsChange={vi.fn()}/>);
    openSection("Engine & health");
    expect(screen.getByRole("radio",{name:"Select GPT-5.6 Terra"})).toBeChecked();
    fireEvent.click(screen.getByRole("radio",{name:"Select GPT-5.6 Sol"}));
    fireEvent.click(screen.getByRole("button",{name:"Test model"}));
    await waitFor(()=>expect(onProbeModel).toHaveBeenCalledWith("gpt-5.6-sol"));
    expect(screen.getByText(/Codex CLI is ready for Phase 5 planning/)).toBeInTheDocument();
    expect(screen.queryByText(/sk-or-/)).not.toBeInTheDocument();
  });

  it("filters sections from the search box and applies video controls", () => {
    const onAspectRatioChange = vi.fn();
    render(<SettingsWorkspace aspectRatio="16:9" exportWidth={1920} exportHeight={1080} exportFps={30} doctor={null} execution={null}
      onCheckCodex={vi.fn()} onAspectRatioChange={onAspectRatioChange} onExportQualityChange={vi.fn()} onExportFpsChange={vi.fn()}/>);
    const search = screen.getByLabelText("Search settings");
    fireEvent.change(search,{target:{value:"fps"}});
    expect(screen.getAllByRole("tab")).toHaveLength(1);
    fireEvent.keyDown(search,{key:"Enter"});
    fireEvent.click(screen.getByRole("radio",{name:"Aspect ratio: Shorts 9:16"}));
    expect(onAspectRatioChange).toHaveBeenCalledWith("9:16");
  });
});


describe("project-wide educational plan (Decision 0035)", () => {
  const preset = {id:"fractions-dark" as const,name:"Dark grid",version:"1.0.0",manifestHash:"a".repeat(64),backgroundPath:"assets/images/presets/fractions-dark/background.png",backgroundHash:"b".repeat(64),renderRecipe:{},generationRules:"Keep this style"};

  it("submits the approved TeX attachment with the whole-project planning request", async () => {
    const source = {schemaVersion:1 as const,sourceId:"source_latex_fixture",citationId:"SRC_LATEX_FIXTURE",title:"main chimi.tex",checksum:"a".repeat(64),byteSize:1000,lineCount:216,storedRelativePath:`planning/approved-sources/${"a".repeat(64)}.tex`};
    vi.mocked(open).mockResolvedValueOnce("C:\\sources\\main chimi.tex");
    vi.mocked(inspectLatexAttachment).mockResolvedValueOnce({valid:true,title:source.title,checksum:source.checksum,byteSize:source.byteSize,lineCount:source.lineCount,preview:"Chimie",diagnostics:[]});
    vi.mocked(approveLatexAttachment).mockResolvedValueOnce(source);
    const onStart = vi.fn(async()=>{});
    render(<EditWorkspace {...baseProps} projectPlanMode onStart={onStart}/>);
    openOptions();
    fireEvent.click(screen.getByRole("button",{name:"Attach LaTeX source"}));
    await screen.findByRole("button",{name:"Confirm immutable LaTeX attachment"});
    fireEvent.click(screen.getByRole("button",{name:"Confirm immutable LaTeX attachment"}));
    await screen.findByText(/main chimi.tex.*216 lines/);
    fireEvent.change(screen.getByLabelText("Scene task prompt"),{target:{value:"Analyse ce fichier et crée le plan global avec les scènes suggérées."}});
    fireEvent.click(screen.getByRole("button",{name:"Start teaching plan"}));
    await waitFor(()=>expect(onStart).toHaveBeenCalledWith(expect.objectContaining({operation:"create",projectPlan:true,latexSourceRef:source})));
  });

  it("keeps retry diagnostics as history after current artifacts were refreshed", () => {
    const refreshed:SceneTask={...task,workflowMode:"project-education",diagnostics:[{code:"STALE_DEPENDENCY_CHAIN",message:"Historical retry",createdAt:"2026-12-15T00:00:00Z"}]};
    render(<EditWorkspace {...baseProps} activeTask={refreshed}/>);
    expect(screen.getByText("Previous attempt diagnostics")).toBeInTheDocument();
    expect(screen.queryByText(/must be refreshed/)).not.toBeInTheDocument();
    expect(screen.queryByRole("button",{name:"Regenerate affected planning"})).not.toBeInTheDocument();
  });

  it("asks for one project preset before approval and only displays inheritance in scene chats", async () => {
    const onSelect=vi.fn(async()=>{});
    const projectTask:SceneTask={...task,workflowMode:"project-education",presetSelectionRequired:true};
    const {rerender}=render(<EditWorkspace {...baseProps} activeTask={projectTask} onSelectProjectPreset={onSelect}/>);
    expect(screen.getByRole("button",{name:"Approve teaching plan"})).toBeDisabled();
    fireEvent.click(screen.getByRole("button",{name:/Dark grid/}));
    await waitFor(()=>expect(onSelect).toHaveBeenCalledWith("task_1","fractions-dark"));
    rerender(<EditWorkspace {...baseProps} activeTask={{...projectTask,presetSelection:preset,presetSelectionApplied:false}}/>);
    expect(screen.getByRole("button",{name:"Approve teaching plan"})).toBeEnabled();
    expect(screen.getByText(/Takes effect when you approve/)).toBeInTheDocument();
    rerender(<EditWorkspace {...baseProps} projectVisualPreset={preset}/>);
    expect(screen.getByText(/inherited from Teaching plan/)).toBeInTheDocument();
    expect(screen.queryByRole("group",{name:"Visual preset choices"})).not.toBeInTheDocument();
    rerender(<EditWorkspace {...baseProps} projectVisualPreset={null}/>);
    expect(screen.queryByText(/inherited from Teaching plan/)).not.toBeInTheDocument();
  });

  it("requires an explicit style apply after the plan is approved", async () => {
    const onApply=vi.fn(async()=>{});
    render(<EditWorkspace {...baseProps} activeTask={{...task,workflowMode:"project-education",status:"completed",presetSelection:preset,presetSelectionApplied:false}} onApplyProjectPreset={onApply}/>);
    expect(onApply).not.toHaveBeenCalled();
    fireEvent.click(screen.getByRole("button",{name:"Apply project style"}));
    await waitFor(()=>expect(onApply).toHaveBeenCalledWith("task_1"));
  });
  it("plans the whole video once with a project-length timer and no scene timer", async () => {
    const onStart=vi.fn(async()=>{});
    render(<EditWorkspace {...baseProps} projectPlanMode onStart={onStart}/>);
    expect(screen.getByText("Plan the whole chapter")).toBeInTheDocument();
    openOptions();
    fireEvent.click(screen.getByRole("radio",{name:"3 min"}));
    fireEvent.change(screen.getByLabelText("Scene task prompt"),{target:{value:"Teach Dijkstra"}});
    fireEvent.click(screen.getByRole("button",{name:"Start teaching plan"}));
    expect(onStart).toHaveBeenCalledWith(expect.objectContaining({operation:"create",projectPlan:true,durationSeconds:180}));
  });

  it("approves a teaching plan as such and tells the user scenes will reuse it", async () => {
    const onApprove=vi.fn(async()=>{});
    const projectTask: SceneTask = {...task,workflowMode:"project-education",durationSeconds:180};
    const {rerender}=render(<EditWorkspace {...baseProps} activeTask={projectTask} onApproveEducational={onApprove}/>);
    expect(screen.getByText("Chapter teaching plan")).toBeInTheDocument();
    fireEvent.click(screen.getByRole("button",{name:"Approve teaching plan"}));
    expect(onApprove).toHaveBeenCalledWith("task_1");
    rerender(<EditWorkspace {...baseProps} activeTask={{...projectTask,status:"completed",approvalGates:{educational:"approved",production:"pending"}}} onApproveEducational={onApprove}/>);
    expect(screen.getByText("Teaching plan active")).toBeInTheDocument();
  });

  it("updates an approved teaching plan from chat instead of starting a second plan", async () => {
    const onRevise=vi.fn(async()=>{});
    const onStart=vi.fn(async()=>{});
    const approved: SceneTask = {...task,workflowMode:"project-education",status:"completed",durationSeconds:180,planMode:false,approvalGates:{educational:"approved",production:"pending"}};
    render(<EditWorkspace {...baseProps} activeTask={approved} onRevisePlan={onRevise} onStart={onStart}/>);
    expect(screen.getByText(/Chat to update the teaching plan/)).toBeInTheDocument();
    fireEvent.change(screen.getByLabelText("Scene task prompt"),{target:{value:"Add a section on negative weights"}});
    fireEvent.click(screen.getByRole("button",{name:"Revise teaching plan"}));
    await waitFor(()=>expect(onRevise).toHaveBeenCalledWith("task_1","Add a section on negative weights"));
    expect(onStart).not.toHaveBeenCalled();
  });

  it("shows a scene that reuses the teaching plan without an educational approval", () => {
    const reused: SceneTask = {...task,status:"waitingProductionApproval",educationMode:"reuse",approvalGates:{educational:"approved",production:"pending"}};
    render(<EditWorkspace {...baseProps} activeTask={reused}/>);
    expect(screen.getByText("This scene reuses the approved teaching plan; only its visual production is reviewed here.")).toBeInTheDocument();
    expect(screen.queryByText("Educational review")).not.toBeInTheDocument();
    expect(screen.queryByRole("button",{name:/Approve (& continue|teaching plan)/})).not.toBeInTheDocument();
  });

  it("offers the teaching plan from a new scene chat only until one exists", () => {
    const open=vi.fn();
    const {rerender}=render(<EditWorkspace {...baseProps} onOpenProjectPlan={open}/>);
    fireEvent.click(screen.getByRole("button",{name:"Plan the whole chapter"}));
    expect(open).toHaveBeenCalled();
    rerender(<EditWorkspace {...baseProps} hasProjectPlan onOpenProjectPlan={open}/>);
    expect(screen.queryByRole("button",{name:"Plan the whole chapter"})).not.toBeInTheDocument();
    expect(screen.getByText(/New scenes reuse the approved teaching plan/)).toBeInTheDocument();
    expect(screen.queryByRole("button",{name:"Attach LaTeX source"})).not.toBeInTheDocument();
  });

  it("lists the teaching plan beside scene chats and keeps its task out of the scene list", () => {
    const projectTask: SceneTask = {...task,workflowMode:"project-education",targetSceneId:"plan_task_1_project"};
    const open=vi.fn();
    const planned=sidebarCourse(["scene_1"]);
    render(<ProjectSidebar activeProject="Demo" activePath="C:/demo" activeSceneId="scene_1" activeTaskId={null} recentPaths={[]} {...sidebarCourse(["scene_1"])} scenes={[scene]} tasks={[projectTask]} activeWorkTaskIds={[]}
      course={{...planned.course,chapters:[{...planned.course.chapters[0]!,activeEducationPackage:{taskId:"task_1",artifacts:[]}}]}} onOpenProjectPlan={open}
      onCreateProject={vi.fn()} onOpenProject={vi.fn()} onOpenRecent={vi.fn()} onNewChat={vi.fn()} onSelectScene={vi.fn()} onDeleteScene={vi.fn()} onDeleteTask={vi.fn()} onSelectTask={vi.fn()}/>);
    fireEvent.click(screen.getByRole("button",{name:/Teaching plan/}));
    expect(open).toHaveBeenCalledWith(LEGACY_CHAPTER);
    expect(screen.getByText("Approved - scenes reuse it")).toBeInTheDocument();
    expect(screen.queryByTitle("Explain derivatives")).not.toBeInTheDocument();
  });

  it("keeps a long multiline interview choice intact through chat selection and submission", async () => {
    const question = "Quelle relation faut-il montrer en premier ?\n\nConservez les équations et expliquez le changement progressivement, avec un temps de lecture suffisant.";
    const choice = "Commencer par l’intuition géométrique et une situation concrète avant de présenter la formule.\n\nPuis relier chaque symbole au dessin et terminer par un exemple entièrement expliqué.";
    const waiting: SceneTask = {
      ...task, status: "waitingInterview",
      interview: {schemaVersion:1, round:1, status:"waiting_user", questions:[{id:"long_question", topic:"intent", prompt:question, choices:[choice,"Aller directement à la formule."]}], answers:[]},
    };
    const answer = vi.fn(async () => {});
    render(<EditWorkspace {...baseProps} activeTask={waiting} onAnswerInterview={answer}/>);
    expect(document.querySelector(".planning-interview-prompt")?.textContent).toBe(question);
    expect(screen.getByRole("button", {name:"Submit answer"})).toBeDisabled();
    const option = screen.getByRole("button", {name:choice.replace(/\s+/g, " ")});
    fireEvent.click(option);
    expect(option).toHaveAttribute("aria-pressed", "true");
    expect(answer).not.toHaveBeenCalled();
    fireEvent.click(screen.getByRole("button", {name:"Submit answer"}));
    await waitFor(() => expect(answer).toHaveBeenCalledWith("task_1", choice, "long_question"));
    expect(document.querySelector(".planning-interview-prompt")).not.toBeInTheDocument();
    expect(Array.from(document.querySelectorAll(".planning-interview-text")).some(node => node.textContent === choice)).toBe(true);
  });

  it("builds an approved project suggestion by identifiers and reopens its linked scene chat", async () => {
    const curriculum = {
      artifactId:"curriculum_suggestions", artifactType:"curriculum", revision:2,
      status:"needs_review", contentHash:"d".repeat(64),
      content:{acts:[],throughLine:"Explain the source in order.",suggestedScenes:[{
        id:"suggestion_intro",title:"Understand the first definition",objective:"Connect the definition to a concrete example.",
        estimatedSeconds:30,curriculumActs:[1],sourceSections:[],
      }]},
    };
    const projectTask:SceneTask = {...task,workflowMode:"project-education",artifacts:{curriculum}};
    const build = vi.fn(async () => {});
    const openChat = vi.fn();
    const createManual = vi.fn();
    const view = render(<EditWorkspace {...baseProps} projectPlanMode activeTask={projectTask} onBuildSuggestedScene={build} onOpenSuggestedScene={openChat}/>);
    expect(screen.getByRole("button",{name:"Build scene 1: Understand the first definition"})).toBeDisabled();
    const approved:SceneTask = {...projectTask,status:"completed",approvalGates:{educational:"approved",production:"pending"},artifacts:{curriculum:{...curriculum,status:"approved"}}};
    const activeEducationPackage = {taskId:approved.taskId,artifacts:[{artifactId:curriculum.artifactId,revision:2,contentHash:curriculum.contentHash}]};
    view.rerender(<EditWorkspace {...baseProps} projectPlanMode activeTask={approved} activeEducationPackage={activeEducationPackage} sceneTasks={[]} onBuildSuggestedScene={build} onOpenSuggestedScene={openChat} defaultSceneEngine="html" onCreateManualScene={createManual}/>);
    fireEvent.click(screen.getByRole("button",{name:"Build scene 1: Understand the first definition"}));
    const identifiers = {curriculumArtifactId:curriculum.artifactId,curriculumRevision:2,curriculumContentHash:curriculum.contentHash,suggestionId:"suggestion_intro"};
    await waitFor(() => expect(build).toHaveBeenCalledWith({...identifiers,engineKind:"html"}));
    expect(createManual).not.toHaveBeenCalled();
    fireEvent.change(screen.getByRole("combobox",{name:"New scene engine"}),{target:{value:"manim"}});
    fireEvent.click(screen.getByRole("button",{name:"Build scene 1: Understand the first definition"}));
    await waitFor(() => expect(build).toHaveBeenCalledWith({...identifiers,engineKind:"manim"}));
    const linked:SceneTask = {...task,taskId:"task_suggestion_intro",status:"planningProduction",suggestedSceneRef:{...identifiers,curriculumActs:[1]}};
    view.rerender(<EditWorkspace {...baseProps} projectPlanMode activeTask={approved} activeEducationPackage={activeEducationPackage} sceneTasks={[linked]} onBuildSuggestedScene={build} onOpenSuggestedScene={openChat}/>);
    fireEvent.click(screen.getByRole("button",{name:"Open chat for Understand the first definition"}));
    expect(openChat).toHaveBeenCalledWith("task_suggestion_intro");
    expect(build).toHaveBeenCalledTimes(2);
  });

  it("starts a new HTML scene task with the confirmed engine and keeps an existing HTML engine fixed", async () => {
    const onStart = vi.fn<(request: {engineKind?: string}) => Promise<void>>(async () => {});
    const htmlScene = {id:"scene_html",title:"Demo",engineKind:"html" as const,entryPoint:"BEATS" as const,manifestPath:"scenes/scene_html.manifest.json",codePath:"scenes/scene_html.html",status:"ready" as const,durationLabel:"12 sec",durationSeconds:12,code:"<main>Demo</main>"};
    const view = render(<EditWorkspace {...baseProps} onStart={onStart} defaultSceneEngine="html" onCreateManualScene={vi.fn()}/>);
    openOptions();
    expect(screen.getByLabelText("New scene engine")).toHaveValue("html");
    fireEvent.change(screen.getByLabelText("Scene task prompt"),{target:{value:"Show a title card"}});
    fireEvent.click(screen.getByRole("button",{name:"Start scene task"}));
    await waitFor(() => expect(onStart).toHaveBeenCalledWith(expect.objectContaining({operation:"create",engineKind:"html"})));
    view.rerender(<EditWorkspace {...baseProps} scenes={[htmlScene]} sceneSessionId="scene_html" onStart={onStart}/>);
    if (!screen.queryByText("HTML (fixed)")) openOptions();
    expect(screen.getByText("Engine")).toBeInTheDocument();
    expect(screen.getByText("HTML (fixed)")).toBeInTheDocument();
    expect(screen.queryByRole("combobox",{name:"New scene engine"})).not.toBeInTheDocument();
    fireEvent.change(screen.getByLabelText("Scene task prompt"),{target:{value:"Slow the title reveal"}});
    fireEvent.click(screen.getByRole("button",{name:"Start scene task"}));
    await waitFor(() => expect(onStart).toHaveBeenLastCalledWith(expect.objectContaining({operation:"modify",targetSceneId:"scene_html"})));
    expect(onStart.mock.calls[onStart.mock.calls.length - 1]?.[0]).not.toHaveProperty("engineKind");
  });

  it("shows an HTML proposal and HTML repair for a source-level render failure", () => {
    const htmlScene = {id:"scene_html",title:"Demo",engineKind:"html" as const,entryPoint:"BEATS" as const,manifestPath:"scenes/scene_html.manifest.json",codePath:"scenes/scene_html.html",status:"ready" as const,durationLabel:"12 sec",durationSeconds:12,code:"<main>Demo</main>"};
    const proposal = {schemaVersion:3 as const,proposalId:"proposal_html",rootProposalId:"proposal_html",taskId:"task_html",projectId:"project_1",sceneId:"scene_html",baseCodeHash:"a".repeat(64),proposedCodeHash:"b".repeat(64),sourceCode:"<main>Proposed</main>",language:"html" as const,engineKind:"html" as const,entryPoint:"BEATS" as const,summary:"Reveal the title.",assumptions:[],attempt:0,status:"needs_review" as const};
    const review:SceneTask = {...task,schemaVersion:6,engineKind:"html",taskId:"task_html",targetSceneId:"scene_html",status:"waitingCodeReview",approvalGates:{educational:"approved",production:"approved"},latestProposal:proposal};
    const view = render(<EditWorkspace {...baseProps} scenes={[htmlScene]} sceneSessionId="scene_html" activeTask={review}/>);
    expect(screen.getByText("HTML proposal / attempt 0")).toBeInTheDocument();
    expect(screen.getByRole("button",{name:/Accept & render/})).toBeEnabled();
    const failed:SceneTask = {...review,status:"failed",latestProposal:{...proposal,status:"accepted"},repairAttempts:0,lastRenderFailure:{category:"UNKNOWN_ERROR",message:"HTML source failed mandatory policy validation.",evidence:{stage:"html-static-validation"}}};
    view.rerender(<EditWorkspace {...baseProps} scenes={[htmlScene]} sceneSessionId="scene_html" activeTask={failed}/>);
    expect(screen.getByRole("button",{name:/Repair/})).toBeEnabled();
    expect(screen.getByText("HTML source failed mandatory policy validation.")).toBeInTheDocument();
    view.rerender(<EditWorkspace {...baseProps} scenes={[htmlScene]} sceneSessionId="scene_html" activeTask={{...failed,lastRenderFailure:{category:"MISSING_DEPENDENCY",message:"Chromium is missing.",evidence:{stage:"html-readiness"}}}}/>);
    expect(screen.queryByRole("button",{name:/Repair/})).not.toBeInTheDocument();
    expect(screen.getByText(/diagnostic-only/)).toBeInTheDocument();
  });
});
