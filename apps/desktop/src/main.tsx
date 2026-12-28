import React from "react";
import ReactDOM from "react-dom/client";
import { loader } from "@monaco-editor/react";
import * as monaco from "monaco-editor/editor/editor.api";
import "monaco-editor/basic-languages/monaco.contribution.js";
import EditorWorker from "monaco-editor/editor/editor.worker?worker";
import App from "./App";
import { startThemeSync } from "./theme/themeStore";

const monacoGlobal = globalThis as typeof globalThis & {
  MonacoEnvironment: { getWorker: () => Worker };
};
monacoGlobal.MonacoEnvironment = { getWorker: () => new EditorWorker() };
loader.config({ monaco });
startThemeSync();

function mount() {
  ReactDOM.createRoot(document.getElementById("root") as HTMLElement).render(
    <React.StrictMode><App /></React.StrictMode>,
  );
}

// Compile-time false in normal builds; neither test bridge nor fixture is shipped.
if (import.meta.env.VITE_DESKTOP_E2E === "1") {
  void import("@wdio/tauri-plugin").then(mount);
} else {
  mount();
}
