import { useCallback, useEffect, useLayoutEffect, useMemo, useRef, useState } from "react";
import { MousePointer2, Pause, Play, X } from "lucide-react";
import { closeHtmlLayoutPreview, isDesktopRuntime, listenToHtmlLayoutPreviewRevoked, openHtmlLayoutPreview } from "../services/tauriCommands";
import { clearHtmlSelection, useHtmlLayoutStore } from "../state/htmlLayoutStore";
import type { AspectRatio, SceneSummary } from "../state/studioStore";
import { withoutRuntimePaths } from "../state/failureEvidence";
import {
  exactMessage, isCapability, isHtmlSelection, isLayoutReport, isPreviewSession, isRecord, isSceneTime,
  type HtmlLayoutPreviewSession, type HtmlPreviewRevocationReason, type HtmlSelection, type LayoutBounds, type LayoutRule,
} from "../types/htmlLayout";
import "./HtmlLayoutPreview.css";

export interface HtmlLayoutPreviewProps {
  scene: SceneSummary;
  projectKey: string;
  sourceHash: string;
  previewIdentity: string;
  dirty: boolean;
  aspectRatio: AspectRatio;
  names?: Record<string, string>;
  onOpen?: () => void;
  onOpenChat?: () => void;
  onExport?: () => void;
  exportDisabled?: boolean;
}

const ruleLabels: Record<LayoutRule, string> = {
  HTML_LAYOUT_SAFE_FRAME: "Outside safe frame",
  HTML_LAYOUT_WRONG_AREA: "Outside assigned area",
  HTML_LAYOUT_OVERLAP: "Overlapping objects",
  HTML_LAYOUT_SMALL_TEXT: "Small text",
  HTML_LAYOUT_FOCUS: "Competing focal objects",
  HTML_LAYOUT_LIFECYCLE: "Visible after removal",
};
const coverageLabels: Record<string, string> = {
  "missing-registry": "No semantic object registry",
  "missing-approved-spec": "No approved scene specification",
  "unmapped-object": "Unmapped objects",
  "ambiguous-mapping": "Ambiguous object mapping",
  "unmeasured-object": "Unmeasured objects",
  "sample-limit": "Sampling limit reached",
  "probe-unavailable": "Layout measurement unavailable",
  "finding-limit": "Findings limit reached",
};
const seconds = (time: number) => `${time.toFixed(2)} s`;
const revocationNotices: Record<HtmlPreviewRevocationReason, string> = {
  closed: "The live HTML preview was closed. Open it again to select an object.",
  stale: "The live HTML preview is out of date because the scene changed. Open it again to select an object.",
  expired: "The live HTML preview expired. Open it again to select an object.",
  "project-changed": "The live HTML preview was closed because the project changed. Open it again to select an object.",
  submitted: "The selected object was sent with your follow-up. Open the live HTML preview again to select another object.",
};

interface Lease {
  cancelled: boolean;
  capability: string | null;
  loads: number;
  ready?: boolean;
  unlisten?: () => void;
  revoked: Map<string, HtmlPreviewRevocationReason>;
}
type ControlAction = "sync" | "pause" | "play" | "seek" | "update";

/** Separate authoring preview. The existing MP4 player remains responsible for rendered playback. */
export function HtmlLayoutPreview(props: HtmlLayoutPreviewProps) {
  const current: Array<string | number | boolean> = [props.projectKey, props.scene.id, props.scene.engineKind ?? "manim", props.sourceHash, props.scene.code, props.dirty, props.previewIdentity, props.scene.durationSeconds, props.aspectRatio];
  const [identity, setIdentity] = useState({ current, key: 0 });
  let key = identity.key;
  if (current.some((value, index) => value !== identity.current[index])) {
    key += 1;
    setIdentity({ current, key });
  }
  if (props.scene.engineKind !== "html") return null;
  return <LivePreview key={key} {...props} />;
}

function LivePreview(props: HtmlLayoutPreviewProps) {
  const { scene, sourceHash, dirty, aspectRatio } = props;
  const [session, setSession] = useState<HtmlLayoutPreviewSession | null>(null);
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [time, setTime] = useState(0);
  const [playing, setPlaying] = useState(false);
  const [showAreas, setShowAreas] = useState(false);
  const [showFindings, setShowFindings] = useState(false);
  const [selectionMode, setSelectionMode] = useState<"object" | "group">("object");
  const [findingLimit, setFindingLimit] = useState(50);
  const frameRef = useRef<HTMLIFrameElement>(null);
  const leaseRef = useRef<Lease | null>(null);
  const mounted = useRef(true);
  const storedDraft = useHtmlLayoutStore((state) => state.draft);
  const notice = useHtmlLayoutStore((state) => state.notice);
  const draft = session && storedDraft?.capability === session.capability ? storedDraft : null;

  const report = useMemo(() => session && isLayoutReport(session.layoutReport)
    && session.layoutReport.sceneId === scene.id && session.layoutReport.sourceHash === sourceHash
    ? session.layoutReport : null, [session, scene.id, sourceHash]);
  const registry = useMemo(() => session?.objects ?? [], [session]);
  const duration = Math.min(600, Math.max(0, session?.durationSeconds ?? scene.durationSeconds ?? 0));
  const nameOf = useCallback((objectId: string) => {
    const name = registry.find((entry) => entry.objectId === objectId)?.name ?? props.names?.[objectId];
    return name && name !== objectId ? `${name} (${objectId})` : objectId;
  }, [props.names, registry]);

  const sample = useMemo(() => {
    if (!report?.samples.length) return null;
    return report.samples.reduce((nearest, candidate) =>
      Math.abs(candidate.timeSeconds - time) < Math.abs(nearest.timeSeconds - time) ? candidate : nearest);
  }, [report, time]);

  const release = useCallback((reason: string | null = null) => {
    const lease = leaseRef.current;
    leaseRef.current = null;
    if (lease) {
      lease.cancelled = true;
      lease.unlisten?.();
      lease.unlisten = undefined;
      lease.revoked.clear();
      const capability = lease.capability;
      lease.capability = null;
      if (capability) {
        void closeHtmlLayoutPreview(capability).catch((reason: unknown) => {
          useHtmlLayoutStore.setState({ notice: `The live HTML preview closed, but the host could not confirm revocation: ${withoutRuntimePaths(reason instanceof Error ? reason.message : String(reason))}` });
        });
      }
      const state = useHtmlLayoutStore.getState();
      if (state.revoke === revokeRef.current) {
        useHtmlLayoutStore.setState({ activeCapability: null, draft: null, revoke: null, notice: reason });
      }
    }
    if (mounted.current) {
      setSession(null); setLoading(false); setTime(0); setPlaying(false);
      setShowAreas(false); setShowFindings(false); setSelectionMode("object"); setFindingLimit(50);
    }
  }, []);

  const revokeRef = useRef<() => void>(() => undefined);

  useLayoutEffect(() => {
    mounted.current = true;
    return () => {
      mounted.current = false;
      if (leaseRef.current) release("The live HTML preview was closed. Open it again to select an object from the current scene.");
    };
  }, [release]);

  const awaitingPause = useRef(false);
  const awaitingPlay = useRef(false);
  const control = useRef<{ session: HtmlLayoutPreviewSession | null; time: number; playing: boolean; selection: HtmlSelection | null; selectionMode: "object" | "group"; areas: unknown[]; findings: unknown[] }>({
    session: null, time: 0, playing: false, selection: null, selectionMode: "object", areas: [], findings: [],
  });

  const sampledFindings = useMemo(() => report && sample
    ? report.findings.filter((finding) => finding.timeSeconds === sample.timeSeconds) : [], [report, sample]);

  control.current = {
    session, time, playing, selection: draft?.selection ?? null, selectionMode,
    areas: showAreas ? (session?.areas ?? []).map((area) => ({
      id: area.id, name: area.name,
      bounds: { left: area.bounds.xMin, bottom: area.bounds.yMin, right: area.bounds.xMax, top: area.bounds.yMax },
    })) : [],
    findings: showFindings ? sampledFindings.slice(0, 256).map((finding) => ({
      ruleId: finding.ruleId, timeSeconds: finding.timeSeconds, objectIds: finding.objectIds,
      bounds: (sample?.objects ?? []).filter((object) => finding.objectIds.includes(object.objectId) && object.visibility === "visible" && object.bounds)
        .map((object) => object.bounds as LayoutBounds),
    })) : [],
  };

  const send = useCallback((action: ControlAction, overrides: Partial<{ time: number; playing: boolean; selection: HtmlSelection | null }> = {}) => {
    const state = { ...control.current, ...overrides };
    const currentSession = state.session;
    const lease = leaseRef.current;
    if (!currentSession || !lease || lease.cancelled || lease.capability !== currentSession.capability) return;
    control.current = state;
    const target = frameRef.current?.contentWindow;
    if (!target) return;
    const { capability } = currentSession;
    // The opaque sandboxed frame has no addressable origin; the target is the specific iframe window.
    const post = (message: { action: "pause" | "play" } | { action: "seek"; timeSeconds: number } | { action: "highlight"; objectId: string | null }) => {
      target.postMessage({ type: "evs:html-control", capability, ...message }, "*");
    };
    const highlight = () => post({ action: "highlight", objectId: state.selection?.objectId ?? null });
    // The host adapter uses this message for child-owned overlays and object/group selection mode.
    const updateOverlays = () => target.postMessage({
      type: "evs:html-preview-control",
      capability,
      sceneId: currentSession.sceneId,
      sourceHash: currentSession.sourceHash,
      action: "update",
      timeSeconds: state.time,
      playing: state.playing,
      selectionMode: state.selectionMode,
      selection: state.selection,
      overlays: { areas: state.areas, findings: state.findings },
    }, "*");

    switch (action) {
      case "sync":
        post({ action: "seek", timeSeconds: state.time });
        highlight();
        updateOverlays();
        if (state.playing) post({ action: "play" });
        break;
      case "pause":
        post({ action: "pause" });
        break;
      case "seek":
        post({ action: "seek", timeSeconds: state.time });
        highlight();
        break;
      case "play":
        // The child restarts from zero when it has reached the end.
        post({ action: "play" });
        highlight();
        break;
      case "update":
        if ("selection" in overrides) highlight();
        updateOverlays();
        break;
    }
  }, []);

  const overlaySignature = useRef({ draft, showAreas, showFindings, selectionMode });
  useEffect(() => {
    const previous = overlaySignature.current;
    overlaySignature.current = { draft, showAreas, showFindings, selectionMode };
    if (!session) return;
    if (previous.draft !== draft) {
      send("update", { selection: draft?.selection ?? null });
    } else if (previous.showAreas !== showAreas || previous.showFindings !== showFindings || previous.selectionMode !== selectionMode) {
      send("update");
    }
  }, [draft, showAreas, showFindings, selectionMode, session, send]);

  const open = async () => {
    if (leaseRef.current || dirty) return;
    const lease: Lease = { cancelled: false, capability: null, loads: 0, revoked: new Map() };
    useHtmlLayoutStore.getState().revoke?.();
    leaseRef.current = lease;
    const revoke = () => release("The live HTML preview was closed because the scene, source, or project changed. Open it again to select an object.");
    revokeRef.current = revoke;
    useHtmlLayoutStore.setState({ activeCapability: null, draft: null, notice: null, revoke });
    setError(null); setLoading(true);
    props.onOpen?.();
    try {
      // Subscribe before opening so a revocation during startup cannot be missed.
      if (isDesktopRuntime()) {
        let stop: () => void;
        try {
          stop = await listenToHtmlLayoutPreviewRevoked((event) => {
            if (lease.cancelled || leaseRef.current !== lease
              || !exactMessage(event, ["capability", "sceneId", "reason"])
              || !isCapability(event.capability) || event.sceneId !== scene.id
              || typeof event.reason !== "string" || !Object.prototype.hasOwnProperty.call(revocationNotices, event.reason)) return;
            const reason = event.reason as HtmlPreviewRevocationReason;
            if (lease.capability === event.capability) {
              release(revocationNotices[reason]);
            } else if (lease.capability === null && lease.revoked.size < 32) {
              lease.revoked.set(event.capability, reason);
            }
          });
        } catch {
          throw new Error("The live HTML preview could not monitor its session and was closed. Open it again to continue.");
        }
        if (lease.cancelled || leaseRef.current !== lease) {
          stop();
          return;
        }
        lease.unlisten = stop;
      }
      const value = await openHtmlLayoutPreview(scene.id);
      const capability = isRecord(value) && isCapability(value.capability) ? value.capability : null;
      if (lease.cancelled || leaseRef.current !== lease) {
        if (capability) await closeHtmlLayoutPreview(capability);
        return;
      }
      lease.capability = capability;
      const revoked = capability ? lease.revoked.get(capability) : undefined;
      lease.revoked.clear();
      if (revoked) {
        release(revocationNotices[revoked]);
        return;
      }
      if (!isPreviewSession(value)) throw new Error("The host returned an invalid live HTML preview.");
      if (value.sceneId !== scene.id || !sourceHash || value.sourceHash !== sourceHash) {
        throw new Error("The live HTML preview does not match the saved scene. Save or reload the scene and try again.");
      }
      useHtmlLayoutStore.setState({ activeCapability: value.capability, draft: null });
      setTime(0); setPlaying(false);
      setSession(value);
      setLoading(false);
    } catch (reason) {
      if (!lease.cancelled && leaseRef.current === lease) {
        release();
        setError(withoutRuntimePaths(reason instanceof Error ? reason.message : String(reason)));
      }
    }
  };

  const latest = useRef({ registry, duration, nameOf });
  latest.current = { registry, duration, nameOf };

  useEffect(() => {
    if (!session) return;
    const receive = (event: MessageEvent) => {
      const lease = leaseRef.current;
      const frame = frameRef.current?.contentWindow;
      if (!lease || lease.cancelled || lease.capability !== session.capability || !frame || event.source !== frame || event.origin !== "null") return;
      const data: unknown = event.data;
      if (!isRecord(data) || data.capability !== session.capability) return;

      if (data.type === "evs:html-selection") {
        const selection = data.selection;
        const valid = exactMessage(data, ["type", "capability", "selection"]) && isHtmlSelection(selection)
          && selection.sceneId === session.sceneId && selection.sourceHash === session.sourceHash
          && selection.timeSeconds <= latest.current.duration
          && (control.current.playing || Math.abs(selection.timeSeconds - control.current.time) <= 0.001)
          && latest.current.registry.some((entry) => entry.objectId === selection.objectId && entry.kind === selection.kind);
        if (!valid) {
          clearHtmlSelection();
          setError("The live preview sent an invalid or stale selection. Select the object again.");
          send("update", { selection: null });
          return;
        }
        const selected: HtmlSelection = {
          schemaVersion: 1, sceneId: selection.sceneId, sourceHash: selection.sourceHash,
          kind: selection.kind, objectId: selection.objectId, timeSeconds: selection.timeSeconds,
        };
        awaitingPause.current = false;
        setError(null); setPlaying(false); setTime(selected.timeSeconds);
        useHtmlLayoutStore.setState({ draft: { capability: session.capability, selection: selected, name: latest.current.nameOf(selected.objectId) } });
        send("seek", { time: selected.timeSeconds, playing: false, selection: selected });
        return;
      }

      if (data.type === "evs:html-ready" && exactMessage(data, ["type", "capability", "sceneId", "sourceHash"])
        && data.sceneId === session.sceneId && data.sourceHash === session.sourceHash) {
        lease.ready = true;
        send("sync");
      } else if (data.type === "evs:html-time"
        && exactMessage(data, ["type", "capability", "timeSeconds", "playing"])
        && isSceneTime(data.timeSeconds) && data.timeSeconds <= latest.current.duration && typeof data.playing === "boolean") {
        if (!control.current.playing && !(awaitingPause.current && !data.playing)) return;
        // Ignore delayed acknowledgements from earlier paused controls after playback resumes.
        if (control.current.playing && !data.playing
          && (awaitingPlay.current || data.timeSeconds < latest.current.duration)) return;
        if (data.playing) awaitingPlay.current = false;
        awaitingPause.current = false;
        setTime(data.timeSeconds);
        setPlaying(data.playing);
        control.current.time = data.timeSeconds;
        control.current.playing = data.playing;
      }
    };
    window.addEventListener("message", receive);
    return () => window.removeEventListener("message", receive);
  }, [session, send]);

  useEffect(() => {
    if (!session?.expiresInSeconds) return;
    const timer = window.setTimeout(() => {
      release("The live HTML preview expired. Open it again to select an object.");
    }, session.expiresInSeconds * 1000);
    return () => window.clearTimeout(timer);
  }, [session, release]);

  const seek = (value: number) => {
    if (!Number.isFinite(value)) return;
    const next = Math.min(duration, Math.max(0, value));
    awaitingPause.current = false;
    clearHtmlSelection();
    setTime(next); setPlaying(false);
    send("seek", { time: next, playing: false, selection: null });
  };
  const pause = () => {
    awaitingPause.current = control.current.playing;
    setPlaying(false);
    send("pause", { playing: false });
  };
  const play = () => {
    awaitingPause.current = false;
    awaitingPlay.current = true;
    clearHtmlSelection();
    const start = time >= duration ? 0 : time;
    setTime(start); setPlaying(true);
    send("play", { time: start, playing: true, selection: null });
  };

  // Findings overlays change as playback reaches another sampled moment.
  const sampleTime = sample?.timeSeconds;
  const previousSample = useRef(sampleTime);
  useEffect(() => {
    if (previousSample.current === sampleTime) return;
    previousSample.current = sampleTime;
    if (session && showFindings) send("update");
  }, [sampleTime, session, showFindings, send]);

  if (!session && !loading) {
    return <div className="html-layout-launcher">
      <button type="button" disabled={dirty} onClick={() => void open()}><MousePointer2 size={14} aria-hidden/> Open live HTML preview</button>
      {dirty && <span>Save the scene to open its live HTML preview.</span>}
      {notice && <span role="status">{notice}</span>}
      {error && <span role="alert">{error}</span>}
    </div>;
  }

  const [frameWidth, frameHeight] = report ? [report.viewport.width, report.viewport.height] : aspectRatio.split(":").map(Number);
  const ratio = `${frameWidth} / ${frameHeight}`;
  return <section className="html-layout-preview" aria-label="Live HTML authoring preview">
    <header className="html-layout-heading">
      <strong>Live HTML preview</strong><span>{scene.title}</span>
      <button type="button" aria-label="Close live HTML preview" onClick={() => { release(); setError(null); }}><X size={14}/></button>
    </header>
    {loading || !session ? <p role="status">Opening live HTML preview…</p> : <>
      <div className="html-layout-stage">
        <iframe key={session.capability} ref={frameRef} title={`Live HTML preview of ${scene.title}`} src={session.url}
          sandbox="allow-scripts" referrerPolicy="no-referrer" style={{ aspectRatio: ratio, width: `min(100%, ${Math.round(520 * frameWidth / frameHeight)}px)` }}
          onLoad={() => {
            const lease = leaseRef.current;
            if (!lease || lease.cancelled) return;
            lease.loads += 1;
            if (lease.loads > 1) {
              release("The live HTML preview navigated away and was closed. Open it again to continue.");
              return;
            }
            if (!lease.ready) send("sync");
          }}/>
      </div>
      <div className="html-layout-controls">
        {playing
          ? <button type="button" onClick={pause}><Pause size={13} aria-hidden/> Pause</button>
          : <button type="button" disabled={duration <= 0} onClick={play}><Play size={13} aria-hidden/> Play</button>}
        <label className="html-layout-seek">Live HTML time
          <input type="range" aria-label="Live HTML time" min={0} max={duration} step={0.01} value={time} disabled={duration <= 0}
            onChange={(event) => seek(Number(event.target.value))}/>
        </label>
        <output>{seconds(time)} / {seconds(duration)}</output>
      </div>
      <div className="html-layout-controls">
        <label>Select <select aria-label="HTML selection type" value={selectionMode} onChange={(event) => setSelectionMode(event.target.value === "group" ? "group" : "object")}>
          <option value="object">Object</option><option value="group">Group</option>
        </select></label>
        <label><input type="checkbox" checked={showAreas} onChange={(event) => setShowAreas(event.target.checked)}/> Show areas</label>
        <label><input type="checkbox" checked={showFindings} onChange={(event) => setShowFindings(event.target.checked)}/> Show findings</label>
      </div>
      <div className="html-layout-selection" aria-live="polite">
        {draft ? <>
          <strong>Selected {draft.selection.kind}: {draft.name}</strong>
          <span>at {seconds(draft.selection.timeSeconds)} · attached to the local follow-up draft</span>
          <button type="button" onClick={() => clearHtmlSelection()}>Clear selection</button>
          {props.onOpenChat && <button type="button" onClick={props.onOpenChat}>Write follow-up</button>}
        </> : <span>{registry.length ? "Click an object or group in the live preview to attach it to a follow-up." : "This scene has no mapped objects available for selection."}</span>}
      </div>
      {error && <p role="alert">{error}</p>}
      {showAreas && <div className="html-layout-details">
        {session.areas.length
          ? <ul aria-label="Approved areas">{session.areas.map((area) => <li key={area.id}>{area.name}</li>)}</ul>
          : <p>No approved areas are available.</p>}
      </div>}
      <div className="html-layout-details">
        <p role="status">
          {!report
            ? session.layoutReport != null
              ? "Layout evidence is unavailable because it is invalid or belongs to another source revision."
              : "Layout evidence is unavailable. Render the scene and reopen this preview to see measurements."
            : report.coverage.state === "partial"
              ? `Partial layout coverage: ${report.samples.length} sampled moments. ${report.coverage.reasons.map((reason) => coverageLabels[reason] ?? reason).join(", ")}.`
              : `Layout checked at ${report.samples.length} sampled moments. Moments between samples were not checked.`}
        </p>
        {report && <>
          <p>{report.findings.length
            ? `${report.findings.length} advisory layout ${report.findings.length === 1 ? "warning" : "warnings"}.`
            : "No layout warnings were recorded for the sampled moments."} Layout warnings are advisory and do not prevent export.</p>
          {showFindings && <>
            {sample && <p>Overlay shows the nearest sampled moment: {seconds(sample.timeSeconds)}.</p>}
            <ul aria-label="Layout findings">{report.findings.slice(0, findingLimit).map((finding, index) => <li key={`${finding.ruleId}-${finding.timeSeconds}-${index}`}>
              <button type="button" onClick={() => seek(finding.timeSeconds)}>{seconds(finding.timeSeconds)}</button>{" "}
              <strong>{ruleLabels[finding.ruleId]}</strong> · {finding.objectIds.map(nameOf).join(", ")} · {finding.phaseId}
              {finding.areaId ? ` · ${session.areas.find((area) => area.id === finding.areaId)?.name ?? finding.areaId}` : ""}
              {" · "}{Number(finding.measuredValue.toFixed(3))} {finding.unit}
            </li>)}</ul>
            {report.findings.length > findingLimit && <button type="button" onClick={() => setFindingLimit((limit) => limit + 50)}>Show more findings</button>}
            <details><summary>Measurement thresholds</summary>
              <p>{report.thresholds.version}: overflow above {report.thresholds.overflowPixels} px; overlap above {report.thresholds.overlapRatio * 100}%; text below {report.thresholds.minTextPixels1080p} px at 1080p. Bounding boxes are approximate.</p>
            </details>
          </>}
        </>}
        {props.onExport && <button type="button" disabled={props.exportDisabled} onClick={props.onExport}>Export project</button>}
      </div>
    </>}
  </section>;
}
