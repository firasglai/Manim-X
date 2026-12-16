// Compiled only with the explicit desktop-e2e feature. Project commands stay real.
// These UI preconditions avoid installing a runtime, using a customer licence,
// contacting a provider or launching a model during deterministic desktop tests.
(() => {
  if (window !== window.top) return;
  const fixtures = { prerequisites: "fixture", projectCommands: "real-native" };
  Object.defineProperty(window, "__MX_DESKTOP_E2E__", { value: fixtures });
})();
