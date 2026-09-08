import { fireEvent, render, screen } from "@testing-library/react";
import { describe, expect, it, vi } from "vitest";
import { RuntimeSetupGate } from "./RuntimeSetupGate";
import type { PythonRuntimeStatus } from "../types/agent";

const status = (overrides: Partial<PythonRuntimeStatus> = {}): PythonRuntimeStatus => ({
  ready: false,
  installing: false,
  source: "none",
  pythonPath: null,
  version: null,
  missingModules: ["bm25s", "jsonschema", "yaml", "manim"],
  ffmpegPath: null,
  managedRoot: "C:\\Users\\x\\AppData\\Roaming\\evs\\runtime",
  message: "No Python 3.11+ environment was found.",
  ...overrides,
});

const noop = () => {};

describe("runtime setup gate", () => {
  it("names what gets installed, where it lands, and that LaTeX stays separate", () => {
    render(<RuntimeSetupGate status={status()} progress={null} error={null} onInstall={noop} onCancel={noop} onRecheck={noop}/>);
    expect(screen.getByRole("heading",{name:"One-time setup"})).toBeInTheDocument();
    expect(screen.getByText("Python 3.11")).toBeInTheDocument();
    expect(screen.getByText("Manim CE 0.20.1")).toBeInTheDocument();
    expect(screen.getByText("FFmpeg")).toBeInTheDocument();
    expect(screen.getByText(/AppData\\Roaming\\evs\\runtime/)).toBeInTheDocument();
    expect(screen.getByText(/LaTeX is separate/)).toBeInTheDocument();
  });

  it("starts the install from the primary action", () => {
    const onInstall = vi.fn();
    render(<RuntimeSetupGate status={status()} progress={null} error={null} onInstall={onInstall} onCancel={noop} onRecheck={noop}/>);
    fireEvent.click(screen.getByRole("button",{name:"Install the rendering runtime"}));
    expect(onInstall).toHaveBeenCalledOnce();
  });

  it("replaces the install action with live progress and a cancel while running", () => {
    const onCancel = vi.fn();
    render(<RuntimeSetupGate
      status={status({installing:true})}
      progress={{stage:"installingPackages",percentage:60,message:"Resolving manim==0.20.1",error:null}}
      error={null} onInstall={noop} onCancel={onCancel} onRecheck={noop}/>);
    expect(screen.getByText("Installing Manim and FFmpeg")).toBeInTheDocument();
    expect(screen.getByText("Resolving manim==0.20.1")).toBeInTheDocument();
    expect(screen.getByRole("progressbar")).toHaveValue(60);
    expect(screen.queryByRole("button",{name:"Install the rendering runtime"})).not.toBeInTheDocument();
    fireEvent.click(screen.getByRole("button",{name:"Cancel"}));
    expect(onCancel).toHaveBeenCalledOnce();
  });

  it("reports a failure without hiding the retry path", () => {
    const onRecheck = vi.fn();
    render(<RuntimeSetupGate
      status={status()}
      progress={{stage:"failed",percentage:0,message:"Runtime installation failed.",error:"checksum mismatch"}}
      error="checksum mismatch" onInstall={noop} onCancel={noop} onRecheck={onRecheck}/>);
    expect(screen.getByRole("alert")).toHaveTextContent("checksum mismatch");
    fireEvent.click(screen.getByRole("button",{name:"Check again"}));
    expect(onRecheck).toHaveBeenCalledOnce();
  });

  it("tells a user with a partial Python exactly what is missing", () => {
    render(<RuntimeSetupGate
      status={status({source:"system", pythonPath:"C:\\Python311\\python.exe", version:"3.11.9", missingModules:["manim"], message:"Python 3.11.9 is missing manim."})}
      progress={null} error={null} onInstall={noop} onCancel={noop} onRecheck={noop}/>);
    expect(screen.getByText("Python 3.11.9 is missing manim.")).toBeInTheDocument();
    fireEvent.click(screen.getByText("Use an existing Python instead"));
    expect(screen.getByText("C:\\Python311\\python.exe")).toBeInTheDocument();
    expect(screen.getByText("manim")).toBeInTheDocument();
  });
});
