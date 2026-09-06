export type VideoCategory = "General" | "Math" | "Physics" | "Chemistry";
export interface ReferenceTemplateDescriptor { id:string; version:string; title:string; description:string; category:VideoCategory; tags:string[]; sceneClass:string; manimVersion:string; sourceHash:string; }
export interface ReferenceTemplateContent { descriptor:ReferenceTemplateDescriptor; source:string; }
export interface ReferenceTemplatePreview { templateId:string; sceneId:string; cached:boolean; videoPath:string|null; thumbnailPath:string|null; jobId:string|null; }
export interface ReferenceTemplateMedia { thumbnailPath:string|null; videoPath:string|null; }
export interface ReferenceTemplateRef { templateId:string; templateVersion:string; templateHash:string; title:string; category:VideoCategory; }
export interface ArtifactRef { artifactId:string; revision:number; contentHash:string; }
export interface ThemeToken { id:string; label:string; color:string; }
export type TypographyRoleId = "display"|"headline"|"body"|"caption"|"annotation"|"objectLabel"|"mathPrimary"|"mathSecondary";
export type MotionRecipe = "guided-reveal"|"continuous-trace"|"parameter-morph"|"projection-mapping"|"progressive-accumulation"|"field-reconfiguration"|"object-transfer"|"cause-effect-transform"|"emphasis-pulse"|"reading-hold";
export interface TypographyRole { id:TypographyRoleId;fontFamily:string;fontSize:number;weight:"normal"|"medium"|"semibold"|"bold";colorToken:string;lineSpacing:number;maxWidthPercent:number; }
export interface ShapeLanguage { primaryStrokeWidth:number;secondaryStrokeWidth:number;guideStrokeWidth:number;focalFillOpacity:number;supportingFillOpacity:number;dotRadius:number;arrowStrokeWidth:number;maxArrowTipRatio:number;cornerRadius:number;rules:string[]; }
export interface CompositionGrammar { density:"sparse"|"balanced"|"dense";maxSimultaneousTextBlocks:number;maxDominantObjects:number;layerOrder:Array<"background"|"guide"|"supporting"|"focal"|"annotation">;cleanupPolicy:"remove"|"dim"|"transform";layouts:Array<"central-demonstration"|"diagram-panel"|"split-comparison"|"full-stage-trace">;rules:string[]; }
export interface MotionGrammar { recipes:MotionRecipe[];revealSeconds:number;transitionSeconds:number;holdSeconds:number;rateFunction:"smooth"|"linear"|"ease-in-out";continuityPolicy:"preserve-transform"|"replace-cleanly"|"dim-supporting";rules:string[]; }
export interface ProjectStyleContent {
  typography:{fontFamily:string;headlineSize:number;bodySize:number;mathSize:number;mathRenderer:"latex";roles?:TypographyRole[]};
  palette:{background:string;text:string;accents:string[];tokens:ThemeToken[]};
  layout:{safeMarginPercent:number;rules:string[]};
  shapeLanguage?:ShapeLanguage;
  composition?:CompositionGrammar;
  motionGrammar?:MotionGrammar;
  camera:string[];pacing:string[];captions:string[];accessibility:string[];
}
export type CompleteProjectStyleContent = Omit<ProjectStyleContent,"typography"|"shapeLanguage"|"composition"|"motionGrammar"> & {typography:Omit<ProjectStyleContent["typography"],"roles">&{roles:TypographyRole[]};shapeLanguage:ShapeLanguage;composition:CompositionGrammar;motionGrammar:MotionGrammar};
export interface ProjectStyleState { active:({content:ProjectStyleContent}&Record<string,unknown>)|null; activeRef:ArtifactRef|null; mismatchedSceneIds:string[]; }
export interface StyleExportAcknowledgement { activeStyleHash:string; sceneIds:string[]; }
export interface RenderSettings { aspectRatio: string; width: number; height: number; fps: number; backgroundColor: string; }
export interface ProjectTemplateLibrary { manifestPath: "templates/manifest.json"; packId: string; packVersion: string; manifestHash: string; }
export interface TemplateOrigin { templateId: string; templateVersion: string; templateHash: string; }
export interface TemplateDescriptor { schemaVersion: 1; id: string; version: string; title: string; description: string; tags: string[]; sceneClass: string; manimVersion: string; supportedAspectRatios: Array<"16:9" | "9:16" | "1:1">; codePath: string; thumbnailPath: string; codeHash: string; origin: "evs"; license: string; }
export interface TemplateListItem { descriptor: TemplateDescriptor; compatible: boolean; compatibilityErrors: string[]; }
export interface TemplateLibraryError { code: string; message: string; }
export interface TemplateLibrarySnapshot { initialized: boolean; library: ProjectTemplateLibrary | null; templates: TemplateListItem[]; errors: TemplateLibraryError[]; }
export interface TemplateContent { descriptor: TemplateDescriptor; source: string; }
export type TransitionType = "cut" | "fade" | "crossfade";
export type CoveragePolicy = "block" | "hold" | "silentTail";
export interface ProjectSoundtrack { relativePath: string; contentHash: string; durationSeconds: number; offsetSeconds: number; originalFilename?: string | null; coveragePolicy?: CoveragePolicy | null; }
export interface SceneRecord { id: string; title: string; className: string; codePath: string; order: number; durationSeconds: number | null; slotStartSeconds?: number | null; transitionOut?: TransitionType | null; previewPath: string | null; finalPath: string | null; thumbnailPath: string | null; templateOrigin?: TemplateOrigin | null; styleCharterRef?: ArtifactRef | null; currentCodeHash: string; lastRenderHash: string | null; finalRenderHash?: string | null; status: "empty" | "modified" | "queued" | "rendering" | "ready" | "failed" | "cancelled"; createdAt: string; updatedAt: string; }
export interface ProjectDocument { schemaVersion: 1; id: string; title: string; createdAt: string; updatedAt: string; engine: { name: "manim-ce"; version: string }; renderSettings: RenderSettings; templateLibrary?: ProjectTemplateLibrary | null; activeStyleCharter?: ArtifactRef | null; soundtrack?: ProjectSoundtrack | null; sceneOrder: string[]; scenes: SceneRecord[]; }
export interface ProjectSnapshot { rootPath: string; project: ProjectDocument; }
export interface SceneUpdate { title?: string; className?: string; }
export interface ArtifactRevisionRequest { artifactType: string; sceneId?: string; artifact: Record<string, unknown>; }
export interface RenderRecordRequest { sceneId:string; jobId?:string|null; mode:"preview"|"final"; videoPath:string; thumbnailPath?:string|null; renderHash:string; durationSeconds?:number|null; }
export interface FinalRenderRecord { sceneId:string; videoPath:string; renderHash:string; durationSeconds:number|null; }
export interface ExportResult { exportId:string; path:string; sceneIds:string[]; durationSeconds:number; width:number; height:number; fps:number; codec:"h264"; pixelFormat:"yuv420p"; fileSizeBytes:number; renderHash:string; createdAt:string; soundtrackContentHash?:string|null; soundtrackOffsetSeconds?:number|null; transitions?:string[]; }
export interface SequencePreviewResult { jobId:string; kind:"sequencePreview"; projectId:string; videoPath:string; durationSeconds:number; width:number; height:number; fps:number; }
export interface ExportRecordRequest { projectId:string; finalRenders:FinalRenderRecord[]; export:ExportResult; }
export interface ExportHistory { schemaVersion:1; exports:ExportResult[]; }
