import type { SceneTaskJobResult, VisualCriticStatus } from "../types/agent";

export const VISUAL_QA_CONSENT_MESSAGE = "Run Visual QA? Eight rendered frames, bounded approved scene/style context and any pinned visual instruction will leave this computer through OpenRouter. No Python source, local path, full video, or credential is sent.";

export async function runVisualQaWithConsent(
  taskId: string,
  confirm: (message: string) => boolean,
  getStatus: () => Promise<VisualCriticStatus>,
  run: (taskId: string) => Promise<SceneTaskJobResult>,
): Promise<SceneTaskJobResult | null> {
  if (!confirm(VISUAL_QA_CONSENT_MESSAGE)) return null;
  const critic = await getStatus();
  if (!critic.configured) throw new Error(critic.message);
  return run(taskId);
}
