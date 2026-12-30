import assert from 'node:assert/strict';
import { randomBytes } from 'node:crypto';
import { mkdtemp, readdir, readFile, writeFile } from 'node:fs/promises';
import { tmpdir } from 'node:os';
import { join, resolve } from 'node:path';
import { browser, $, $$, expect } from '@wdio/globals';
import { createOlderProject, invoke, seedReview } from './fixtures.mjs';

// The local agent does not start in this build. The reader output is the repository's real recorded
// output; opening, upgrading, confirming, editing and reopening all run in the real host and window.
describe('Chapters and lessons in the real Tauri desktop app', () => {
  let root;
  let parent;
  let reader;
  let older;

  const saved = async () => JSON.parse(await readFile(join(root, 'project.json'), 'utf8'));
  const openInUi = async () => {
    await invoke('desktop_e2e_set_dialog', { path: root });
    await $('button[aria-label="Open project folder"]').click();
  };
  const menu = async (title, action) => {
    await $(`button[aria-label="More actions for ${title}"]`).click();
    await $(`//*[@role="menuitem"][contains(., "${action}")]`).click();
  };
  const lessonRows = async () => {
    const names = [];
    for (const row of await $$('button[aria-label^="Lesson "]')) names.push((await row.getAttribute('aria-label')).slice(7));
    return names;
  };
  const approve = async (name, tex) => {
    const sourcePath = join(parent, name);
    await writeFile(sourcePath, tex);
    const inspection = await invoke('inspect_latex_attachment', { sourcePath });
    return invoke('approve_latex_attachment', { sourcePath, expectedChecksum: inspection.checksum });
  };

  before(async () => {
    await browser.setTimeout({ script: 15_000 });
    await browser.waitUntil(() => browser.execute(() => Boolean(window.__MX_DESKTOP_E2E__)), {
      timeout: 20_000, timeoutMsg: 'Use the desktop-e2e test build, not the customer binary.',
    });
    reader = JSON.parse(await readFile(resolve('renderer/tests/fixtures/chapter_sources.json'), 'utf8'));
    parent = await mkdtemp(join(tmpdir(), 'mx-desktop-'));
    root = (await createOlderProject(parent, 'Ancien projet')).rootPath;
    await invoke('create_scene', { title: 'Scène gardée' });
    older = await readFile(join(root, 'project.json'));
    await openInUi();
  });

  it('opens an older project unchanged and upgrades it only after confirmation', async () => {
    const upgrade = $('//button[contains(., "Upgrade to chapters")]');
    await upgrade.waitForExist();
    assert.deepEqual(await readFile(join(root, 'project.json')), older);
    await upgrade.click();
    await $('button=Cancel').click();
    assert.deepEqual(await readFile(join(root, 'project.json')), older);
    await upgrade.click();
    await $('button=Upgrade project').click();
    // The debug build prepares its schema validator on first use, which can take seconds on a busy machine.
    await $('//button[contains(., "Add chapter")]').waitForExist({ timeout: 40_000 });

    const project = await saved();
    assert.equal(project.schemaVersion, 3);
    assert.deepEqual(project.chapters[0].lessons[0].sceneOrder, JSON.parse(older).sceneOrder);
    const [backup] = await readdir(join(root, 'planning/upgrades'));
    assert.deepEqual(await readFile(join(root, 'planning/upgrades', backup)), older);
  });

  it('confirms a reviewed chapter and shows its lessons', async () => {
    const source = await approve('chapitre.tex', reader.base.tex);
    const draftId = `draft_${randomBytes(16).toString('hex')}`;
    const index = reader.base.index;
    const draft = await seedReview(root, draftId, {
      schemaVersion: 1, draftId, projectId: (await saved()).id, source, partialCoverage: false, index,
      createdAt: '2026-12-30T00:00:00Z',
    });
    await invoke('confirm_chapter', { request: {
      draftId, contentHash: draft.contentHash, title: 'Énergie',
      lessons: index.sections.map(({ sectionId, title }) => ({ sectionId, title })), acceptPartialCoverage: false,
    } });
    await openInUi();
    const chapter = $('button[aria-label="Chapter Énergie"]');
    await chapter.waitForExist();
    if (await chapter.getAttribute('aria-expanded') === 'false') await chapter.click();
    await browser.waitUntil(async () => (await lessonRows()).includes('Puissance'));
    assert.deepEqual((await saved()).chapters[1].lessons.map((lesson) => lesson.sceneOrder.length), [0, 0, 0, 0, 0, 0]);
  });

  it('renames, moves and removes a lesson from its menu', async () => {
    await menu('lesson Vitesse', 'Rename lesson');
    const input = $('[role="dialog"] input');
    await input.setValue('Vitesse moyenne');
    await $('button=Rename').click();
    await $('button[aria-label="Lesson Vitesse moyenne"]').waitForExist();

    const chapterItems = async () => (await saved()).chapters[1].items.map((item) => item.id);
    const [first, second] = await chapterItems();
    await menu('lesson Vitesse moyenne', 'Move down');
    await browser.waitUntil(async () => (await chapterItems())[1] === first);
    assert.equal((await chapterItems())[0], second);

    await menu('lesson Bilan', 'Delete lesson');
    await $('[role="dialog"]').$('button=Delete lesson').click();
    await $('button[aria-label="Lesson Bilan"]').waitForExist({ reverse: true });
    assert.equal((await chapterItems()).length, 5);
  });

  it('keeps the course, the older scene and the lesson order after reopening', async () => {
    const project = await saved();
    await openInUi();
    await $('button[aria-label="Chapter Énergie"]').waitForExist();
    assert.deepEqual((await saved()).chapters, project.chapters);
    const scene = project.scenes.find((item) => item.title === 'Scène gardée');
    assert.ok((await invoke('read_scene_code', { sceneId: scene.id })).length > 0);
    await expect($('button[aria-label="Lesson Vitesse moyenne"]')).toBeExisting();
  });

  it('shows the approved lesson structure and leaves the project alone on cancel', async () => {
    const bytes = await readFile(join(root, 'project.json'));
    await menu('chapter Énergie', 'Review chapter plan');
    await expect($('[role="dialog"]')).toHaveText(/Puissance/);
    await $('[role="dialog"]').$('button=Close').click();
    await menu('chapter Énergie', 'Update source');
    await $('[role="dialog"]').$('button=Cancel').click();
    assert.deepEqual(await readFile(join(root, 'project.json')), bytes);
  });
});
