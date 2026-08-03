import { render, screen } from "@testing-library/react";
import { describe, expect, it, vi } from "vitest";
import { ExportPanel } from "./ExportPanel";

const props = {
  stage: "renderingScene" as const,
  sceneIndex: 1,
  totalScenes: 3,
  percentage: 25,
  onCancel: vi.fn(),
};

describe("ExportPanel", () => {
  it("disappears after export completion", () => {
    render(<ExportPanel {...props} status="completed" />);
    expect(screen.queryByRole("complementary")).not.toBeInTheDocument();
    expect(screen.queryByRole("button", { name: /reveal/i })).not.toBeInTheDocument();
  });

  it("remains available only for active progress and cancellation", () => {
    render(<ExportPanel {...props} status="exporting" />);
    expect(screen.getByText("Scene 1 of 3")).toBeInTheDocument();
    expect(screen.getByRole("button", { name: /cancel/i })).toBeEnabled();
  });
});
