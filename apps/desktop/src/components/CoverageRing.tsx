import { buildSequenceLayout, type ProjectSoundtrack } from "../sequence/layout";
import type { SceneRecord } from "../types/project";

interface Props {
  soundtrack: ProjectSoundtrack;
  scenes: SceneRecord[];
  pendingCreateSeconds: number;
}

export function CoverageRing({ soundtrack, scenes, pendingCreateSeconds }: Props) {
  const layout = buildSequenceLayout(scenes.map((scene) => ({
    id: scene.id,
    title: scene.title,
    durationSeconds: scene.durationSeconds,
    clipDurationSeconds: scene.status === "ready" ? scene.durationSeconds : null,
    slotStartSeconds: scene.slotStartSeconds ?? null,
    transitionOut: scene.transitionOut,
    previewPath: scene.previewPath,
    status: scene.status,
  })), soundtrack, pendingCreateSeconds);
  const radius = 11;
  const circumference = 2 * Math.PI * radius;
  const fitted = Math.min(1, layout.fittedSeconds / soundtrack.durationSeconds);
  const planned = Math.min(1, (layout.fittedSeconds + layout.plannedSeconds) / soundtrack.durationSeconds);
  const title = layout.overshoot
    ? "Soundtrack coverage is over 100%. Shorten a slot or accept a hold or silent tail."
    : `Soundtrack coverage ${Math.round(Math.min(100, planned * 100))}%`;
  return <svg className={`coverage-ring ${layout.overshoot ? "is-overshoot" : ""}`} viewBox="0 0 28 28" aria-label={title} role="img">
    <circle cx="14" cy="14" r={radius} fill="none" stroke="#24344c" strokeWidth="3" />
    <circle cx="14" cy="14" r={radius} fill="none" stroke="#6d8aa6" strokeWidth="3" strokeDasharray={`${planned * circumference} ${circumference}`} strokeDashoffset={circumference * 0.25} strokeLinecap="butt" className="coverage-planned" />
    <circle cx="14" cy="14" r={radius} fill="none" stroke="#8dddcf" strokeWidth="3" strokeDasharray={`${fitted * circumference} ${circumference}`} strokeDashoffset={circumference * 0.25} strokeLinecap="butt" />
  </svg>;
}
