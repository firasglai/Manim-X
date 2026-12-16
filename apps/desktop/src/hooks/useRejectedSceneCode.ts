import { useEffect, useState } from "react";
import { isDesktopRuntime, readRejectedSceneCode } from "../services/tauriCommands";
import type { RejectedSceneCode, SceneTask } from "../types/agent";

/**
 * The rejected-code evidence (Decision 0050) of a failed or cancelled scene task, or null.
 * It is re-read when the task changes status or is updated, and on every project load because
 * the caller passes the task the project reload just produced. Only the task ID crosses to the
 * host; a missing file is an ordinary null, not an error.
 */
export function useRejectedSceneCode(task: Pick<SceneTask, "taskId" | "status" | "updatedAt"> | null | undefined): RejectedSceneCode | null {
  const [rejected, setRejected] = useState<RejectedSceneCode | null>(null);
  const taskId = task?.taskId ?? null;
  const status = task?.status ?? null;
  const updatedAt = task?.updatedAt ?? null;
  useEffect(() => {
    if (!taskId || (status !== "failed" && status !== "cancelled") || !isDesktopRuntime()) { setRejected(null); return; }
    let current = true;
    readRejectedSceneCode(taskId)
      .then((value) => { if (current) setRejected(value); })
      .catch(() => { if (current) setRejected(null); });
    return () => { current = false; };
  }, [taskId, status, updatedAt]);
  // A previous task's evidence must never flash while the next read is in flight.
  return rejected && (rejected.taskId ?? rejected.runId) === taskId ? rejected : null;
}
