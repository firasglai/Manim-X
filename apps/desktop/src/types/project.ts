export interface RenderSettings { aspectRatio: string; width: number; height: number; fps: number; backgroundColor: string; }
export interface ProjectTemplateLibrary { manifestPath: "templates/manifest.json"; packId: string; packVersion: string; manifestHash: string; }
export interface TemplateOrigin { templateId: string; templateVersion: string; templateHash: string; }
export interface TemplateDescriptor { schemaVersion: 1; id: string; version: string; title: string; description: string; tags: string[]; sceneClass: string; manimVersion: string; supportedAspectRatios: Array<"16:9" | "9:16" | "1:1">; codePath: string; thumbnailPath: string; codeHash: string; origin: "evs"; license: string; }
export interface TemplateListItem { descriptor: TemplateDescriptor; compatible: boolean; compatibilityErrors: string[]; }
export interface TemplateLibraryError { code: string; message: string; }
export interface TemplateLibrarySnapshot { initialized: boolean; library: ProjectTemplateLibrary | null; templates: TemplateListItem[]; errors: TemplateLibraryError[]; }
export interface TemplateContent { descriptor: TemplateDescriptor; source: string; }
export interface SceneRecord { id: string; title: string; className: string; codePath: string; order: number; durationSeconds: number | null; previewPath: string | null; finalPath: string | null; thumbnailPath: string | null; templateOrigin?: TemplateOrigin | null; currentCodeHash: string; lastRenderHash: string | null; finalRenderHash?: string | null; status: "empty" | "modified" | "queued" | "rendering" | "ready" | "failed" | "cancelled"; createdAt: string; updatedAt: string; }
export interface ProjectDocument { schemaVersion: 1; id: string; title: string; createdAt: string; updatedAt: string; engine: { name: "manim-ce"; version: string }; renderSettings: RenderSettings; templateLibrary?: ProjectTemplateLibrary | null; sceneOrder: string[]; scenes: SceneRecord[]; }
export interface ProjectSnapshot { rootPath: string; project: ProjectDocument; }
export interface SceneUpdate { title?: string; className?: string; }
export interface ArtifactRevisionRequest { artifactType: string; sceneId?: string; artifact: Record<string, unknown>; }
export interface RenderRecordRequest { sceneId:string; jobId?:string|null; mode:"preview"|"final"; videoPath:string; thumbnailPath?:string|null; renderHash:string; durationSeconds?:number|null; }
export interface FinalRenderRecord { sceneId:string; videoPath:string; renderHash:string; durationSeconds:number|null; }
export interface ExportResult { exportId:string; path:string; sceneIds:string[]; durationSeconds:number; width:number; height:number; fps:number; codec:"h264"; pixelFormat:"yuv420p"; fileSizeBytes:number; renderHash:string; createdAt:string; }
export interface ExportRecordRequest { projectId:string; finalRenders:FinalRenderRecord[]; export:ExportResult; }
export interface ExportHistory { schemaVersion:1; exports:ExportResult[]; }
