# Agent instructions

`docs/prd.md` is the canonical product specification for this repository.

For every implementation increment:

1. Read the relevant PRD sections before planning or editing.
2. State the PRD, FR, RE, EX, or NFR identifiers affected by the change.
3. Keep the change within the selected increment; do not silently pull later milestones into the current scope.
4. Preserve the architecture boundary: React ? approved Tauri commands ? local Python agent ? isolated Manim subprocess.
5. Update `docs/implementation-ledger.md` with status and verification evidence.
6. If implementation must diverge from the PRD, add a short decision record under `docs/decisions/` and reference it from the ledger.

Never expose unrestricted shell or filesystem access to the frontend. Never execute scene code inside the persistent Python agent. Never add cloud, authentication, billing, collaboration, or AI work unless the active increment explicitly includes it.
