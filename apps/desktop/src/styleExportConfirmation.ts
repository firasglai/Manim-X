import type { ProjectStyleState, SceneRecord, StyleExportAcknowledgement } from "./types/project";

type Confirm = (options: { title: string; message: string; confirmLabel: string }) => Promise<boolean>;

/** Refresh when Export is clicked; the host rechecks this exact acknowledgement. */
export async function confirmStyleExport(
  readStyle: () => Promise<ProjectStyleState>,
  confirm: Confirm,
  scenes: SceneRecord[],
): Promise<StyleExportAcknowledgement | null | undefined> {
  const state = await readStyle();
  const sceneIds = [...state.mismatchedSceneIds];
  if (!sceneIds.length) return undefined;
  if (!state.activeRef) throw new Error("The active project style is unavailable. Refresh before exporting.");
  const activeStyleHash = state.activeRef.contentHash;
  const affected = sceneIds.map(id => {
    const title = scenes.find(scene => scene.id === id)?.title;
    return title ? `${title} (${id})` : id;
  });
  const accepted = await confirm({
    title: "Export older theme?",
    message: `These AI-generated scenes use an older project theme: ${affected.join(", ")}. Current style hash: ${activeStyleHash}. Export anyway?`,
    confirmLabel: "Export anyway",
  });
  return accepted ? { activeStyleHash, sceneIds } : null;
}
