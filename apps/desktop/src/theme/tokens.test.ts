import { createHash } from "node:crypto";
import { existsSync, readdirSync, readFileSync } from "node:fs";
import { describe, expect, it } from "vitest";

const css = readFileSync("src/styles/tokens.css", "utf8");
const block = (selector: string) => Object.fromEntries(
  [...css.slice(css.indexOf(`${selector} {`)).split("}")[0].matchAll(/(--[a-z-]+): (#[0-9a-f]{6});/g)].map((match) => [match[1], match[2]]));
const base = block(":root");
const groups = {
  "chrome dark": { prefix: "--chrome-", values: base },
  "chrome light": { prefix: "--chrome-", values: { ...base, ...block(':root[data-chrome="light"]') } },
  "editor light": { prefix: "--editor-", values: base },
  "editor dark": { prefix: "--editor-", values: { ...base, ...block(':root[data-editor="dark"]') } },
};

type Rgb = [number, number, number];
const rgb = (hex: string): Rgb => [1, 3, 5].map((at) => parseInt(hex.slice(at, at + 2), 16)) as Rgb;
const over = (top: string, alpha: number, under: string): Rgb => rgb(under).map((value, i) => value * (1 - alpha) + rgb(top)[i] * alpha) as Rgb;
const luminance = (color: Rgb) => {
  const [r, g, b] = color.map((value) => { const c = value / 255; return c <= 0.04045 ? c / 12.92 : ((c + 0.055) / 1.055) ** 2.4; });
  return 0.2126 * r + 0.7152 * g + 0.0722 * b;
};
const contrast = (a: Rgb, b: Rgb) => {
  const [light, dark] = [luminance(a), luminance(b)].sort((x, y) => y - x);
  return (light + 0.05) / (dark + 0.05);
};

describe("theme tokens", () => {
  for (const [name, { prefix, values }] of Object.entries(groups)) {
    const get = (token: string) => { const value = values[`${prefix}${token}`]; expect(value, `${prefix}${token}`).toBeDefined(); return value; };
    const surfaces = prefix === "--chrome-" ? ["bg", "panel", "raised"] : ["bar", "canvas", "selected", "clip"];

    it(`${name}: text reaches 4.5:1 and focus 3:1 on every surface`, () => {
      for (const surface of surfaces) {
        for (const text of ["text", "muted", "accent-text", "danger", "warn", "ok"]) {
          expect(contrast(rgb(get(text)), rgb(get(surface))), `${text} on ${surface}`).toBeGreaterThanOrEqual(4.5);
        }
        // --evs-focus is the accent text colour.
        expect(contrast(rgb(get("accent-text")), rgb(get(surface))), `focus on ${surface}`).toBeGreaterThanOrEqual(3);
      }
    });

    const softAlpha = Number(new RegExp(`${prefix === "--chrome-" ? "chrome" : "editor"}"\\] \\{[^}]*--evs-accent-soft: [^;]* (\\d+)%, transparent`).exec(css)?.[1]) / 100;

    it(`${name}: tinted badges and filled buttons stay readable`, () => {
      for (const surface of surfaces.filter((item) => item !== "canvas")) {
        expect(contrast(rgb(get("accent-text")), over(base["--evs-accent"], softAlpha, get(surface))), `accent badge on ${surface}`).toBeGreaterThanOrEqual(4.5);
        for (const tone of ["danger", "warn", "ok"]) expect(contrast(rgb(get(tone)), over(get(tone), 0.1, get(surface))), `${tone} badge on ${surface}`).toBeGreaterThanOrEqual(4.5);
      }
      const filled = prefix === "--chrome-" ? ["send-idle-fg", "send-idle"] : ["export-fg", "export"];
      expect(contrast(rgb(get(filled[0])), rgb(get(filled[1])))).toBeGreaterThanOrEqual(4.5);
      expect(contrast(rgb(base["--evs-accent-fg"]), rgb(base["--evs-accent"]))).toBeGreaterThanOrEqual(4.5);
    });
  }

  it("maps the same semantic names for both surfaces", () => {
    const names = (selector: string) => [...css.slice(css.indexOf(`${selector} {`)).split("}")[0].matchAll(/(--evs-[a-z0-9-]+):/g)].map((match) => match[1]);
    const editor = new Set(names('\n[data-surface="editor"]'));
    // The editor has no chat input, so it needs no Send colours.
    expect(names(':root, [data-surface="chrome"]').filter((name) => !name.startsWith("--evs-send") && !editor.has(name))).toEqual([]);
  });
});

describe("interface colours", () => {
  // Drawn from an approved plan's palette, so these are content and not theme.
  const contentColours = ["src/components/planInspect.tsx"];
  const files = readdirSync("src", { recursive: true, encoding: "utf8" }).map((file) => `src/${file.replaceAll("\\", "/")}`)
    .filter((file) => /\.(css|tsx?)$/.test(file) && !/\.test\.tsx?$/.test(file) && file !== "src/styles/tokens.css" && !contentColours.includes(file));

  it("are written only in tokens.css", () => {
    expect(files).toContain("src/App.css");
    const found = files.flatMap((file) => (readFileSync(file, "utf8").match(/#(?:[0-9a-f]{8}|[0-9a-f]{6}|[0-9a-f]{3,4})\b(?!-)|\b(?:rgb|hsl)a?\(/gi) ?? []).map((colour) => `${file}: ${colour}`));
    expect(found).toEqual([]);
  });

  it("use only token names that exist", () => {
    const defined = new Set([...css.matchAll(/(--evs-[a-z0-9-]+):/g)].map((match) => match[1]));
    const used = files.flatMap((file) => [...readFileSync(file, "utf8").matchAll(/var\((--(?:evs|academia)-[a-z0-9-]+)/g)].map((match) => match[1]));
    expect(used.filter((name) => !defined.has(name))).toEqual([]);
  });
});

describe("first paint and bundled fonts", () => {
  const html = readFileSync("index.html", "utf8");

  it("runs the theme script before the token stylesheet and the app, with no inline script", () => {
    const [script, sheet, app] = ['<script src="/theme-boot.js"></script>', 'href="/src/styles/tokens.css"', 'src="/src/main.tsx"'].map((part) => html.indexOf(part));
    expect(script).toBeGreaterThan(0);
    expect(sheet).toBeGreaterThan(script);
    expect(app).toBeGreaterThan(sheet);
    expect([...html.matchAll(/<script[^>]*>([^<]*)</g)].map((match) => match[1].trim())).toEqual(["", ""]);
  });

  it("keeps the content security policy unchanged", () => {
    expect(JSON.parse(readFileSync("src-tauri/tauri.conf.json", "utf8")).app.security.csp).toBe(
      "default-src 'self'; img-src 'self' asset: data:; media-src 'self' asset: http://asset.localhost; style-src 'self' 'unsafe-inline'; font-src 'self' data:; connect-src ipc: http://ipc.localhost; worker-src 'self' blob:; frame-src evs-preview://localhost http://evs-preview.localhost; object-src 'none'; base-uri 'none'; form-action 'none'");
  });

  it("ships each font with its licence and recorded hash, and loads nothing remote", () => {
    const readme = readFileSync("src/assets/fonts/README.md", "utf8");
    const files = [...css.matchAll(/url\("\.\.\/([^"]+)"\)/g)].map((match) => `src/${match[1]}`);
    expect(files).toHaveLength(2);
    for (const file of files) {
      expect(readme).toContain(createHash("sha256").update(readFileSync(file)).digest("hex"));
      expect(existsSync(file.replace(/[^/]+$/, "OFL.txt"))).toBe(true);
    }
    expect(css).not.toMatch(/https?:/);
  });
});
