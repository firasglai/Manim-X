import { useMemo, useState } from "react";
import { AlertTriangle, Code2, LayoutTemplate, Plus, RefreshCw, Search } from "lucide-react";
import type { TemplateContent, TemplateLibrarySnapshot } from "../types/project";

interface Props {
  projectOpen: boolean;
  snapshot: TemplateLibrarySnapshot | null;
  source: TemplateContent | null;
  loading: boolean;
  thumbnailUrl: (relativePath: string, hash: string) => string | null;
  onInitialize: () => void;
  onRefresh: () => void;
  onPreview: (templateId: string) => void;
  onCreate: (templateId: string, suggestedTitle: string) => void;
}

export function TemplatesWorkspace({
  projectOpen, snapshot, source, loading, thumbnailUrl,
  onInitialize, onRefresh, onPreview, onCreate,
}: Props) {
  const [query, setQuery] = useState("");
  const [tag, setTag] = useState("all");
  const tags = useMemo(() => Array.from(new Set(snapshot?.templates.flatMap((item) => item.descriptor.tags) ?? [])).sort(), [snapshot]);
  const templates = useMemo(() => {
    const needle = query.trim().toLowerCase();
    return (snapshot?.templates ?? []).filter(({ descriptor }) => {
      const matchesTag = tag === "all" || descriptor.tags.includes(tag);
      const matchesQuery = !needle || [descriptor.title, descriptor.description, ...descriptor.tags].some((value) => value.toLowerCase().includes(needle));
      return matchesTag && matchesQuery;
    });
  }, [snapshot, query, tag]);

  if (!projectOpen) return <section className="template-empty"><LayoutTemplate size={30}/><h2>Open a project to view templates</h2><p>Template libraries live inside each portable project folder.</p></section>;
  if (loading && !snapshot) return <section className="template-empty"><RefreshCw className="is-spinning" size={26}/><p>Reading the project template library…</p></section>;
  if (!snapshot?.initialized) return <section className="template-empty"><LayoutTemplate size={30}/><h2>Initialize Template Library</h2><p>Copy the bundled EVS starter scenes into this project. Existing template folders are never overwritten.</p><button onClick={onInitialize} disabled={loading}><Plus size={15}/>Initialize Template Library</button></section>;

  return <section className="templates-workspace">
    <header className="templates-heading"><div><span>Project template pack</span><h2>{snapshot.library?.packId ?? "Unavailable"} <small>v{snapshot.library?.packVersion ?? "?"}</small></h2></div><button aria-label="Refresh templates" onClick={onRefresh} disabled={loading}><RefreshCw size={15}/></button></header>
    {snapshot.errors.length > 0 && <div className="template-errors" role="alert">{snapshot.errors.map((error) => <p key={`${error.code}-${error.message}`}><AlertTriangle size={14}/><span><strong>{error.code}</strong>{error.message}</span></p>)}</div>}
    <div className="template-controls"><label><Search size={14}/><span className="visually-hidden">Search templates</span><input aria-label="Search templates" value={query} onChange={(event) => setQuery(event.target.value)} placeholder="Search templates"/></label><select aria-label="Filter templates by tag" value={tag} onChange={(event) => setTag(event.target.value)}><option value="all">All tags</option>{tags.map((value) => <option key={value} value={value}>{value}</option>)}</select></div>
    <div className="template-browser"><div className="template-grid">{templates.map(({ descriptor, compatible, compatibilityErrors }) => {
      const image = thumbnailUrl(descriptor.thumbnailPath, descriptor.codeHash);
      return <article className="template-card" key={descriptor.id}>
        <div className="template-thumbnail">{image ? <img src={image} alt={`${descriptor.title} template thumbnail`}/> : <LayoutTemplate size={28}/>}</div>
        <div className="template-card-copy"><h3>{descriptor.title}</h3><p>{descriptor.description}</p><div className="template-tags">{descriptor.tags.map((value) => <span key={value}>{value}</span>)}</div><small>Manim {descriptor.manimVersion} · {descriptor.supportedAspectRatios.join(" · ")}</small>{!compatible && <ul>{compatibilityErrors.map((error) => <li key={error}>{error}</li>)}</ul>}</div>
        <div className="template-card-actions"><button onClick={() => onPreview(descriptor.id)}><Code2 size={13}/>Preview source</button><button className="template-create" disabled={!compatible} onClick={() => onCreate(descriptor.id, descriptor.title)}><Plus size={13}/>Create scene</button></div>
      </article>;
    })}{templates.length === 0 && snapshot.errors.length === 0 && <p className="template-no-results">No templates match this filter.</p>}</div>
      <aside className="template-source"><div><span>Source preview</span>{source && <strong>{source.descriptor.sceneClass}</strong>}</div>{source ? <pre><code>{source.source}</code></pre> : <p>Select “Preview source” to inspect a template without executing it.</p>}</aside>
    </div>
  </section>;
}
