import { render, screen } from "@testing-library/react";
import { describe, expect, it, vi } from "vitest";
import { SequencePreviewPanel } from "./SequencePreviewPanel";

const props = {
  stage: "normalizingScene" as const,
  sceneIndex: 5,
  totalScenes: 6,
  percentage: 70,
  onCancel: vi.fn(),
};

describe("SequencePreviewPanel", () => {
  it("hides when inactive", () => {
    render(<SequencePreviewPanel {...props} active={false} />);
    expect(screen.queryByLabelText("Sequence preview progress")).not.toBeInTheDocument();
  });

  it("shows scene progress and cancel while active", () => {
    render(<SequencePreviewPanel {...props} active />);
    expect(screen.getByText("Preparing preview clips")).toBeInTheDocument();
    expect(screen.getByText("Scene 5 of 6")).toBeInTheDocument();
    expect(screen.getByRole("button", { name: /cancel/i })).toBeEnabled();
  });
});
