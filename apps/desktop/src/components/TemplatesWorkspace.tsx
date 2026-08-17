import { useMemo, useState } from "react";
import { Check, Clipboard, Code2, LoaderCircle, Play, RefreshCw, Search, X } from "lucide-react";
import type { ReferenceTemplateDescriptor, ReferenceTemplateMedia } from "../types/project";
import { localMediaUrl, isDesktopRuntime } from "../services/tauriCommands";

interface Playback {
  templateId: string;
  title: string;
  category: string;
  manimVersion: string;
  description: string;
  videoUrl: string;
  source: string | null;
}

interface Props {
  templates: ReferenceTemplateDescriptor[];
  mediaById: Record<string, ReferenceTemplateMedia>;
  playback: Playback | null;
  renderingTemplateId: string | null;
  renderElapsedMs: number;
  renderError: string | null;
  rendererReady: boolean;
  rendererBusy: boolean;
  loading: boolean;
  onRefresh: () => void;
  onPlay: (templateId: string) => void;
  onCancelRender: () => void;
  onClosePlayback: () => void;
  onCopyReference: (templateId: string) => Promise<void> | void;
  onClose: () => void;
}

const referenceCode = (templateId: string) => `@reference:${templateId}`;

export function TemplatesWorkspace({
  templates, mediaById, playback, renderingTemplateId, renderElapsedMs, renderError,
  rendererReady, rendererBusy, loading, onRefresh, onPlay, onCancelRender, onClosePlayback,
  onCopyReference, onClose,
}: Props) {
  const [query, setQuery] = useState("");
  const [category, setCategory] = useState("All");
  const [copiedId, setCopiedId] = useState<string | null>(null);
  const [sourceOpen, setSourceOpen] = useState(false);
  const categories = useMemo(() => ["All", ...Array.from(new Set(templates.map((item) => item.category)))], [templates]);
  const visible = useMemo(() => {
    const needle = query.trim().toLowerCase();
    return templates.filter((item) => (category === "All" || item.category === category)
      && (!needle || [item.title, item.description, ...item.tags].some((value) => value.toLowerCase().includes(needle))));
  }, [templates, query, category]);
  const playBlocked = !rendererReady ? "Renderer is not ready." : rendererBusy ? "The renderer is busy." : null;

  const copyReference = async (templateId: string) => {
    await onCopyReference(templateId);
    setCopiedId(templateId);
  };

  return <section className="templates-workspace global-reference-workspace" aria-label="Templates page">
    <header className="templates-heading">
      <div><span>Bundled global catalog</span><h2>Templates <small>{templates.length} examples</small></h2><p>Play a template to render its Manim scene, then copy its reference code into any new-scene or scene chat.</p></div>
      <div className="templates-heading-actions"><button aria-label="Refresh templates" onClick={onRefresh} disabled={loading}><RefreshCw className={loading ? "is-spinning" : undefined} size={15}/></button><button aria-label="Close Templates" onClick={onClose}><X size={16}/></button></div>
    </header>
    <div className="template-controls"><label><Search size={14}/><span className="visually-hidden">Search templates</span><input aria-label="Search templates" value={query} onChange={(event) => setQuery(event.target.value)} placeholder="Search templates"/></label><select aria-label="Filter templates by category" value={category} onChange={(event) => setCategory(event.target.value)}>{categories.map((value) => <option key={value}>{value}</option>)}</select></div>
    <div className="template-grid">{visible.map((descriptor) => {
      const media = mediaById[descriptor.id];
      const thumbnailUrl = media?.thumbnailPath
        ? (isDesktopRuntime() ? localMediaUrl(media.thumbnailPath, descriptor.sourceHash) : media.thumbnailPath)
        : null;
      const rendering = renderingTemplateId === descriptor.id;
      const disabled = Boolean(playBlocked) || Boolean(renderingTemplateId);
      return <article className="template-card reference-template-card" key={descriptor.id}>
        <div className="template-thumbnail reference-thumbnail">
          {thumbnailUrl ? <img src={thumbnailUrl} alt="" /> : <span className="reference-thumbnail-fallback">{descriptor.category}</span>}
          {rendering
            ? <div className="template-player-overlay is-loading" role="status"><LoaderCircle className="is-spinning" size={18}/>Rendering {(renderElapsedMs / 1000).toFixed(1)}s<button type="button" onClick={onCancelRender}>Cancel</button></div>
            : <button className="template-play" aria-label={`Play ${descriptor.title}`} disabled={disabled} title={playBlocked ?? undefined} onClick={() => onPlay(descriptor.id)}><Play size={16} fill="currentColor"/></button>}
          <span className="reference-category-chip">{descriptor.category}</span>
        </div>
        <div className="template-card-copy"><h3>{descriptor.title}</h3><p>{descriptor.description}</p><code className="template-reference-code">{referenceCode(descriptor.id)}</code></div>
        <div className="template-card-actions"><button className="template-create" aria-label={`Copy reference for ${descriptor.title}`} onClick={() => void copyReference(descriptor.id)}>{copiedId === descriptor.id ? <Check size={13}/> : <Clipboard size={13}/>} {copiedId === descriptor.id ? "Copied" : "Copy reference"}</button></div>
      </article>;
    })}{visible.length === 0 && !loading && <p className="template-no-results">No templates match this filter.</p>}</div>
    {renderError && <p className="template-render-error" role="alert">{renderError}</p>}

    {playback && <div className="template-preview-backdrop" role="presentation" onMouseDown={onClosePlayback}>
      <section className="template-preview-modal template-video-modal" role="dialog" aria-modal="true" aria-label={`Template preview: ${playback.title}`} onMouseDown={(event) => event.stopPropagation()}>
        <header><div><Play size={17}/><span><strong>{playback.title}</strong><small>{playback.category} · Manim {playback.manimVersion}</small></span></div><button aria-label="Close template preview" onClick={onClosePlayback}><X size={16}/></button></header>
        <div className="template-preview-body template-video-body">
          <video key={playback.videoUrl} src={playback.videoUrl} controls autoPlay playsInline aria-label={`Template video: ${playback.title}`} />
          <p>{playback.description}</p>
          <div className="template-preview-reference"><code>{referenceCode(playback.templateId)}</code><button aria-label={`Copy reference for ${playback.title}`} onClick={() => void copyReference(playback.templateId)}><Clipboard size={13}/>Copy reference</button></div>
          <button className="template-view-source" aria-expanded={sourceOpen} onClick={() => setSourceOpen((open) => !open)}><Code2 size={13}/>{sourceOpen ? "Hide source" : "View source"}</button>
          {sourceOpen && playback.source && <pre><code>{playback.source}</code></pre>}
        </div>
      </section>
    </div>}
  </section>;
}
