import assert from 'node:assert/strict';
import { readFileSync } from 'node:fs';
import { test } from 'node:test';
import ts from 'typescript';

const source = readFileSync(new URL('./api.ts', import.meta.url), 'utf8');
const compiled = ts.transpileModule(source, {
  compilerOptions: { module: ts.ModuleKind.CommonJS, target: ts.ScriptTarget.ES2022 },
}).outputText;

function deferred() {
  let resolve;
  const promise = new Promise((done) => { resolve = done; });
  return { promise, resolve };
}

function json(value, status = 200) {
  return new Response(JSON.stringify(value), { status, headers: { 'Content-Type': 'application/json' } });
}

function loadApi(fetch) {
  const module = { exports: {} };
  new Function('require', 'module', 'exports', 'process', 'fetch', compiled)(
    (path) => {
      if (path === './hosted-api') return { HOSTED_API_URL: 'https://ilm-ai-api.onrender.com/api/v1' };
      throw new Error(`Unexpected import: ${path}`);
    }, module, module.exports, process, fetch,
  );
  return module.exports.api;
}

test('a refresh started before logout cannot restore the web access token', async () => {
  const refreshStarted = deferred();
  const refreshResponse = deferred();
  const fetch = (url) => {
    if (url.endsWith('/auth/login')) return Promise.resolve(json({ access_token: 'access-1' }));
    if (url.endsWith('/auth/me')) return Promise.resolve(json({ detail: 'Expired' }, 401));
    if (url.endsWith('/auth/refresh')) {
      refreshStarted.resolve();
      return refreshResponse.promise;
    }
    if (url.endsWith('/auth/logout')) return Promise.resolve(json({ message: 'ok' }));
    throw new Error(`Unexpected request: ${url}`);
  };
  const api = loadApi(fetch);
  await api.login('student@example.com', 'password');
  const pending = api.getCurrentUser();
  await refreshStarted.promise;
  await api.logout();
  refreshResponse.resolve(json({ access_token: 'access-2' }));
  await assert.rejects(pending);
  assert.equal(api.getToken(), null);
});

test('an old refresh failure cannot clear a newer login', async () => {
  const refreshStarted = deferred();
  const refreshResponse = deferred();
  let loginCount = 0;
  const fetch = (url) => {
    if (url.endsWith('/auth/login')) return Promise.resolve(json({ access_token: `access-${++loginCount}` }));
    if (url.endsWith('/auth/me')) return Promise.resolve(json({ detail: 'Expired' }, 401));
    if (url.endsWith('/auth/refresh')) {
      refreshStarted.resolve();
      return refreshResponse.promise;
    }
    throw new Error(`Unexpected request: ${url}`);
  };
  const api = loadApi(fetch);
  await api.login('first@example.com', 'password');
  const pending = api.getCurrentUser();
  await refreshStarted.promise;
  await api.login('second@example.com', 'password');
  refreshResponse.resolve(json({ detail: 'Expired' }, 401));
  await assert.rejects(pending);
  assert.equal(api.getToken(), 'access-2');
});
