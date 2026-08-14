import type { SceneTask } from "./types/agent";

export function resolveSceneConversation(
  tasks: SceneTask[],
  sceneSessionId: string | null,
  activeTask: SceneTask | null,
  materializedSceneIds: readonly string[],
) {
  const sceneId = sceneSessionId ?? (
    activeTask && materializedSceneIds.includes(activeTask.targetSceneId)
      ? activeTask.targetSceneId
      : null
  );
  return {
    sceneId,
    tasks: sceneId
      ? tasks.filter((task) => task.targetSceneId === sceneId).sort((left, right) => left.createdAt.localeCompare(right.createdAt))
      : [],
  };
}
