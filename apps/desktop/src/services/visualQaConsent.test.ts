import { describe, expect, it, vi } from "vitest";
import type { SceneTaskJobResult } from "../types/agent";
import { runVisualQaWithConsent, VISUAL_QA_CONSENT_MESSAGE } from "./visualQaConsent";

const status = {configured:true,model:"google/gemma-4-26b-a4b-it:free",experimental:true,message:"ready"} as const;

describe("runVisualQaWithConsent", () => {
  it("does not inspect credentials or start a remote run before explicit consent", async () => {
    const getStatus = vi.fn();
    const run = vi.fn();
    await expect(runVisualQaWithConsent("task_1", () => false, getStatus, run)).resolves.toBeNull();
    expect(getStatus).not.toHaveBeenCalled();
    expect(run).not.toHaveBeenCalled();
  });

  it("discloses the bounded upload and starts only after consent and configuration", async () => {
    const confirm = vi.fn(() => true);
    const getStatus = vi.fn(async () => status);
    const result = {task:{taskId:"task_1"},job:{jobId:"visualqa_1"}} as SceneTaskJobResult;
    const run = vi.fn(async () => result);
    await expect(runVisualQaWithConsent("task_1", confirm, getStatus, run)).resolves.toBe(result);
    expect(confirm).toHaveBeenCalledWith(VISUAL_QA_CONSENT_MESSAGE);
    expect(run).toHaveBeenCalledWith("task_1");
  });
});
