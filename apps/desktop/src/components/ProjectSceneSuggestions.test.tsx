import { fireEvent, render, screen, waitFor } from "@testing-library/react";
import { describe, expect, it, vi } from "vitest";
import { ProjectSceneSuggestions } from "./ProjectSceneSuggestions";
import type { SceneTask } from "../types/agent";

const reference={artifactId:"curriculum_plan",revision:2,contentHash:"a".repeat(64)};
const scene={id:"suggestion_1",title:"Understand the definition",objective:"Explain the idea carefully.",estimatedSeconds:17,curriculumActs:[1],sourceSections:[{sectionId:"section_0123456789abcdef",citationId:"SRC_LATEX",sectionPath:["Definitions"],startLine:4,endLine:18}]};
const task={taskId:"plan_1",status:"completed",artifacts:{curriculum:{...reference,artifactType:"curriculum",status:"approved",content:{suggestedScenes:[scene],sourceCoverage:{totalSections:3,coveredSections:1,omittedSections:2,truncated:true,outlineOnlySections:1},omittedSections:[{sectionId:"section_ffffffffffffffff",reason:"Needs more runtime"}]}}}} as unknown as SceneTask;
const active={taskId:task.taskId,artifacts:[reference]};

describe("ProjectSceneSuggestions",()=>{
  it("requires the exact approved current plan and sends identifiers only",async()=>{
    const onBuild=vi.fn().mockResolvedValue(undefined);
    const view=render(<ProjectSceneSuggestions task={{...task,status:"waitingEducationalApproval"}} sceneTasks={[]} activeEducationPackage={active} onBuild={onBuild}/>);
    expect((screen.getByRole("button",{name:/Build scene/}) as HTMLButtonElement).disabled).toBe(true);
    view.rerender(<ProjectSceneSuggestions task={task} sceneTasks={[]} activeEducationPackage={active} onBuild={onBuild}/>);
    fireEvent.click(screen.getByRole("button",{name:/Build scene/}));
    await waitFor(()=>expect(onBuild).toHaveBeenCalledWith({curriculumArtifactId:reference.artifactId,curriculumRevision:2,curriculumContentHash:reference.contentHash,suggestionId:scene.id,engineKind:"manim"}));
    expect(screen.getByText(/1 of 3 source sections assigned/)).toBeTruthy();
    expect(screen.getByText(/outline was truncated/)).toBeTruthy();
  });
  it("opens the linked task after reopen instead of offering duplicate build",()=>{
    const onOpen=vi.fn();
    const linked={...task,taskId:"scene_task_1",suggestedSceneRef:{curriculumArtifactId:reference.artifactId,curriculumRevision:2,curriculumContentHash:reference.contentHash,suggestionId:scene.id,curriculumActs:[1]}} as SceneTask;
    render(<ProjectSceneSuggestions task={task} sceneTasks={[linked]} activeEducationPackage={active} onOpenTask={onOpen}/>);
    fireEvent.click(screen.getByRole("button",{name:/Open chat/}));
    expect(onOpen).toHaveBeenCalledWith("scene_task_1");
    expect(screen.queryByRole("button",{name:/Build scene/})).toBeNull();
  });
});
