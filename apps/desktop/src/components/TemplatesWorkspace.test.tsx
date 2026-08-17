import { fireEvent, render, screen } from "@testing-library/react";
import { describe, expect, it, vi } from "vitest";
import { TemplatesWorkspace } from "./TemplatesWorkspace";
import { isReferencePreviewSceneId, referencePreviewTemplateId } from "../services/tauriCommands";
import type { ReferenceTemplateDescriptor } from "../types/project";

const descriptor:ReferenceTemplateDescriptor={id:"permutations-combinations",version:"1.0.0",title:"Permutations vs combinations",description:"A phased combinatorics explanation.",category:"Math",tags:["combinatorics","phases"],sceneClass:"PermutationsCombinations",manimVersion:"0.20.1",sourceHash:"a".repeat(64)};
const idleProps = {
  templates:[descriptor],
  mediaById:{[descriptor.id]:{thumbnailPath:"C:/cache/bundled.png",videoPath:null}},
  playback:null,
  renderingTemplateId:null,
  renderElapsedMs:0,
  renderError:null,
  rendererReady:true,
  rendererBusy:false,
  loading:false,
  onRefresh:()=>undefined,
  onPlay:()=>undefined,
  onCancelRender:()=>undefined,
  onClosePlayback:()=>undefined,
  onCopyReference:()=>undefined,
  onClose:()=>undefined,
};

describe("TemplatesWorkspace",()=>{
  it("shows bundled references globally and filters them",()=>{
    render(<TemplatesWorkspace {...idleProps}/>);
    expect(screen.getByText("Templates")).toBeInTheDocument();
    expect(screen.getByText("Bundled global catalog")).toBeInTheDocument();
    expect(document.querySelector(".template-thumbnail img")).toHaveAttribute("src", "C:/cache/bundled.png");
    fireEvent.change(screen.getByRole("textbox",{name:"Search templates"}),{target:{value:"missing"}});
    expect(screen.getByText("No templates match this filter.")).toBeInTheDocument();
  });

  it("plays through a loader then opens a video modal instead of source", async ()=>{
    const onPlay=vi.fn(); const onCopyReference=vi.fn(async()=>{}); const onClosePlayback=vi.fn(); const onCancelRender=vi.fn();
    const {rerender}=render(<TemplatesWorkspace {...idleProps} onPlay={onPlay} onCopyReference={onCopyReference} onClosePlayback={onClosePlayback} onCancelRender={onCancelRender}/>);
    fireEvent.click(screen.getByRole("button",{name:`Play ${descriptor.title}`}));
    fireEvent.click(screen.getByRole("button",{name:`Copy reference for ${descriptor.title}`}));
    expect(onPlay).toHaveBeenCalledWith(descriptor.id);
    expect(onCopyReference).toHaveBeenCalledWith(descriptor.id);
    expect(await screen.findByText("Copied")).toBeInTheDocument();
    rerender(<TemplatesWorkspace {...idleProps} renderingTemplateId={descriptor.id} renderElapsedMs={1500} onPlay={onPlay} onCopyReference={onCopyReference} onClosePlayback={onClosePlayback} onCancelRender={onCancelRender}/>);
    expect(screen.getByRole("status")).toHaveTextContent("Rendering 1.5s");
    expect(screen.queryByRole("dialog")).not.toBeInTheDocument();
    fireEvent.click(screen.getByRole("button",{name:"Cancel"}));
    expect(onCancelRender).toHaveBeenCalled();
    rerender(<TemplatesWorkspace {...idleProps} playback={{templateId:descriptor.id,title:descriptor.title,category:descriptor.category,manimVersion:descriptor.manimVersion,description:descriptor.description,videoUrl:"https://example.test/preview.mp4",source:"from manim import *\nclass PermutationsCombinations(Scene):\n    pass\n"}} onPlay={onPlay} onCopyReference={onCopyReference} onClosePlayback={onClosePlayback} onCancelRender={onCancelRender}/>);
    expect(screen.getByRole("dialog",{name:`Template preview: ${descriptor.title}`})).toBeInTheDocument();
    expect(screen.getByLabelText(`Template video: ${descriptor.title}`)).toBeInTheDocument();
    expect(screen.queryByText(/class PermutationsCombinations/)).not.toBeInTheDocument();
    fireEvent.click(screen.getByRole("button",{name:"View source"}));
    expect(screen.getByText(/class PermutationsCombinations/)).toBeInTheDocument();
    fireEvent.click(screen.getByRole("button",{name:"Close template preview"}));
    expect(onClosePlayback).toHaveBeenCalled();
  });

  it("keeps play and reference copying available without a project",()=>{
    render(<TemplatesWorkspace {...idleProps}/>);
    expect(screen.getByRole("button",{name:`Play ${descriptor.title}`})).toBeEnabled();
    expect(screen.getByRole("button",{name:`Copy reference for ${descriptor.title}`})).toBeEnabled();
    expect(screen.getByText(`@reference:${descriptor.id}`)).toBeInTheDocument();
  });

  it("disables play when the renderer is busy or not ready",()=>{
    const {rerender}=render(<TemplatesWorkspace {...idleProps} rendererReady={false}/>);
    expect(screen.getByRole("button",{name:`Play ${descriptor.title}`})).toBeDisabled();
    rerender(<TemplatesWorkspace {...idleProps} rendererBusy/>);
    expect(screen.getByRole("button",{name:`Play ${descriptor.title}`})).toBeDisabled();
  });
});

describe("reference preview identity",()=>{
  it("reserves refpreview_ scene IDs outside the project scene namespace",()=>{
    expect(isReferencePreviewSceneId("refpreview_logarithms")).toBe(true);
    expect(isReferencePreviewSceneId("scene_1")).toBe(false);
    expect(referencePreviewTemplateId("refpreview_permutations-combinations")).toBe("permutations-combinations");
  });
});
