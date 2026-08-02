export interface RenderSettings { aspectRatio: string; width: number; height: number; fps: number; backgroundColor: string; }
export interface SceneRecord { id: string; title: string; className: string; codePath: string; order: number; durationSeconds: number | null; previewPath: string | null; finalPath: string | null; thumbnailPath: string | null; currentCodeHash: string; lastRenderHash: string | null; status: "empty" | "modified" | "queued" | "rendering" | "ready" | "failed" | "cancelled"; createdAt: string; updatedAt: string; }
export interface ProjectDocument { schemaVersion: 1; id: string; title: string; createdAt: string; updatedAt: string; engine: { name: "manim-ce"; version: string }; renderSettings: RenderSettings; sceneOrder: string[]; scenes: SceneRecord[]; }
export interface ProjectSnapshot { rootPath: string; project: ProjectDocument; }
export interface SceneUpdate { title?: string; className?: string; }
export interface ArtifactRevisionRequest { artifactType: string; sceneId?: string; artifact: Record<string, unknown>; }
export interface RenderRecordRequest { sceneId:string; videoPath:string; thumbnailPath?:string|null; renderHash:string; durationSeconds?:number|null; }

