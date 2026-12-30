import { useState } from "react";
import { ArrowUpRight, Clapperboard } from "lucide-react";
import type { SceneTask, StartSuggestedSceneRequest, SuggestedScene } from "../types/agent";
import type { EducationPackageRef, SceneEngineKind } from "../types/project";
import { SceneEnginePicker } from "./CreateSceneDialog";
import "./ProjectSceneSuggestions.css";

interface Props {
  task:SceneTask;
  sceneTasks:SceneTask[];
  activeEducationPackage?:EducationPackageRef|null;
  busy?:boolean;
  onBuild?:(request:StartSuggestedSceneRequest)=>Promise<void>;
  onOpenTask?:(taskId:string)=>void;
  defaultSceneEngine?:SceneEngineKind;
  onCreateManualScene?:(engineKind:SceneEngineKind,title?:string)=>void;
  /** The chapter's lessons. A built scene goes to the lesson chosen here. */
  lessons?:Array<{id:string;title:string}>;
  lessonId?:string;
}

export function ProjectSceneSuggestions({task,sceneTasks,activeEducationPackage,busy,onBuild,onOpenTask,defaultSceneEngine,onCreateManualScene,lessons=[],lessonId}:Props) {
  const [pending,setPending]=useState<string|null>(null);
  const [error,setError]=useState<string|null>(null);
  const [chosenEngine,setChosenEngine]=useState<SceneEngineKind>();
  const [chosenLesson,setChosenLesson]=useState<string>();
  const targetLesson=lessons.some(lesson=>lesson.id===chosenLesson)?chosenLesson:lessonId;
  const engine=chosenEngine ?? defaultSceneEngine ?? "manim";
  const curriculum=task.artifacts.curriculum;
  const scenes=curriculum?.content.suggestedScenes as SuggestedScene[]|undefined;
  if (!scenes?.length) return null;
  const activeRef=activeEducationPackage?.artifacts.find(ref=>ref.artifactId===curriculum.artifactId);
  const current=task.status==="completed" && activeEducationPackage?.taskId===task.taskId && activeRef?.revision===curriculum.revision && activeRef.contentHash===curriculum.contentHash;
  const coverage=curriculum.content.sourceCoverage as {totalSections:number;coveredSections:number;omittedSections:number;truncated:boolean;outlineOnlySections?:number}|undefined;
  const omitted=curriculum.content.omittedSections as Array<{sectionId:string;reason:string;sectionPath?:string[]}>|undefined;
  const build=async (id:string)=>{
    if (!onBuild || pending) return;
    setPending(id);setError(null);
    try { await onBuild({curriculumArtifactId:curriculum.artifactId,curriculumRevision:curriculum.revision,curriculumContentHash:curriculum.contentHash,suggestionId:id,engineKind:engine,...(targetLesson?{lessonId:targetLesson}:{})}); }
    catch (caught) { setError(String(caught)); }
    finally {setPending(null);}
  };
  return <section className="project-scene-suggestions" aria-label="Suggested scenes">
    <header><Clapperboard size={16}/><div><h3>Suggested scenes</h3><p>{scenes.length} scenes · {scenes.reduce((sum,scene)=>sum+scene.estimatedSeconds,0)} seconds total</p></div></header>
    {!current && <p className="suggestions-note">Approve this teaching plan to build its suggested scenes. Existing scene chats keep their approved plan revision.</p>}
    {current && onCreateManualScene && <SceneEnginePicker value={engine} onChange={setChosenEngine} disabled={Boolean(pending)}/>}
    {current && lessons.length>1 && <label><span>Lesson for built scenes</span>{" "}<select value={targetLesson} disabled={Boolean(pending)} onChange={event=>setChosenLesson(event.target.value)}>{lessons.map(lesson=><option key={lesson.id} value={lesson.id}>{lesson.title}</option>)}</select></label>}
    {coverage && <div className="suggestions-coverage"><p>{coverage.coveredSections} of {coverage.totalSections} source sections assigned · {coverage.omittedSections} not assigned</p><small>Assignment records the planned coverage; headings alone do not establish that every detail is explained.</small>{Boolean(coverage.outlineOnlySections) && <p>{coverage.outlineOnlySections} assigned sections have outline context only; their scene builds will retrieve focused source excerpts.</p>}{coverage.truncated && <p role="status">The source outline was truncated to fit the context budget. Whole-document coverage is incomplete.</p>}</div>}
    {Boolean(omitted?.length) && <details><summary>Sections left out ({omitted!.length})</summary><ul>{omitted!.map(item=><li key={item.sectionId}><strong>{item.sectionPath?.join(" › ") || "Document section"}</strong>: {item.reason}</li>)}</ul></details>}
    <ol>{scenes.map((scene,index)=>{
      const linked=sceneTasks.find(candidate=>candidate.suggestedSceneRef?.suggestionId===scene.id && candidate.suggestedSceneRef.curriculumArtifactId===curriculum.artifactId && candidate.suggestedSceneRef.curriculumRevision===curriculum.revision && candidate.suggestedSceneRef.curriculumContentHash===curriculum.contentHash);
      return <li key={scene.id}>
        <div className="suggestion-number" aria-hidden="true">{index+1}</div>
        <div className="suggestion-copy"><h4>{scene.title}<span>{scene.estimatedSeconds}s</span></h4><p>{scene.objective}</p>{scene.sourceSections.length>0 && <p className="suggestion-sources">{scene.sourceSections.map(section=><span key={section.sectionId}>{section.sectionPath.join(" › ") || "Document introduction"} · lines {section.startLine}–{section.endLine}</span>)}</p>}<small>Curriculum {scene.curriculumActs.map(act=>`act ${act}`).join(", ")}{linked?` · ${linked.status.replace(/([A-Z])/g," $1").toLowerCase()}`:""}</small></div>
        {linked ? <button type="button" disabled={!onOpenTask} onClick={()=>onOpenTask?.(linked.taskId)} aria-label={`Open chat for ${scene.title}`}>Open chat <ArrowUpRight size={13}/></button> : <button type="button" disabled={!current || busy || Boolean(pending) || !onBuild} onClick={()=>void build(scene.id)} aria-label={`Build scene ${index+1}: ${scene.title}`}>{pending===scene.id?"Starting…":"Build scene"}</button>}
      </li>;
    })}</ol>
    <p className="suggestions-note">Build one scene at a time. Each opens its own chat, keeps the confirmed {engine === "html" ? "HTML" : "Manim"} engine, and keeps production and code review. This list preserves teaching order; building a scene does not reorder existing timeline scenes.</p>
    {error && <p role="alert">{error}</p>}
  </section>;
}
