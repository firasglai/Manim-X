# Phase 5 Codex CLI setup

Authentication and upgrades are manual user actions. Educational Video Studio never opens login, accepts an API key or stores credentials.

## Verify the CLI

```powershell
codex --version
codex login status
```

Phase 5 requires Codex CLI 0.144.4 or newer and below 1.0.0. Codex CLI 0.146.0 is verified locally with the cached ChatGPT session.

Update the Codex desktop app to the latest release and reopen the terminal. If you use the standalone npm CLI instead:

```powershell
npm install -g @openai/codex@latest
Get-Command codex -All
codex --version
```

If PowerShell still prints 0.141.0 after npm installs a newer version, the desktop executable is earlier on PATH. The application doctor now evaluates all Windows candidates and selects the newest compatible CLI automatically. For a manual terminal run, place the npm/NVM directory first for that session or set `EVS_CODEX_BIN` to the updated native executable.

## Login only when needed

```powershell
codex login status

# Only when not authenticated:
codex login

# If the browser callback does not work:
codex login --device-auth

codex login status
```

## Verify model access

```powershell
codex exec `
  --ignore-user-config `
  --ignore-rules `
  --disable plugins `
  --disable apps `
  --config 'mcp_servers={}' `
  --ephemeral `
  --skip-git-repo-check `
  --model gpt-5.6-sol `
  --config 'model_reasoning_effort="medium"' `
  --sandbox read-only `
  "Reply with exactly: EVS_SOL_READY"
```

Do not use the sandbox-bypass option. New scene chats default to `gpt-5.6-sol` with `medium` effort; the UI may select only the application-owned Sol/Terra and low/medium/high allowlists recorded in Decision 0010. When this command prints `EVS_SOL_READY`, reopen Settings and choose **Check Codex**, then run the two smoke cases:

```powershell
$env:EVS_RUN_SOL_EVAL = "1"
$env:PYTHONPATH = "renderer"
python -m renderer_agent.planning.evals --tier smoke --output evals\results
```

References: [Codex manual](https://developers.openai.com/codex/codex-manual.md), [Codex releases](https://github.com/openai/codex/releases).
