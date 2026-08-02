import React from "react";
import ReactDOM from "react-dom/client";
import { loader } from "@monaco-editor/react";
import * as monaco from "monaco-editor/editor/editor.api";
import "monaco-editor/basic-languages/monaco.contribution.js";
import EditorWorker from "monaco-editor/editor/editor.worker?worker";
import App from "./App";

const monacoGlobal = globalThis as typeof globalThis & {
  MonacoEnvironment: { getWorker: () => Worker };
};
monacoGlobal.MonacoEnvironment = { getWorker: () => new EditorWorker() };
loader.config({ monaco });

ReactDOM.createRoot(document.getElementById("root") as HTMLElement).render(
  <React.StrictMode><App /></React.StrictMode>,
);
