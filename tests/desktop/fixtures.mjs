import { createHash } from 'node:crypto';
import { mkdir, readFile, writeFile } from 'node:fs/promises';
import { resolve, join } from 'node:path';
import { browser } from '@wdio/globals';

const canonical = (value) => JSON.stringify(value, (_, item) => item && typeof item === 'object' && !Array.isArray(item)
  ? Object.fromEntries(Object.entries(item).sort(([a], [b]) => a < b ? -1 : a > b ? 1 : 0)) : item);
const hash = (value) => createHash('sha256').update(canonical(value)).digest('hex');

export async function invoke(command, args = {}) {
  return browser.executeAsync((cmd, input, done) => {
    window.__TAURI_INTERNALS__.invoke(cmd, input).then(
      (value) => done({ value }), (error) => done({ error: String(error) }),
    );
  }, command, args).then((reply) => {
    if (reply.error) throw new Error(`${command}: ${reply.error}`);
    return reply.value;
  });
}

/** A project file as the app wrote it before chapters existed. */
export async function createOlderProject(parent, title) {
  const created = await invoke('create_project', { parentPath: parent, title, inPlace: true });
  const file = join(created.rootPath, 'project.json');
  const { chapters, ...older } = JSON.parse(await readFile(file, 'utf8'));
  if (chapters?.length !== 0) throw new Error('A new project should start with empty chapter storage.');
  await writeFile(file, JSON.stringify({ ...older, schemaVersion: 2 }, null, 2));
  return invoke('open_project', { projectPath: created.rootPath });
}

/** Store one reader result as the host does. The host still checks its hash, schema and source. */
export async function seedReview(rootPath, id, content) {
  const review = { ...content, contentHash: hash(content) };
  const directory = join(rootPath, '.cache', 'chapters');
  await mkdir(directory, { recursive: true });
  await writeFile(join(directory, `${id}.json`), JSON.stringify(review));
  return review;
}

export const taskId = 'task_desktop_regression';

// Fixed model output, not a fixture host: native commands still validate/approve it.
export async function seedEducationalDraft(project, approvedLatex) {
  const kinds = ['intent-brief', 'source-pack', 'knowledge-map', 'curriculum', 'math-dossier'];
  const artifacts = {};
  const createdAt = '2026-12-15T00:00:00Z';
  for (const [index, kind] of kinds.entries()) {
    const path = resolve(`examples/typed-planning/valid-chain/0${index + 1}-${kind === 'intent-brief' ? 'intent-brief' : kind}.json`);
    const fixture = JSON.parse(await readFile(path, 'utf8'));
    const content = JSON.parse(JSON.stringify(fixture.content).replaceAll('SRC_NOTES', approvedLatex.citationId));
    if (kind === 'source-pack') content.entries = [
      { sourceId: 'source_prompt', revision: 1, kind: 'user-prompt', title: 'Lesson request', citationId: 'SRC_PROMPT', approvedForUse: true, text: 'Explain derivatives visually.' },
      { sourceId: approvedLatex.sourceId, revision: 1, kind: 'local-file', title: approvedLatex.title, citationId: approvedLatex.citationId, approvedForUse: true, projectRelativePath: approvedLatex.storedRelativePath, checksum: approvedLatex.checksum },
    ];
    const artifact = {
      ...fixture, schemaVersion: 3, scope: 'task', taskId, projectId: project.id,
      artifactId: `artifact_desktop_${kind.replaceAll('-', '_')}`, revision: 1, status: 'needs_review',
      createdAt, content, contentHash: hash(content), producer: { kind: 'human' },
      upstreamArtifacts: Object.values(artifacts).map(({ artifactId, revision, contentHash }) => ({ artifactId, revision, contentHash })),
      sourceReferences: [],
    };
    artifacts[kind] = artifact;
  }
  const task = {
    schemaVersion: 4, taskId, runId: taskId, projectId: project.id, operation: 'create',
    workflowMode: 'project-education', styleMode: 'bootstrap', prompt: 'Explain derivatives visually.',
    durationSeconds: 30, targetSceneId: 'scene_desktop_reserved', status: 'waitingEducationalApproval',
    createdAt, updatedAt: createdAt, planMode: false, outputLanguage: 'French',
    presetSelectionRequired: true, sourceRefs: [approvedLatex], repairAttempts: 0,
    approvalGates: { educational: 'pending', production: 'pending' }, artifacts,
    diagnostics: [
      { code: 'ARTIFACT_CHAIN_INVALID', message: 'Historical rejected attempt; replacement artifacts are current.', createdAt },
      { code: 'STALE_DEPENDENCY_CHAIN', message: 'Historical retry from intent-brief.', createdAt },
    ],
  };
  const directory = join(project.rootPath, 'planning', 'tasks', taskId);
  await mkdir(directory, { recursive: true });
  await writeFile(join(directory, 'task.json'), JSON.stringify(task, null, 2));
  await writeFile(join(project.rootPath, 'planning', 'tasks', 'latest.json'), JSON.stringify({ taskId }));
  for (const artifact of Object.values(artifacts)) {
    const revisions = join(directory, 'revisions', artifact.artifactType, artifact.artifactId);
    await mkdir(revisions, { recursive: true });
    await writeFile(join(revisions, '0001.json'), JSON.stringify(artifact, null, 2));
  }
  return task;
}
