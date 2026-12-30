export interface DiffLine { text: string; changed: boolean }

/** Above this many comparisons the middle of a very large source is simply marked as changed. */
const MAX_CELLS = 4_000_000;

/** Mark the lines that a longest common subsequence cannot pair up, on both sides. */
export function lineDiff(before: string, after: string): { before: DiffLine[]; after: DiffLine[] } {
  const a = before.split(/\r?\n/);
  const b = after.split(/\r?\n/);
  let start = 0;
  while (start < a.length && start < b.length && a[start] === b[start]) start += 1;
  let tail = 0;
  while (tail < a.length - start && tail < b.length - start && a[a.length - 1 - tail] === b[b.length - 1 - tail]) tail += 1;
  const rows = a.length - start - tail;
  const columns = b.length - start - tail;
  const keptBefore = new Set<number>();
  const keptAfter = new Set<number>();
  if (rows * columns <= MAX_CELLS) {
    // lengths[i][j]: common lines still ahead when both middles are read from i and j.
    const lengths = Array.from({ length: rows + 1 }, () => new Uint32Array(columns + 1));
    for (let i = rows - 1; i >= 0; i -= 1) {
      for (let j = columns - 1; j >= 0; j -= 1) {
        lengths[i][j] = a[start + i] === b[start + j]
          ? lengths[i + 1][j + 1] + 1
          : Math.max(lengths[i + 1][j], lengths[i][j + 1]);
      }
    }
    for (let i = 0, j = 0; i < rows && j < columns;) {
      if (a[start + i] === b[start + j]) {
        keptBefore.add(start + i);
        keptAfter.add(start + j);
        i += 1;
        j += 1;
      } else if (lengths[i + 1][j] >= lengths[i][j + 1]) i += 1;
      else j += 1;
    }
  }
  const mark = (lines: string[], kept: Set<number>) => lines.map((text, index) => ({
    text, changed: index >= start && index < lines.length - tail && !kept.has(index),
  }));
  return { before: mark(a, keptBefore), after: mark(b, keptAfter) };
}
