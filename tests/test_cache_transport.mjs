import assert from 'node:assert/strict';
import {mkdtempSync, rmSync} from 'node:fs';
import {tmpdir} from 'node:os';
import {join} from 'node:path';
import {test} from 'node:test';
import {operate as bundledOperate} from '../dist/cache/index.mjs';
import {operate} from '../scripts/cache_transport.mjs';

test('bundled toolkit can traverse a cache directory without contacting GitHub', async t => {
  const directory = mkdtempSync(join(tmpdir(), 'bench-cache-'));
  t.after(() => rmSync(directory, {recursive: true, force: true}));
  // An unmatched pattern exercises the real glob implementation and stops before upload.
  const env = process.env;
  t.after(() => { process.env = env; });
  process.env = {PATH: env.PATH};
  await assert.rejects(bundledOperate({
    operation: 'save', paths: [join(directory, 'missing-*')], key: 'test'
  }), /Path Validation Error/);
});

test('distinguishes exact, fallback and missing entries', async () => {
  for (const [matched, expected] of [['key', 'exact'], ['older', 'fallback'], [undefined, 'miss']]) {
    const result = await operate({operation: 'restore', paths: ['target'], key: 'key', restore_keys: ['prefix']}, {
      restoreCache: async (paths, key, prefixes) => {
        assert.deepEqual(paths, ['target']);
        assert.equal(key, 'key');
        assert.deepEqual(prefixes, ['prefix']);
        return matched;
      }
    });
    assert.equal(result.status, expected);
  }
});

test('reports a declined save without claiming success', async () => {
  assert.deepEqual(await operate({operation: 'save', paths: [], key: 'key'}, {
    saveCache: async () => -1
  }), {status: 'not-saved'});
});
