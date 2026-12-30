import assert from 'node:assert/strict';
import { mkdtemp, readFile } from 'node:fs/promises';
import { tmpdir } from 'node:os';
import { join, resolve } from 'node:path';
import { browser, $, expect } from '@wdio/globals';
import { seedEducationalDraft, taskId } from './fixtures.mjs';

async function invoke(command, args = {}) {
  return browser.executeAsync((cmd, input, done) => {
    window.__TAURI_INTERNALS__.invoke(cmd, input).then(
      (value) => done({ value }), (error) => done({ error: String(error) }),
    );
  }, command, args).then((reply) => {
    if (reply.error) throw new Error(`${command}: ${reply.error}`);
    return reply.value;
  });
}

async function openInUi(path) {
  await invoke('desktop_e2e_set_dialog', { path });
  assert.equal(await invoke('plugin:dialog|open', { options: { directory: true, multiple: false } }), path);
  await $('button[aria-label="Open project folder"]').click();
  await browser.waitUntil(() => browser.execute(() => Boolean(document.querySelector('.project-plan-row'))), { timeout: 10_000, timeoutMsg: 'Opened project did not expose its plan navigation.' });
  await $('.project-plan-row').click();
}

describe('Teaching plan in the real Tauri desktop app', () => {
  let projectRoot;

  before(async () => {
    await browser.setTimeout({ script: 15_000 });
    await browser.waitUntil(() => browser.execute(() => Boolean(window.__MX_DESKTOP_E2E__)), {
      timeout: 20_000, timeoutMsg: 'Use the desktop-e2e test build, not the customer binary.',
    });
    const parent = await mkdtemp(join(tmpdir(), 'mx-desktop-'));
    const snapshot = await invoke('create_project', { parentPath: parent, title: 'Desktop regression', inPlace: true });
    projectRoot = snapshot.rootPath;
    const sourcePath = resolve('examples/latex-rag/derivative.tex');
    const inspection = await invoke('inspect_latex_attachment', { sourcePath });
    assert.equal(inspection.valid, true, JSON.stringify(inspection.diagnostics));
    const latex = await invoke('approve_latex_attachment', { sourcePath, expectedChecksum: inspection.checksum });
    await seedEducationalDraft({ ...snapshot.project, rootPath: projectRoot }, latex);
    await openInUi(projectRoot);
  });

  it('requires a visual preset before project-plan approval', async () => {
    await expect($('button=Approve teaching plan')).toBeDisabled();
    await expect($('button*=Light graph paper')).toBeEnabled();
  });

  it('treats old retry diagnostics as history when replacement artifacts are current', async () => {
    await expect($('body')).toHaveText(/Previous attempt diagnostics/);
    await expect($('body')).not.toHaveText(/must be refreshed/);
  });

  it('activates the selected preset and educational package through real native approval', async () => {
    await $('button*=Light graph paper').click();
    await expect($('button=Approve teaching plan')).toBeEnabled();
    await $('button=Approve teaching plan').click();
    await expect($('body')).toHaveText(/Teaching plan active/);

    const saved = JSON.parse(await readFile(join(projectRoot, 'project.json'), 'utf8'));
    assert.equal(saved.activeEducationPackage.taskId, taskId);
    const reference = saved.activeStyleCharter;
    assert.ok(reference?.contentHash);
    const style = JSON.parse(await readFile(join(projectRoot, 'planning/project-style/revisions', reference.artifactId, `${String(reference.revision).padStart(4, '0')}.json`), 'utf8'));
    assert.equal(style.content.visualPreset.id, 'matter-light');
    const bytes = await readFile(join(projectRoot, style.content.visualPreset.backgroundPath));
    assert.ok(bytes.length > 1000, 'The selected background must actually be copied into the project.');
  });

  it('retains the approved plan and preset after reopening from disk', async () => {
    await openInUi(projectRoot);
    await expect($('body')).toHaveText(/Teaching plan active/);
    const task = await invoke('get_scene_task', { taskId });
    assert.equal(task.status, 'completed');
    assert.equal(task.presetSelectionApplied, true);
    assert.equal(task.approvalGates.educational, 'approved');
  });
});
