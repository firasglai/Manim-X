import { useState } from "react";
import { Pause, Play } from "lucide-react";
import type { SceneSummary } from "../state/studioStore";

interface TimelinePanelProps {
  scenes: SceneSummary[]; activeSceneId: string; playheadSeconds: number; isPlaying: boolean;
  onSelectScene: (sceneId: string) => void; onPlayheadChange: (seconds: number) => void;
  onPlayingChange: (playing: boolean) => void; onReorder: (sceneOrder: string[]) => void;
}
export function TimelinePanel({ scenes, activeSceneId, playheadSeconds, isPlaying, onSelectScene, onPlayheadChange, onPlayingChange, onReorder }: TimelinePanelProps) {
  const [dragged, setDragged] = useState<string | null>(null);
  const totalDuration = Math.max(1, scenes.reduce((total, scene) => total + Math.max(scene.durationSeconds, 1), 0));
  const drop = (target: string) => {
    if (!dragged || dragged === target) return;
    const order = scenes.map((scene) => scene.id); const from = order.indexOf(dragged); const to = order.indexOf(target);
    order.splice(from, 1); order.splice(to, 0, dragged); setDragged(null); onReorder(order);
  };
  return <section className="timeline-panel" aria-label="Project timeline"><button type="button" className="timeline-play" aria-label={isPlaying ? "Pause timeline" : "Play timeline"} onClick={() => onPlayingChange(!isPlaying)}>{isPlaying ? <Pause size={20} /> : <Play size={20} />}</button><div className="timeline-main"><div className="timeline-ruler" aria-hidden="true">{Array.from({ length: Math.ceil(totalDuration) + 1 }, (_, second) => <span key={second}>{second}s</span>)}</div><div className="timeline-track-shell"><div className="timeline-scenes">{scenes.map((scene) => <button type="button" draggable key={scene.id} className={scene.id === activeSceneId ? "is-active" : ""} style={{ width: `${(Math.max(scene.durationSeconds, 1) / totalDuration) * 100}%` }} onDragStart={() => setDragged(scene.id)} onDragOver={(event) => event.preventDefault()} onDrop={() => drop(scene.id)} onClick={() => onSelectScene(scene.id)}><span>{scene.className}</span><small>{scene.durationLabel}</small></button>)}</div><div className="timeline-playhead" style={{ left: `${Math.min(100, (playheadSeconds / totalDuration) * 100)}%` }}><span>{`00:${String(Math.round(playheadSeconds)).padStart(2, "0")}`}</span></div><input type="range" min="0" max={totalDuration} step="0.1" value={Math.min(playheadSeconds,totalDuration)} aria-label="Timeline playhead" onChange={(event) => onPlayheadChange(Number(event.target.value))} /></div></div></section>;
}