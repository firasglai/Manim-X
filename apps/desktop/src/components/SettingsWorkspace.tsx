import { useState } from "react";
import { Bot, Check, Gauge, Save, ShieldCheck, Timer, WandSparkles } from "lucide-react";
import type { AspectRatio } from "../state/studioStore";

interface SettingsWorkspaceProps {
  aiRules: string;
  aspectRatio: AspectRatio;
  maxDurationSeconds: number;
  exportWidth: number;
  exportHeight: number;
  exportFps: number;
  onExportQualityChange: (quality: "720p" | "1080p") => void;
  onExportFpsChange: (fps: 24 | 30 | 60) => void;
  generatorModel: string;
  onAiRulesChange: (value: string) => void;
  onAspectRatioChange: (value: AspectRatio) => void;
  onMaxDurationChange: (value: number) => void;
  onGeneratorModelChange: (value: string) => void;
}

const ratios: Array<{ value: AspectRatio; title: string; subtitle: string }> = [
  { value: "16:9", title: "YouTube", subtitle: "16:9 landscape" },
  { value: "9:16", title: "Reels & Shorts", subtitle: "9:16 vertical" },
  { value: "1:1", title: "Square", subtitle: "1:1 social" },
];

export function SettingsWorkspace({ aiRules, aspectRatio, maxDurationSeconds, generatorModel, exportWidth, exportHeight, exportFps, onAiRulesChange, onAspectRatioChange, onMaxDurationChange, onGeneratorModelChange, onExportQualityChange, onExportFpsChange }: SettingsWorkspaceProps) {
  const [saved, setSaved] = useState(false);

  return (
    <section className="settings-workspace" aria-label="Studio settings">
      <article className="settings-card token-card">
        <div className="settings-card-heading"><div><Gauge size={17} /><span><strong>Token usage</strong><small>Preview data for the future AI workspace</small></span></div><b>7,980 <span>/ 110,000</span></b></div>
        <div className="usage-track" aria-label="7 percent of illustrative token budget used"><span /></div>
        <p>This meter is UI-only until a generator provider is connected.</p>
      </article>

      <article className="settings-card">
        <div className="settings-card-heading"><div><ShieldCheck size={17} /><span><strong>Rules for AI</strong><small>Instructions included with future scene-generation requests</small></span></div></div>
        <textarea value={aiRules} onChange={(event) => { onAiRulesChange(event.target.value); setSaved(false); }} aria-label="Rules for AI" />
        <button type="button" className="settings-save" onClick={() => setSaved(true)}><Save size={15} /> Save rules</button>
        {saved && <span className="saved-message"><Check size={14} /> Saved in this local session</span>}
      </article>

      <article className="settings-card settings-grid-card">
        <div className="settings-field aspect-field">
          <label><WandSparkles size={16} /><span><strong>Default aspect ratio</strong><small>Applied to new project drafts</small></span></label>
          <div className="ratio-options">
            {ratios.map((ratio) => (
              <button type="button" key={ratio.value} className={aspectRatio === ratio.value ? "is-selected" : ""} onClick={() => onAspectRatioChange(ratio.value)}>
                <span className={`ratio-frame ratio-${ratio.value.replace(":", "-")}`} />
                <span><strong>{ratio.title}</strong><small>{ratio.subtitle}</small></span>
                {aspectRatio === ratio.value && <Check size={15} />}
              </button>
            ))}
          </div>
        </div>

        <div className="settings-field compact-field">
          <label htmlFor="export-quality"><Gauge size={16} /><span><strong>Final export quality</strong><small>Preview stays bounded to 854×480 at 15 FPS</small></span></label>
          <select id="export-quality" value={Math.min(exportWidth, exportHeight) >= 1080 ? "1080p" : "720p"} onChange={(event) => onExportQualityChange(event.target.value as "720p" | "1080p")}>
            <option value="720p">720p minimum</option>
            <option value="1080p">1080p</option>
          </select>
          <small className="settings-current-value">Current: {exportWidth}×{exportHeight}</small>
        </div>

        <div className="settings-field compact-field">
          <label htmlFor="export-fps"><Timer size={16} /><span><strong>Final export frame rate</strong><small>Applied exactly to every normalized scene</small></span></label>
          <select id="export-fps" value={exportFps} onChange={(event) => onExportFpsChange(Number(event.target.value) as 24 | 30 | 60)}>
            <option value={24}>24 FPS</option>
            <option value={30}>30 FPS</option>
            <option value={60}>60 FPS</option>
          </select>
        </div>

          <label htmlFor="max-duration"><Timer size={16} /><span><strong>Max project duration</strong><small>Generation planning limit in seconds</small></span></label>
        <div className="settings-field compact-field">
          <div className="number-input"><input id="max-duration" type="number" min="5" max="900" value={maxDurationSeconds} onChange={(event) => onMaxDurationChange(Math.max(5, Number(event.target.value) || 5))} /><span>seconds</span></div>
        </div>

        <div className="settings-field compact-field">
          <label htmlFor="generator-model"><Bot size={16} /><span><strong>Generator model</strong><small>Local preference; no provider is connected</small></span></label>
          <select id="generator-model" value={generatorModel} onChange={(event) => onGeneratorModelChange(event.target.value)}>
            <option value="quality">Quality generator</option>
            <option value="fast">Fast draft generator</option>
            <option value="manual">Manual code only</option>
          </select>
        </div>
      </article>
    </section>
  );
}
