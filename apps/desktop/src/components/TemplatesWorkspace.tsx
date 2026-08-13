import { useMemo, useState } from "react";
import { Check, Clipboard, Code2, LayoutTemplate, RefreshCw, Search, X } from "lucide-react";
import type { ReferenceTemplateContent, ReferenceTemplateDescriptor } from "../types/project";

interface Props {
  templates: ReferenceTemplateDescriptor[];
  preview: ReferenceTemplateContent | null;
  loading: boolean;
  onRefresh: () => void;
  onPreview: (templateId: string) => void;
  onClosePreview: () => void;
  onCopyReference: (templateId: string) => Promise<void> | void;
  onClose: () => void;
}

const referenceCode = (templateId: string) => `@reference:${templateId}`;

export function TemplatesWorkspace({ templates, preview, loading, onRefresh, onPreview, onClosePreview, onCopyReference, onClose }: Props) {
  const [query, setQuery] = useState("");
  const [category, setCategory] = useState("All");
  const [copiedId, setCopiedId] = useState<string | null>(null);
  const categories = useMemo(() => ["All", ...Array.from(new Set(templates.map((item) => item.category)))], [templates]);
  const visible = useMemo(() => {
    const needle = query.trim().toLowerCase();
    return templates.filter((item) => (category === "All" || item.category === category)
      && (!needle || [item.title, item.description, ...item.tags].some((value) => value.toLowerCase().includes(needle))));
  }, [templates, query, category]);

  const copyReference = async (templateId: string) => {
    await onCopyReference(templateId);
    setCopiedId(templateId);
  };

  return <section className="templates-workspace global-reference-workspace" aria-label="Templates page">
    <header className="templates-heading">
      <div><span>Bundled global catalog</span><h2>Templates <small>{templates.length} examples</small></h2><p>Preview a template, then copy its reference code into any new-scene or scene chat.</p></div>
      <div className="templates-heading-actions"><button aria-label="Refresh templates" onClick={onRefresh} disabled={loading}><RefreshCw className={loading ? "is-spinning" : undefined} size={15}/></button><button aria-label="Close Templates" onClick={onClose}><X size={16}/></button></div>
    </header>
    <div className="template-controls"><label><Search size={14}/><span className="visually-hidden">Search templates</span><input aria-label="Search templates" value={query} onChange={(event) => setQuery(event.target.value)} placeholder="Search templates"/></label><select aria-label="Filter templates by category" value={category} onChange={(event) => setCategory(event.target.value)}>{categories.map((value) => <option key={value}>{value}</option>)}</select></div>
    <div className="template-grid">{visible.map((descriptor) => <article className="template-card reference-template-card" key={descriptor.id}>
      <div className="template-thumbnail reference-thumbnail"><LayoutTemplate size={30}/><span>{descriptor.category}</span></div>
      <div className="template-card-copy"><h3>{descriptor.title}</h3><p>{descriptor.description}</p><div className="template-tags">{descriptor.tags.map((value) => <span key={value}>{value}</span>)}</div><code className="template-reference-code">{referenceCode(descriptor.id)}</code><small>Manim {descriptor.manimVersion} · {descriptor.sceneClass}</small></div>
      <div className="template-card-actions"><button onClick={() => onPreview(descriptor.id)}><Code2 size={13}/>Preview</button><button className="template-create" aria-label={`Copy reference for ${descriptor.title}`} onClick={() => void copyReference(descriptor.id)}>{copiedId === descriptor.id ? <Check size={13}/> : <Clipboard size={13}/>} {copiedId === descriptor.id ? "Copied" : "Copy reference"}</button></div>
    </article>)}{visible.length === 0 && !loading && <p className="template-no-results">No templates match this filter.</p>}</div>

    {preview && <div className="template-preview-backdrop" role="presentation" onMouseDown={onClosePreview}>
      <section className="template-preview-modal" role="dialog" aria-modal="true" aria-label={`Template preview: ${preview.descriptor.title}`} onMouseDown={(event) => event.stopPropagation()}>
        <header><div><LayoutTemplate size={17}/><span><strong>{preview.descriptor.title}</strong><small>{preview.descriptor.category} · Manim {preview.descriptor.manimVersion}</small></span></div><button aria-label="Close template preview" onClick={onClosePreview}><X size={16}/></button></header>
        <div className="template-preview-body"><p>{preview.descriptor.description}</p><div className="template-preview-reference"><code>{referenceCode(preview.descriptor.id)}</code><button aria-label={`Copy reference for ${preview.descriptor.title}`} onClick={() => void copyReference(preview.descriptor.id)}><Clipboard size={13}/>Copy reference</button></div><pre><code>{preview.source}</code></pre></div>
      </section>
    </div>}
  </section>;
}
