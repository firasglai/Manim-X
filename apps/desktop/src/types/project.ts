export type VideoCategory = "General" | "Math" | "Physics" | "Chemistry";
export interface ArtifactRef { artifactId:string; revision:number; contentHash:string; }
export interface ThemeToken { id:string; label:string; color:string; }
export type TypographyRoleId = "display"|"headline"|"body"|"caption"|"annotation"|"objectLabel"|"mathPrimary"|"mathSecondary";
export type MotionRecipe = "guided-reveal"|"continuous-trace"|"parameter-morph"|"projection-mapping"|"progressive-accumulation"|"field-reconfiguration"|"object-transfer"|"cause-effect-transform"|"emphasis-pulse"|"reading-hold";
export interface VisualPreset { id:"fractions-dark"|"matter-light"; name:string; version:string; manifestHash:string; backgroundPath:string; backgroundHash:string; renderRecipe:Record<string,unknown>; generationRules:string; }
export interface TypographyRole { id:TypographyRoleId;fontFamily:string;fontSize:number;weight:"normal"|"medium"|"semibold"|"bold";colorToken:string;lineSpacing:number;maxWidthPercent:number; }
export interface ShapeLanguage { primaryStrokeWidth:number;secondaryStrokeWidth:number;guideStrokeWidth:number;focalFillOpacity:number;supportingFillOpacity:number;dotRadius:number;arrowStrokeWidth:number;maxArrowTipRatio:number;cornerRadius:number;rules:string[]; }
export interface CompositionGrammar { density:"sparse"|"balanced"|"dense";maxSimultaneousTextBlocks:number;maxDominantObjects:number;layerOrder:Array<"background"|"guide"|"supporting"|"focal"|"annotation">;cleanupPolicy:"remove"|"dim"|"transform";layouts:Array<"central-demonstration"|"diagram-panel"|"split-comparison"|"full-stage-trace">;rules:string[]; }
export interface MotionGrammar { recipes:MotionRecipe[];revealSeconds:number;transitionSeconds:number;holdSeconds:number;rateFunction:"smooth"|"linear"|"ease-in-out";continuityPolicy:"preserve-transform"|"replace-cleanly"|"dim-supporting";rules:string[]; }
export interface NeutralStyleTokens {
  colors: Record<string,string>;
  typography: Record<TypographyRoleId,Omit<TypographyRole,"id"> & {fontAsset?:string}>;
  safeMargins: {left:number;right:number;bottom:number;top:number};
  layouts: Record<string,{xMin:number;xMax:number;yMin:number;yMax:number}>;
  assets: Array<{id:string;kind:"font"|"background";path:string;contentHash:string}>;
}
export interface LegacyProjectStyleContent {
  visualPreset?:VisualPreset;
  typography:{fontFamily:string;headlineSize:number;bodySize:number;mathSize:number;mathRenderer:"latex";roles?:TypographyRole[]};
  palette:{background:string;text:string;accents:string[];tokens:ThemeToken[]};
  layout:{safeMarginPercent:number;rules:string[]};
  shapeLanguage?:ShapeLanguage;
  composition?:CompositionGrammar;
  motionGrammar?:MotionGrammar;
  camera:string[];pacing:string[];captions:string[];accessibility:string[];
}
export interface NativeProjectStyleContent {
  tokenVersion:1;tokens:NeutralStyleTokens;visualPreset?:VisualPreset;
  camera:string[];pacing:string[];captions:string[];accessibility:string[];
}
export type ProjectStyleContent = LegacyProjectStyleContent | NativeProjectStyleContent;
export type CompleteProjectStyleContent = Omit<LegacyProjectStyleContent,"typography"|"shapeLanguage"|"composition"|"motionGrammar"> & {typography:Omit<LegacyProjectStyleContent["typography"],"roles">&{roles:TypographyRole[]};shapeLanguage:ShapeLanguage;composition:CompositionGrammar;motionGrammar:MotionGrammar};
export interface ProjectStyleState { active:({content:ProjectStyleContent}&Record<string,unknown>)|null; activeRef:ArtifactRef|null; mismatchedSceneIds:string[]; }
export interface StyleExportAcknowledgement { activeStyleHash:string; sceneIds:string[]; }
export interface RenderSettings { aspectRatio: string; width: number; height: number; fps: number; backgroundColor: string; }
export type TransitionType = "cut" | "fade" | "crossfade";
export type CoveragePolicy = "block" | "hold" | "silentTail";
export interface ProjectSoundtrack { relativePath: string; contentHash: string; durationSeconds: number; offsetSeconds: number; originalFilename?: string | null; coveragePolicy?: CoveragePolicy | null; }
export type SceneEngineKind = "manim" | "html";
export const SCENE_ENGINE_LABELS: Record<SceneEngineKind, string> = { manim: "Manim", html: "HTML" };
export type SceneEngineMetadata =
  | { engineKind?: "manim"; className: string; entryPoint?: never; manifestPath?: never }
  | { engineKind: "html"; className?: never; entryPoint: "BEATS"; manifestPath: string };
export type SceneRecord = SceneEngineMetadata & { schemaVersion?: 1 | 2; id: string; title: string; codePath: string; order: number; durationSeconds: number | null; slotStartSeconds?: number | null; transitionOut?: TransitionType | null; previewPath: string | null; finalPath: string | null; thumbnailPath: string | null; styleCharterRef?: ArtifactRef | null; currentCodeHash: string; lastRenderHash: string | null; finalRenderHash?: string | null; status: "empty" | "modified" | "queued" | "rendering" | "ready" | "failed" | "cancelled"; createdAt: string; updatedAt: string; };
/** Decision 0035: the approved project-wide educational plan (five project-scoped artifacts, frozen by revision and hash). */
export interface EducationPackageRef { taskId: string; artifacts: ArtifactRef[]; }
export interface ProjectDocument { schemaVersion: 1 | 2 | 3; defaultSceneEngine?: SceneEngineKind; id: string; title: string; createdAt: string; updatedAt: string; engine: { name: "manim-ce" | "manimgx"; version: string }; renderSettings: RenderSettings; activeStyleCharter?: ArtifactRef | null; activeEducationPackage?: EducationPackageRef | null; soundtrack?: ProjectSoundtrack | null; sceneOrder: string[]; scenes: SceneRecord[]; }
export interface ProjectSnapshot { rootPath: string; project: ProjectDocument; course: import("./chapter").CourseView; }
export interface SceneUpdate { title?: string; className?: string; }
export interface ArtifactRevisionRequest { artifactType: string; sceneId?: string; artifact: Record<string, unknown>; }
export interface RenderRecordRequest { sceneId:string; jobId?:string|null; mode:"preview"|"final"; videoPath:string; thumbnailPath?:string|null; renderHash:string; durationSeconds?:number|null; }
export interface FinalRenderRecord { sceneId:string; videoPath:string; renderHash:string; durationSeconds:number|null; }
export interface ExportResult { exportId:string; /** Absent for an export made before chapters. */ lessonId?:string|null; path:string; sceneIds:string[]; durationSeconds:number; width:number; height:number; fps:number; codec:"h264"; pixelFormat:"yuv420p"; fileSizeBytes:number; renderHash:string; createdAt:string; soundtrackContentHash?:string|null; soundtrackOffsetSeconds?:number|null; transitions?:string[]; }
export interface SequencePreviewResult { jobId:string; kind:"sequencePreview"; projectId:string; videoPath:string; durationSeconds:number; width:number; height:number; fps:number; }
export interface ExportRecordRequest { projectId:string; finalRenders:FinalRenderRecord[]; export:ExportResult; }
export interface ExportHistory { schemaVersion:1; exports:ExportResult[]; }
