/** H4: RE-13, FR-073/074/085/086/097/107, NFR-07–10, Decision 0064. */
export interface HtmlSelection {
  schemaVersion: 1;
  sceneId: string;
  sourceHash: string;
  kind: "object" | "group";
  objectId: string;
  timeSeconds: number;
}
export interface LayoutBounds { left: number; bottom: number; right: number; top: number; }
export interface HtmlPreviewObject { objectId: string; kind: "object" | "group"; name?: string; }
export interface HtmlApprovedArea {
  id: string; name: string;
  bounds: { xMin: number; xMax: number; yMin: number; yMax: number };
  content: string; objectIds: string[];
}
export type LayoutRule = "HTML_LAYOUT_SAFE_FRAME" | "HTML_LAYOUT_WRONG_AREA" | "HTML_LAYOUT_OVERLAP" | "HTML_LAYOUT_SMALL_TEXT" | "HTML_LAYOUT_FOCUS" | "HTML_LAYOUT_LIFECYCLE";
export interface LayoutFinding {
  ruleId: LayoutRule; severity: "advisory"; phaseId: string; timeSeconds: number;
  objectIds: string[]; areaId?: string; measuredValue: number; unit: "px" | "ratio" | "objects";
}
export interface LayoutMeasurement {
  kind: "object" | "group"; objectId: string; areaId?: string;
  visibility: "visible" | "hidden" | "removed" | "unresolved";
  bounds?: LayoutBounds; textSize1080p?: number;
}
export interface LayoutReport {
  schemaVersion: 1; sceneId: string; sourceHash: string; sceneSpecHash: string | null;
  runtimeHash: string; policyVersion: string; styleIdentity: string;
  viewport: { width: number; height: number };
  coordinates: "normalized-y-up";
  thresholds: { version: "html-layout-1"; overflowPixels: 1; overlapRatio: 0.01; minTextPixels1080p: 24; maxFocalObjects: 1; maxComparisonFocalObjects: 2 };
  coverage: { samplingVersion: "html-samples-1"; state: "sampled" | "partial"; reasons: string[]; requestedSampleCount: number };
  samples: Array<{ phaseId: string; timeSeconds: number; objects: LayoutMeasurement[] }>;
  findings: LayoutFinding[];
}
export interface HtmlLayoutPreviewSession {
  url: string; capability: string; sceneId: string; sourceHash: string;
  layoutReport?: LayoutReport;
  areas: HtmlApprovedArea[];
  objects: HtmlPreviewObject[];
  durationSeconds: number;
  expiresInSeconds: number;
}

export type HtmlPreviewRevocationReason = "closed" | "stale" | "expired" | "project-changed" | "submitted";

type Dict = Record<string, unknown>;
export function isRecord(value: unknown): value is Dict {
  if (typeof value !== "object" || value === null || Array.isArray(value)) return false;
  const prototype: unknown = Object.getPrototypeOf(value);
  return prototype === Object.prototype || prototype === null;
}
function shape(value: unknown, required: string[], optional: string[] = []): value is Dict {
  if (!isRecord(value)) return false;
  const keys = Object.keys(value);
  return required.every((key) => Object.prototype.hasOwnProperty.call(value, key))
    && keys.every((key) => required.includes(key) || optional.includes(key));
}
const id = (value: unknown): value is string => typeof value === "string" && /^[A-Za-z0-9_-]{1,128}$/.test(value);
const hash = (value: unknown): value is string => typeof value === "string" && /^[a-f0-9]{64}$/.test(value);
const num = (value: unknown, min: number, max: number): value is number => typeof value === "number" && Number.isFinite(value) && value >= min && value <= max;
export const isSceneTime = (value: unknown): value is number => num(value, 0, 600);
export const isCapability = (value: unknown): value is string => typeof value === "string" && /^[a-f0-9]{64}$/.test(value);
const list = (value: unknown, max: number, check: (item: unknown) => boolean): value is unknown[] =>
  Array.isArray(value) && value.length <= max && Array.from(value).every(check);
const unique = (value: unknown[]) => new Set(value).size === value.length;
const label = (value: unknown): value is string => typeof value === "string" && value.length > 0 && value.length <= 256;

export function isHtmlSelection(value: unknown): value is HtmlSelection {
  return shape(value, ["schemaVersion", "sceneId", "sourceHash", "kind", "objectId", "timeSeconds"])
    && value.schemaVersion === 1 && id(value.sceneId) && hash(value.sourceHash)
    && (value.kind === "object" || value.kind === "group") && id(value.objectId) && isSceneTime(value.timeSeconds);
}

function isBounds(value: unknown): value is LayoutBounds {
  return shape(value, ["left", "bottom", "right", "top"])
    && ["left", "bottom", "right", "top"].every((key) => num(value[key], -1e6, 1e6))
    && (value.left as number) <= (value.right as number) && (value.bottom as number) <= (value.top as number);
}
const rules: LayoutRule[] = ["HTML_LAYOUT_SAFE_FRAME", "HTML_LAYOUT_WRONG_AREA", "HTML_LAYOUT_OVERLAP", "HTML_LAYOUT_SMALL_TEXT", "HTML_LAYOUT_FOCUS", "HTML_LAYOUT_LIFECYCLE"];
const reasons = ["missing-registry", "missing-approved-spec", "unmapped-object", "ambiguous-mapping", "unmeasured-object", "sample-limit", "probe-unavailable", "finding-limit"];

function isMeasurement(value: unknown): value is LayoutMeasurement {
  if (!shape(value, ["kind", "objectId", "visibility"], ["areaId", "bounds", "textSize1080p"])) return false;
  if ((value.kind !== "object" && value.kind !== "group") || !id(value.objectId)) return false;
  if ("areaId" in value && !id(value.areaId)) return false;
  if (value.visibility === "visible") return isBounds(value.bounds) && (!("textSize1080p" in value) || num(value.textSize1080p, 0, 1e7));
  return ["hidden", "removed", "unresolved"].includes(value.visibility as string) && !("bounds" in value) && !("textSize1080p" in value);
}
function isFinding(value: unknown): value is LayoutFinding {
  return shape(value, ["ruleId", "severity", "phaseId", "timeSeconds", "objectIds", "measuredValue", "unit"], ["areaId"])
    && rules.includes(value.ruleId as LayoutRule) && value.severity === "advisory" && id(value.phaseId)
    && isSceneTime(value.timeSeconds) && list(value.objectIds, 256, id) && value.objectIds.length > 0 && unique(value.objectIds)
    && (!("areaId" in value) || id(value.areaId)) && num(value.measuredValue, 0, 1e9)
    && ["px", "ratio", "objects"].includes(value.unit as string);
}

export function isLayoutReport(value: unknown): value is LayoutReport {
  if (!shape(value, ["schemaVersion", "sceneId", "sourceHash", "sceneSpecHash", "runtimeHash", "policyVersion", "styleIdentity", "viewport", "coordinates", "thresholds", "coverage", "samples", "findings"])) return false;
  const { viewport, thresholds, coverage } = value;
  if (value.schemaVersion !== 1 || !id(value.sceneId) || !hash(value.sourceHash)
    || !(value.sceneSpecHash === null || hash(value.sceneSpecHash)) || !hash(value.runtimeHash) || !id(value.policyVersion)
    || !(value.styleIdentity === "unbound-v1" || hash(value.styleIdentity)) || value.coordinates !== "normalized-y-up") return false;
  if (!shape(viewport, ["width", "height"]) || !Number.isInteger(viewport.width) || !Number.isInteger(viewport.height)
    || !num(viewport.width, 1, 8192) || !num(viewport.height, 1, 8192)) return false;
  if (!shape(thresholds, ["version", "overflowPixels", "overlapRatio", "minTextPixels1080p", "maxFocalObjects", "maxComparisonFocalObjects"])
    || thresholds.version !== "html-layout-1" || thresholds.overflowPixels !== 1 || thresholds.overlapRatio !== 0.01
    || thresholds.minTextPixels1080p !== 24 || thresholds.maxFocalObjects !== 1 || thresholds.maxComparisonFocalObjects !== 2) return false;
  if (!shape(coverage, ["samplingVersion", "state", "reasons", "requestedSampleCount"]) || coverage.samplingVersion !== "html-samples-1"
    || !list(coverage.reasons, 8, (reason) => reasons.includes(reason as string)) || !unique(coverage.reasons)
    || !Number.isInteger(coverage.requestedSampleCount) || !num(coverage.requestedSampleCount, 0, 100000)) return false;
  if (!list(value.samples, 256, (sample) => shape(sample, ["phaseId", "timeSeconds", "objects"]) && id(sample.phaseId)
    && isSceneTime(sample.timeSeconds) && list(sample.objects, 256, isMeasurement)) || !list(value.findings, 4096, isFinding)) return false;
  if (coverage.state === "partial") return coverage.reasons.length > 0;
  return coverage.state === "sampled" && coverage.reasons.length === 0 && hash(value.sceneSpecHash)
    && num(coverage.requestedSampleCount, 1, 256) && value.samples.length > 0;
}

function isArea(value: unknown): value is HtmlApprovedArea {
  if (!shape(value, ["id", "name", "bounds", "content", "objectIds"]) || !id(value.id)
    || typeof value.name !== "string" || value.name.length === 0 || value.name.length > 131072) return false;
  const b = value.bounds;
  return shape(b, ["xMin", "xMax", "yMin", "yMax"]) && ["xMin", "xMax", "yMin", "yMax"].every((key) => num(b[key], 0, 1))
    && (b.xMin as number) <= (b.xMax as number) && (b.yMin as number) <= (b.yMax as number)
    && typeof value.content === "string" && value.content.length <= 131072
    && list(value.objectIds, 256, id);
}
function isObject(value: unknown): value is HtmlPreviewObject {
  return shape(value, ["objectId", "kind"], ["name"]) && id(value.objectId)
    && (value.objectId.length > 0) && (value.kind === "object" || value.kind === "group")
    && (!("name" in value) || label(value.name));
}

export function isPreviewUrl(value: unknown, capability: unknown): value is string {
  return typeof value === "string" && isCapability(capability)
    && (value === `http://evs-preview.localhost/${capability}/scene.html`
      || value === `evs-preview://localhost/${capability}/scene.html`);
}

export function isPreviewSession(value: unknown): value is HtmlLayoutPreviewSession {
  if (!shape(value, ["url", "capability", "sceneId", "sourceHash", "areas", "objects", "durationSeconds", "expiresInSeconds"], ["layoutReport"])) return false;
  return isPreviewUrl(value.url, value.capability) && isCapability(value.capability) && id(value.sceneId) && hash(value.sourceHash)
    && list(value.areas, 256, isArea) && unique((value.areas as HtmlApprovedArea[]).map((area) => area.id))
    && list(value.objects, 256, isObject) && unique((value.objects as HtmlPreviewObject[]).map((object) => object.objectId))
    && isSceneTime(value.durationSeconds)
    && num(value.expiresInSeconds, 1, 3600);
}

export function exactMessage(value: unknown, keys: string[]): value is Dict {
  return shape(value, keys);
}
