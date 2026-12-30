import { describe, expect, it } from "vitest";
import { lineDiff } from "./lineDiff";

const changed = (before: string, after: string) => {
  const diff = lineDiff(before, after);
  return [diff.before, diff.after].map((lines) => lines.filter((line) => line.changed).map((line) => line.text));
};

describe("line diff", () => {
  it("marks nothing for equal text, whatever its line endings", () => {
    expect(changed("a\nb\nc", "a\r\nb\r\nc")).toEqual([[], []]);
  });

  it("marks edits, additions and removals between unchanged lines", () => {
    expect(changed("a\nold\nb\nc\ngone\nd", "a\nnew\nb\nadded\nc\nd")).toEqual([["old", "gone"], ["new", "added"]]);
    expect(changed("", "x")).toEqual([[""], ["x"]]);
  });

  it("keeps every line and stays bounded for a very large rewrite", () => {
    const text = (prefix: string) => ["same", ...Array.from({ length: 3000 }, (_, index) => `${prefix}${index}`), "end"].join("\n");
    const diff = lineDiff(text("a"), text("b"));
    expect(diff.after).toHaveLength(3002);
    expect(diff.after.filter((line) => line.changed)).toHaveLength(3000);
  });
});
