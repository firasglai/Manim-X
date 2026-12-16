import { spawnSync } from 'node:child_process';
import { existsSync } from 'node:fs';
import { homedir, tmpdir } from 'node:os';
import { resolve, join } from 'node:path';

const argv = process.argv.slice(2);
const option = (name) => argv.includes(name) ? argv[argv.indexOf(name) + 1] : undefined;
const python = option('--python') ?? process.env.MX_TEST_PYTHON ?? (existsSync('.venv')
  ? resolve('.venv', process.platform === 'win32' ? 'Scripts/python.exe' : 'bin/python') : 'python');
const gx = option('--gx-python') ?? process.env.MX_GX_PYTHON ?? join(homedir(), '.mx/runtime/envs/manimgx', process.platform === 'win32' ? 'Scripts/python.exe' : 'bin/python');
if (!existsSync(gx)) throw new Error('Provision ManimGX first, or set MX_GX_PYTHON / --gx-python. No passing skip is allowed.');
const result = spawnSync(python, ['-m', 'pytest', 'renderer/tests/test_manimgx_visual_acceptance.py', '-m', 'manimgx_render', '-q', '-p', 'no:cacheprovider', '--basetemp', join(tmpdir(), `mx-gx-${process.pid}`)], {
  stdio: 'inherit', env: { ...process.env, PYTHONPATH: resolve('renderer'), MX_RUN_GX_ACCEPTANCE: '1', MX_GX_PYTHON: gx },
});
if (result.error) throw result.error;
process.exit(result.status ?? 1);
