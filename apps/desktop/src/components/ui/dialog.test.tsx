import { act, fireEvent, render, screen, waitFor } from "@testing-library/react";
import { useState } from "react";
import { expect, it, vi } from "vitest";
import { AskDialog } from "../AskDialog";
import { Menu, MenuContent, MenuItem, MenuTrigger } from "./menu";

const rename = { title: "Name", message: "Pick a name.", label: "Title", initialValue: "Orbit", confirmLabel: "Save" };
const remove = { title: "Delete?", message: "It will be moved.", confirmLabel: "Delete", danger: true };

function Harness({ request, fromMenu = false }: { request: typeof rename | typeof remove; fromMenu?: boolean }) {
  const [open, setOpen] = useState(false);
  const [removed, setRemoved] = useState(false);
  return <main tabIndex={-1}>
    {!removed && (fromMenu
      ? <Menu><MenuTrigger>More</MenuTrigger><MenuContent><MenuItem onSelect={() => setOpen(true)}>Delete</MenuItem></MenuContent></Menu>
      : <button onClick={() => setOpen(true)}>Open</button>)}
    {open && <AskDialog request={request} onSettle={(answer) => { setOpen(false); if (answer !== null && request === remove) setRemoved(true); }}/>}
  </main>;
}
const openFrom = async (name: string) => {
  const button = screen.getByRole("button", { name });
  act(() => button.focus());
  fireEvent.click(button);
  return button;
};

it("returns focus to the opener after Escape, even when a field took focus on open", async () => {
  render(<Harness request={rename}/>);
  const opener = await openFrom("Open");
  const field = screen.getByRole("textbox", { name: "Title" });
  expect(field).toHaveFocus();
  fireEvent.keyDown(field, { key: "Escape" });
  await waitFor(() => expect(opener).toHaveFocus());
  expect(screen.queryByRole("dialog")).not.toBeInTheDocument();
});

it("returns focus to the menu button when a menu item opened the dialog", async () => {
  render(<Harness request={remove} fromMenu/>);
  const trigger = await openFrom("More");
  const item = await screen.findByRole("menuitem", { name: "Delete" });
  act(() => item.focus());
  fireEvent.click(item);
  fireEvent.click(await screen.findByRole("button", { name: "Cancel" }));
  await waitFor(() => expect(trigger).toHaveFocus());
});

it("starts a destructive question on Cancel, and moves focus to the app when the opener is gone", async () => {
  render(<Harness request={remove}/>);
  await openFrom("Open");
  expect(screen.getByRole("button", { name: "Cancel" })).toHaveFocus();
  fireEvent.click(screen.getByRole("button", { name: "Delete" }));
  await waitFor(() => expect(screen.getByRole("main")).toHaveFocus());
});

it("stays open while a message or job progress above it is used", async () => {
  const onSettle = vi.fn();
  render(<><aside className="export-panel"><button>Cancel export</button></aside><p>Outside</p><AskDialog request={remove} onSettle={onSettle}/></>);
  // Radix starts listening for outside presses on the next task.
  await act(() => new Promise((resolve) => setTimeout(resolve, 0)));
  const press = (target: Element) => { fireEvent.pointerDown(target); fireEvent.click(target); };
  press(screen.getByText("Cancel export"));
  expect(onSettle).not.toHaveBeenCalled();
  press(screen.getByText("Outside"));
  await waitFor(() => expect(onSettle).toHaveBeenCalledWith(null));
});
