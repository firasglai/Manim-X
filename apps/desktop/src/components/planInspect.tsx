import type { ReactNode } from "react";
import type { PlanningArtifact } from "../types/agent";

function asRecord(value: unknown): Record<string, unknown> | null {
  return value && typeof value === "object" && !Array.isArray(value) ? value as Record<string, unknown> : null;
}

function asString(value: unknown, fallback = ""): string {
  return typeof value === "string" ? value : fallback;
}

function asNumber(value: unknown): number | null {
  return typeof value === "number" && Number.isFinite(value) ? value : null;
}

function asStringList(value: unknown): string[] {
  return Array.isArray(value) ? value.map((item) => asString(item)).filter(Boolean) : [];
}

function asObjectList(value: unknown): Record<string, unknown>[] {
  return Array.isArray(value) ? value.map(asRecord).filter((item): item is Record<string, unknown> => Boolean(item)) : [];
}

function Chip({ children, tone }: { children: ReactNode; tone?: string }) {
  return <span className={`plan-chip${tone ? ` is-${tone}` : ""}`}>{children}</span>;
}

function Field({ label, children }: { label: string; children: ReactNode }) {
  if (!children) return null;
  return <div className="plan-field"><span>{label}</span><div>{children}</div></div>;
}

function IntentBriefView({ content }: { content: Record<string, unknown> }) {
  const objectives = asStringList(content.learningObjectives);
  const prior = asStringList(content.priorKnowledge);
  const scopeIn = asStringList(content.scopeIn);
  const scopeOut = asStringList(content.scopeOut);
  return <div className="plan-inspect">
    {asString(content.coreClaim) && <blockquote className="plan-claim">{asString(content.coreClaim)}</blockquote>}
    <div className="plan-field-grid">
      <Field label="Audience">{asString(content.audience)}</Field>
      <Field label="Language">{asString(content.language)}</Field>
      <Field label="Duration">{asNumber(content.durationSeconds) !== null ? `${asNumber(content.durationSeconds)}s` : null}</Field>
    </div>
    {objectives.length > 0 && <Field label="Objectives"><ol className="plan-list">{objectives.map((item) => <li key={item}>{item}</li>)}</ol></Field>}
    {prior.length > 0 && <Field label="Prior knowledge"><div className="plan-chip-row">{prior.map((item) => <Chip key={item}>{item}</Chip>)}</div></Field>}
    {(scopeIn.length > 0 || scopeOut.length > 0) && <div className="plan-scope">
      <Field label="In scope">{scopeIn.length ? <ul className="plan-list">{scopeIn.map((item) => <li key={item}>{item}</li>)}</ul> : "—"}</Field>
      <Field label="Out of scope">{scopeOut.length ? <ul className="plan-list">{scopeOut.map((item) => <li key={item}>{item}</li>)}</ul> : "—"}</Field>
    </div>}
  </div>;
}

function SourcePackView({ content }: { content: Record<string, unknown> }) {
  const entries = asObjectList(content.entries);
  if (entries.length === 0) return <p className="plan-empty">No sources recorded.</p>;
  return <div className="plan-source-list">
    {entries.map((entry) => {
      const citation = asString(entry.citationId);
      const text = asString(entry.text);
      return <article key={asString(entry.sourceId, citation)} className="plan-source-card">
        <header>
          <strong>{asString(entry.title, "Untitled source")}</strong>
          <span>{asString(entry.kind, "source")}</span>
        </header>
        <div className="plan-chip-row">
          {citation && <Chip tone="citation">{citation}</Chip>}
          <Chip>{entry.approvedForUse === false ? "Not approved" : "Approved for use"}</Chip>
        </div>
        {text && <p className="plan-excerpt">{text}</p>}
        {asString(entry.projectRelativePath) && <small>{asString(entry.projectRelativePath)}</small>}
      </article>;
    })}
  </div>;
}

function KnowledgeMapView({ content }: { content: Record<string, unknown> }) {
  const nodes = asObjectList(content.nodes);
  const spine = asStringList(content.spine);
  const byId = new Map(nodes.map((node) => [asString(node.id), node]));
  const ordered = (spine.length ? spine : nodes.map((node) => asString(node.id))).map((id) => byId.get(id)).filter((node): node is Record<string, unknown> => Boolean(node));
  const extra = nodes.filter((node) => !spine.includes(asString(node.id)));
  if (ordered.length === 0) return <p className="plan-empty">No knowledge path recorded.</p>;
  return <div className="plan-inspect">
    {asString(content.target) && <p className="plan-target">Target: {asString(content.target)}</p>}
    <ol className="knowledge-spine">
      {ordered.map((node, index) => {
        const assumed = node.assumed === true;
        return <li key={asString(node.id, String(index))} className={assumed ? "is-assumed" : ""}>
          <span className="knowledge-index">{index + 1}</span>
          <div>
            <strong>{asString(node.name, asString(node.id))}</strong>
            {assumed && <Chip tone="assumed">Assumed</Chip>}
            {asString(node.whyNeeded) && <p>{asString(node.whyNeeded)}</p>}
            {asString(node.visualSeed) && <em>{asString(node.visualSeed)}</em>}
          </div>
        </li>;
      })}
    </ol>
    {extra.length > 0 && <Field label="Other nodes"><ul className="plan-list">{extra.map((node) => <li key={asString(node.id)}>{asString(node.name, asString(node.id))}</li>)}</ul></Field>}
  </div>;
}

function CurriculumView({ content }: { content: Record<string, unknown> }) {
  const acts = asObjectList(content.acts);
  const total = acts.reduce((sum, act) => sum + (asNumber(act.estimatedSeconds) ?? 0), 0);
  if (acts.length === 0) return <p className="plan-empty">No learning acts recorded.</p>;
  return <div className="plan-inspect">
    {asString(content.throughLine) && <p className="plan-throughline">{asString(content.throughLine)}</p>}
    {total > 0 && <div className="act-duration-bar" aria-label="Act pacing">
      {acts.map((act) => {
        const seconds = asNumber(act.estimatedSeconds) ?? 1;
        return <span key={String(act.actNumber)} style={{ flex: seconds }} title={`${asString(act.title)} / ${seconds}s`}>{asString(act.title)}</span>;
      })}
    </div>}
    <p className="plan-muted">{total}s across {acts.length} act{acts.length === 1 ? "" : "s"}</p>
    <div className="scene-plan-tables">
      <table>
        <thead><tr><th>#</th><th>Act</th><th>Opening question</th><th>Teaches</th><th>Seconds</th></tr></thead>
        <tbody>{acts.map((act) => <tr key={String(act.actNumber)}>
          <td>{String(act.actNumber)}</td>
          <td><strong>{asString(act.title)}</strong>{asString(act.headline) && <div className="plan-muted">{asString(act.headline)}</div>}</td>
          <td>{asString(act.openingQuestion)}</td>
          <td>{asString(act.teachesNodeId)}</td>
          <td>{asNumber(act.estimatedSeconds) ?? "—"}</td>
        </tr>)}</tbody>
      </table>
    </div>
  </div>;
}

function MathDossierView({ content }: { content: Record<string, unknown> }) {
  const claims = asObjectList(content.claims);
  const formulas = asObjectList(content.formulas);
  const symbols = asObjectList(content.symbols);
  const misconceptions = asStringList(content.commonMisconceptions);
  return <div className="plan-inspect">
    {claims.length > 0 && <section>
      <h4>Claims</h4>
      <ul className="plan-claim-list">{claims.map((claim) => <li key={asString(claim.id)}>
        <p>{asString(claim.statement)}</p>
        <div className="plan-chip-row">{asStringList(claim.citationIds).map((id) => <Chip key={id} tone="citation">{id}</Chip>)}</div>
      </li>)}</ul>
    </section>}
    {formulas.length > 0 && <section>
      <h4>Formulas</h4>
      <div className="plan-formula-list">{formulas.map((formula) => {
        const latex = asStringList(formula.latexParts).join(" ");
        return <article key={asString(formula.id)} className="plan-formula-card">
          {latex && <code>{latex}</code>}
          {asString(formula.plainMeaning) && <p>{asString(formula.plainMeaning)}</p>}
          {asString(formula.derivation) && <small>Derivation: {asString(formula.derivation)}</small>}
          <div className="plan-chip-row">
            {asString(formula.units) && <Chip>{asString(formula.units)}</Chip>}
            {asStringList(formula.citationIds).map((id) => <Chip key={id} tone="citation">{id}</Chip>)}
          </div>
        </article>;
      })}</div>
    </section>}
    {symbols.length > 0 && <section>
      <h4>Symbols</h4>
      <div className="plan-symbol-row">{symbols.map((symbol) => {
        const color = asString(symbol.color, "#888888");
        return <article key={asString(symbol.symbol)} className="plan-symbol-card">
          <i style={{ background: color }} aria-hidden />
          <strong>{asString(symbol.symbol)}</strong>
          <span>{asString(symbol.meaning)}</span>
          {asString(symbol.units) && <small>{asString(symbol.units)}</small>}
        </article>;
      })}</div>
    </section>}
    {misconceptions.length > 0 && <section>
      <h4>Misconceptions to avoid</h4>
      <ul className="plan-list plan-warning-list">{misconceptions.map((item) => <li key={item}>{item}</li>)}</ul>
    </section>}
  </div>;
}

function tokenColor(tokens: Record<string, unknown>[], id: string, fallback = "#888") {
  return asString(tokens.find((token) => asString(token.id) === id)?.color, fallback);
}

function StyleCharterView({ content }: { content: Record<string, unknown> }) {
  const neutral = asRecord(content.tokens);
  const neutralRoles = asRecord(neutral?.typography);
  const typography = asRecord(neutralRoles?.body) ?? asRecord(content.typography) ?? {};
  const palette = asRecord(content.palette) ?? {};
  const colors = asRecord(neutral?.colors);
  const tokens = colors ? Object.entries(colors).map(([id,color]) => ({id,label:id,color})) : asObjectList(palette.tokens);
  const composition = asRecord(content.composition) ?? {};
  const motion = asRecord(content.motionGrammar) ?? {};
  const shape = asRecord(content.shapeLanguage) ?? {};
  const background = asString(colors?.background ?? palette.background, "#111111");
  const text = asString(colors?.text ?? palette.text, "#f5f5f5");
  const primary = tokenColor(tokens, "primary", asStringList(palette.accents)[0] || "#14b8a6");
  const secondary = tokenColor(tokens, "secondary", asStringList(palette.accents)[1] || "#6A9BCC");
  const accent = tokenColor(tokens, "accent", asStringList(palette.accents)[2] || "#788C5D");
  const guide = tokenColor(tokens, "guide", "#767676");
  const layout = content.layout;
  const layoutRules = Array.isArray(layout) ? asStringList(layout) : asStringList(asRecord(layout)?.rules);
  return <div className="plan-inspect">
    <div className="theme-preview plan-theme-preview" style={{ background, color: text, borderColor: primary }}>
      <strong style={{ fontFamily: asString(typography.fontFamily, "inherit") }}>{asString(typography.fontFamily, "Project type")}</strong>
      <span style={{ color: accent }}>Motion reveals the relationship</span>
      <div className="theme-preview-stage">
        <i style={{ borderColor: guide, borderWidth: asNumber(shape.guideStrokeWidth) ?? 1 }} />
        <b style={{ background: secondary, borderColor: primary, borderWidth: asNumber(shape.primaryStrokeWidth) ?? 3, opacity: asNumber(shape.focalFillOpacity) ?? 0.9 }} />
        <em style={{ background: accent }} />
      </div>
      <small>{asString(composition.density, "balanced")} · max {asNumber(composition.maxDominantObjects) ?? 1} dominant · {asNumber(motion.holdSeconds) ?? 1.8}s hold</small>
    </div>
    {tokens.length > 0 && <div className="plan-symbol-row">{tokens.map((token) => <article key={asString(token.id)} className="plan-symbol-card"><i style={{ background: asString(token.color) }} aria-hidden /><strong>{asString(token.label, asString(token.id))}</strong><span>{asString(token.color)}</span></article>)}</div>}
    {asStringList(motion.recipes).length > 0 && <Field label="Motion recipes"><div className="plan-chip-row">{asStringList(motion.recipes).map((item) => <Chip key={item}>{item}</Chip>)}</div></Field>}
    {layoutRules.length > 0 && <Field label="Layout"><ul className="plan-list">{layoutRules.map((item) => <li key={item}>{item}</li>)}</ul></Field>}
    {asStringList(content.accessibility).length > 0 && <Field label="Accessibility"><ul className="plan-list">{asStringList(content.accessibility).map((item) => <li key={item}>{item}</li>)}</ul></Field>}
  </div>;
}

function StoryboardView({ content }: { content: Record<string, unknown> }) {
  const scenes = asObjectList(content.scenes);
  if (scenes.length === 0) return <p className="plan-empty">No storyboard shots recorded.</p>;
  return <div className="plan-inspect">{scenes.map((scene) => {
    const shots = asObjectList(scene.shots);
    const total = shots.reduce((sum, shot) => sum + (asNumber(shot.seconds) ?? 0), 0);
    return <section key={asString(scene.sceneId, asString(scene.title))} className="plan-storyboard">
      <header>
        <strong>{asString(scene.title, "Scene")}</strong>
        {Array.isArray(scene.actNumbers) && scene.actNumbers.length > 0 && <Chip>Acts {scene.actNumbers.map(String).join(", ")}</Chip>}
      </header>
      {total > 0 && <div className="storyboard-bar" aria-label="Shot timing">
        {shots.map((shot) => {
          const seconds = asNumber(shot.seconds) ?? 1;
          return <span key={asString(shot.shotId)} style={{ flex: seconds }} title={`${asString(shot.verb)} / ${seconds}s`}>{asString(shot.verb)}</span>;
        })}
      </div>}
      <ol className="storyboard-shots">
        {shots.map((shot) => <li key={asString(shot.shotId)}>
          <div className="storyboard-shot-meta">
            <Chip>{asString(shot.verb, "show")}</Chip>
            <span>{asNumber(shot.seconds) ?? "—"}s</span>
          </div>
          <p>{asString(shot.description)}</p>
          <div className="plan-chip-row">
            {asString(shot.formulaId) && <Chip>{asString(shot.formulaId)}</Chip>}
            {asStringList(shot.citationIds).map((id) => <Chip key={id} tone="citation">{id}</Chip>)}
          </div>
        </li>)}
      </ol>
    </section>;
  })}</div>;
}

function clampUnit(value: number): number {
  return Math.min(1, Math.max(0, value));
}

function SceneSpecView({ content, includePlanTables }: { content: Record<string, unknown>; includePlanTables: boolean }) {
  const phases = asObjectList(content.phases);
  const areas = asObjectList(content.areas);
  const objects = asObjectList(content.objects);
  const timeline = asObjectList(content.timeline);
  const checks = asStringList(content.acceptanceChecks);
  const resources = asRecord(content.resources);
  return <div className="plan-inspect">
    {asString(content.sceneClass) && <p className="plan-muted">Manim class {asString(content.sceneClass)}</p>}
    {areas.length > 0 && <div className="area-wireframe" aria-label="Canvas areas">
      {areas.map((area) => {
        const bounds = asRecord(area.bounds);
        const xMin = clampUnit(asNumber(bounds?.xMin) ?? 0);
        const xMax = clampUnit(asNumber(bounds?.xMax) ?? 1);
        const yMin = clampUnit(asNumber(bounds?.yMin) ?? 0);
        const yMax = clampUnit(asNumber(bounds?.yMax) ?? 1);
        return <div key={asString(area.id)} className="area-wireframe-region" style={{ left: `${xMin * 100}%`, top: `${(1 - yMax) * 100}%`, width: `${Math.max(0.04, xMax - xMin) * 100}%`, height: `${Math.max(0.04, yMax - yMin) * 100}%` }}>
          <strong>{asString(area.name, asString(area.id))}</strong>
          <span>{asString(area.content)}</span>
        </div>;
      })}
    </div>}
    {includePlanTables && phases.length > 0 && <div className="scene-plan-tables">
      <h4>Phases</h4>
      <table><thead><tr><th>#</th><th>Phase</th><th>Duration</th><th>Description</th></tr></thead>
        <tbody>{phases.map((phase) => <tr key={String(phase.phaseNumber)}><td>{String(phase.phaseNumber)}</td><td>{asString(phase.name)}</td><td>{asNumber(phase.durationSeconds) ?? "—"}s</td><td>{asString(phase.description)}</td></tr>)}</tbody>
      </table>
    </div>}
    {objects.length > 0 && <div className="scene-plan-tables">
      <h4>Objects</h4>
      <table><thead><tr><th>Id</th><th>Kind</th><th>Role</th></tr></thead>
        <tbody>{objects.map((object) => {
          const role = asString(object.styleRole, "supporting");
          return <tr key={asString(object.id)}><td>{asString(object.id)}</td><td>{asString(object.kind)}</td><td><Chip tone={role}>{role}</Chip></td></tr>;
        })}</tbody>
      </table>
    </div>}
    {includePlanTables && timeline.some((step) => step.motionRecipe) && <div className="scene-plan-tables">
      <h4>Motion &amp; lifecycle</h4>
      <table><thead><tr><th>Step</th><th>Motion</th><th>Lifecycle</th><th>Relationship</th></tr></thead>
        <tbody>{timeline.map((step) => <tr key={String(step.step)}><td>{String(step.step)}</td><td>{asString(step.motionRecipe, asString(step.action))}</td><td>{asString(step.lifecycle, "legacy")}</td><td>{asString(step.relationship)}</td></tr>)}</tbody>
      </table>
    </div>}
    {checks.length > 0 && <section>
      <h4>Acceptance checks</h4>
      <ul className="plan-list plan-check-list">{checks.map((item) => <li key={item}>{item}</li>)}</ul>
    </section>}
    {resources && <p className="plan-muted">Engine {asString(resources.manimVersion, "—")} / LaTeX {resources.requiresLatex ? "required" : "not required"}</p>}
  </div>;
}

export function ArtifactInspector({ artifact, includeScenePlanTables }: { artifact: PlanningArtifact; includeScenePlanTables: boolean }) {
  const content = asRecord(artifact.content) ?? {};
  switch (artifact.artifactType) {
    case "intent-brief": return <IntentBriefView content={content} />;
    case "source-pack": return <SourcePackView content={content} />;
    case "knowledge-map": return <KnowledgeMapView content={content} />;
    case "curriculum": return <CurriculumView content={content} />;
    case "math-dossier": return <MathDossierView content={content} />;
    case "style-charter": return <StyleCharterView content={content} />;
    case "storyboard": return <StoryboardView content={content} />;
    case "scene-spec": return <SceneSpecView content={content} includePlanTables={includeScenePlanTables} />;
    default: return <p className="plan-empty">No inspector for {artifact.artifactType}.</p>;
  }
}
