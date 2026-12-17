import assert from 'node:assert/strict';
import { readFileSync } from 'node:fs';
import { test } from 'node:test';
import ts from 'typescript';

const source = readFileSync(new URL('./api.ts', import.meta.url), 'utf8');
const compiled = ts.transpileModule(source, {
  compilerOptions: { module: ts.ModuleKind.CommonJS, target: ts.ScriptTarget.ES2022 },
}).outputText;

const initialSession = {
  access_token: 'access-1', refresh_token: 'refresh-1',
  user: { id: 1, email: 'student@example.com', full_name: null, preferred_language: 'uz' },
};
const rotatedSession = { ...initialSession, access_token: 'access-2', refresh_token: 'refresh-2' };

function deferred() {
  let resolve;
  const promise = new Promise((done) => { resolve = done; });
  return { promise, resolve };
}

function json(value, status = 200) {
  return new Response(JSON.stringify(value), { status, headers: { 'Content-Type': 'application/json' } });
}

function loadApi(storage, fetch, onSet = async () => {}, onDelete = async () => {}) {
  const secureStore = {
    async getItemAsync(key) { return storage.get(key) ?? null; },
    async setItemAsync(key, value) { await onSet(value); storage.set(key, value); },
    async deleteItemAsync(key) { await onDelete(); storage.delete(key); },
  };
  const module = { exports: {} };
  const requireMock = (name) => {
    if (name === 'expo-secure-store') return secureStore;
    if (name === './citations') return { parseCitations: () => [] };
    throw new Error(`Unexpected import: ${name}`);
  };
  new Function('require', 'module', 'exports', 'process', 'fetch', compiled)(
    requireMock, module, module.exports, process, fetch,
  );
  return module.exports.api;
}

test('refresh response after logout cannot restore a session', async () => {
  const storage = new Map();
  const refreshStarted = deferred();
  const refreshResponse = deferred();
  const fetch = (url) => {
    if (url.endsWith('/auth/mobile/login')) return Promise.resolve(json(initialSession));
    if (url.endsWith('/auth/me')) return Promise.resolve(json({ detail: 'Expired' }, 401));
    if (url.endsWith('/auth/mobile/refresh')) {
      refreshStarted.resolve();
      return refreshResponse.promise;
    }
    if (url.endsWith('/auth/logout')) return Promise.resolve(json({ message: 'ok' }));
    throw new Error(`Unexpected request: ${url}`);
  };
  const api = loadApi(storage, fetch);
  await api.login('student@example.com', 'password');
  const pending = api.me();
  await refreshStarted.promise;
  assert.deepEqual(await api.logout(), { serverRevoked: true });
  refreshResponse.resolve(json(rotatedSession));
  await assert.rejects(pending, /Session changed/);
  assert.equal(api.getSession(), null);
  assert.equal(storage.size, 0);
  const restarted = loadApi(storage, fetch);
  await restarted.restore();
  assert.equal(restarted.getSession(), null);
});

test('a refresh storage write already in progress is deleted after logout', async () => {
  const storage = new Map();
  const refreshWriteStarted = deferred();
  const finishRefreshWrite = deferred();
  const fetch = (url) => {
    if (url.endsWith('/auth/mobile/login')) return Promise.resolve(json(initialSession));
    if (url.endsWith('/auth/me')) return Promise.resolve(json({ detail: 'Expired' }, 401));
    if (url.endsWith('/auth/mobile/refresh')) return Promise.resolve(json(rotatedSession));
    if (url.endsWith('/auth/logout')) return Promise.resolve(json({ message: 'ok' }));
    throw new Error(`Unexpected request: ${url}`);
  };
  const api = loadApi(storage, fetch, async (value) => {
    if (JSON.parse(value).refresh_token === 'refresh-2') {
      refreshWriteStarted.resolve();
      await finishRefreshWrite.promise;
    }
  });
  await api.login('student@example.com', 'password');
  const pending = api.me();
  await refreshWriteStarted.promise;
  const logout = api.logout();
  finishRefreshWrite.resolve();
  await logout;
  await assert.rejects(pending, /Session changed/);
  assert.equal(api.getSession(), null);
  assert.equal(storage.size, 0);
  const restarted = loadApi(storage, fetch);
  await restarted.restore();
  assert.equal(restarted.getSession(), null);
});

test('failed keychain delete overwrites the persisted token before restart', async () => {
  const storage = new Map();
  const fetch = (url) => {
    if (url.endsWith('/auth/mobile/login')) return Promise.resolve(json(initialSession));
    if (url.endsWith('/auth/logout')) return Promise.resolve(json({ message: 'ok' }));
    throw new Error(`Unexpected request: ${url}`);
  };
  const api = loadApi(storage, fetch, async () => {}, async () => { throw new Error('Delete failed'); });
  await api.login('student@example.com', 'password');
  await api.logout();
  assert.equal(api.getSession(), null);
  assert.equal(storage.get('ilmai.mobile.session'), '');
  const restarted = loadApi(storage, fetch);
  await restarted.restore();
  assert.equal(restarted.getSession(), null);
});

test('logout with an expired access token refreshes once to revoke server sessions', async () => {
  const storage = new Map();
  const logoutTokens = [];
  const fetch = (url, init) => {
    if (url.endsWith('/auth/mobile/login')) return Promise.resolve(json(initialSession));
    if (url.endsWith('/auth/mobile/refresh')) return Promise.resolve(json(rotatedSession));
    if (url.endsWith('/auth/logout')) {
      logoutTokens.push(init.headers.Authorization);
      assert.deepEqual(JSON.parse(init.body), { refresh_token: 'refresh-1' });
      return Promise.resolve(logoutTokens.length === 1
        ? json({ detail: 'Expired' }, 401) : json({ message: 'ok' }));
    }
    throw new Error(`Unexpected request: ${url}`);
  };
  const api = loadApi(storage, fetch);
  await api.login('student@example.com', 'password');
  assert.deepEqual(await api.logout(), { serverRevoked: true });
  assert.deepEqual(logoutTokens, ['Bearer access-1', 'Bearer access-2']);
  assert.equal(api.getSession(), null);
  assert.equal(storage.size, 0);
});

test('failed refresh still signs out locally and reports unconfirmed server revocation', async () => {
  const storage = new Map();
  const fetch = (url) => {
    if (url.endsWith('/auth/mobile/login')) return Promise.resolve(json(initialSession));
    if (url.endsWith('/auth/logout')) return Promise.resolve(json({ detail: 'Expired' }, 401));
    if (url.endsWith('/auth/mobile/refresh')) return Promise.resolve(json({ detail: 'Unavailable' }, 503));
    throw new Error(`Unexpected request: ${url}`);
  };
  const api = loadApi(storage, fetch);
  await api.login('student@example.com', 'password');
  assert.deepEqual(await api.logout(), { serverRevoked: false });
  assert.equal(api.getSession(), null);
  assert.equal(storage.size, 0);
});
