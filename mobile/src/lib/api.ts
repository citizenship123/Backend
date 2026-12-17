import * as SecureStore from 'expo-secure-store';
import type { DocumentPickerAsset } from 'expo-document-picker';
import { parseCitations, type Citation } from './citations';

const BASE_URL = process.env.EXPO_PUBLIC_API_URL || 'https://ilm-ai-api.onrender.com/api/v1';
const SESSION_KEY = 'ilmai.mobile.session';

export type Language = 'uz' | 'en' | 'ru';
export type User = { id: number; email: string; full_name: string | null; preferred_language: Language };
export type Session = { access_token: string; refresh_token: string; user: User };
export type Workspace = {
  id: number; name: string; description: string | null; subject: string | null;
  visibility: 'public' | 'private'; my_role: 'owner' | 'admin' | 'member' | null;
  member_count: number; document_count: number; join_code?: string | null;
};
export type PostAttachment = { id: number; title: string | null; original_filename: string; file_type: string; status: string };
export type Post = {
  id: number; body: string; author_name: string; kind: string; parent_id: number | null;
  resolved: boolean; created_at: string; can_manage: boolean;
  // Present on servers with inline AI replies: whether the message asked Ilm AI,
  // which message an AI reply answers, and the file attached to the message.
  asks_ai?: boolean; reply_to_id?: number | null; reply_to_author?: string | null;
  reply_to_excerpt?: string | null; attachment?: PostAttachment | null;
};
// One question to Ilm AI in a group; answer is null while it is being generated.
export type AiExchange = { question: Post; answer: Post | null; topic_id: number | null; topic_name: string | null };
export type Document = {
  id: number; title: string; original_filename: string; status: string; topic: string | null;
  owner_id: number; workspace_name: string | null; total_chunks: number; created_at: string;
};
export type Conversation = { id: number; title: string | null; message_count: number; updated_at: string };
export type Message = { role: 'user' | 'assistant'; content: string; citations?: Citation[] };
export type Quiz = { id: number; title: string; difficulty: string; total_questions: number; topic: string | null };
export type QuizQuestion = { id: number; order_index: number; question_text: string; question_type: string; is_true_false: boolean; option_a?: string | null; option_b?: string | null; option_c?: string | null; option_d?: string | null };
export type QuizDetail = Quiz & { questions: QuizQuestion[] };
export type Plan = { id: number; title: string; total_days: number; completion_percentage: number };
export type PlanDay = { day_number: number; title: string; description: string | null; is_completed: boolean; estimated_minutes: number };
export type Gap = { id: number; topic: string; severity: string; status?: string };

let session: Session | null = null;
let sessionVersion = 0;
let sessionWrite: Promise<void> = Promise.resolve();
let refreshOperation: { version: number; promise: Promise<void> } | null = null;
const listeners = new Set<(value: Session | null) => void>();

function parseSession(value: unknown): Session {
  if (!value || typeof value !== 'object') throw new Error('Invalid session response');
  const candidate = value as Record<string, unknown>;
  const user = candidate.user as Record<string, unknown> | null;
  const accessToken = candidate.access_token;
  const refreshToken = candidate.refresh_token;
  const id = user?.id;
  const email = user?.email;
  const fullName = user?.full_name;
  const language = user?.preferred_language;
  if (typeof accessToken !== 'string' || !accessToken ||
      typeof refreshToken !== 'string' || !refreshToken ||
      !user || typeof user !== 'object' ||
      typeof id !== 'number' || !Number.isInteger(id) || id < 1 ||
      typeof email !== 'string' || !email ||
      (fullName != null && typeof fullName !== 'string') ||
      (language !== 'uz' && language !== 'en' && language !== 'ru')) {
    throw new Error('Invalid session response');
  }
  return {
    access_token: accessToken,
    refresh_token: refreshToken,
    user: {
      id,
      email,
      full_name: fullName ?? null,
      preferred_language: language,
    },
  };
}

function updateSession(value: Session | null): void {
  session = value;
  listeners.forEach((listener) => listener(value));
}

function persistSession(value: Session | null, version: number): Promise<void> {
  const write = sessionWrite.then(async () => {
    if (version !== sessionVersion) return;
    if (value) await SecureStore.setItemAsync(SESSION_KEY, JSON.stringify(value));
    else {
      try {
        await SecureStore.deleteItemAsync(SESSION_KEY);
      } catch (error) {
        // Some device keychains reject deletes while still allowing an overwrite.
        try { await SecureStore.setItemAsync(SESSION_KEY, ''); }
        catch { throw error; }
      }
    }
    if (version === sessionVersion && value) updateSession(value);
  });
  // Keep writes ordered even if a storage operation rejects; callers still receive that error.
  sessionWrite = write.then(() => undefined, () => undefined);
  return write;
}

function changeSession(value: Session | null): Promise<void> {
  const version = ++sessionVersion;
  if (!value) updateSession(null);
  return persistSession(value, version);
}

async function errorMessage(response: Response): Promise<string> {
  const body = await response.json().catch(() => null);
  return typeof body?.detail === 'string' ? body.detail : `Request failed (${response.status})`;
}

async function refresh(): Promise<void> {
  const current = session;
  if (!current) throw new Error('Session expired');
  const version = sessionVersion;
  if (!refreshOperation || refreshOperation.version !== version) {
    const operation = { version, promise: Promise.resolve() as Promise<void> };
    operation.promise = (async () => {
      const response = await fetch(`${BASE_URL}/auth/mobile/refresh`, {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({ refresh_token: current.refresh_token }),
      });
      if (version !== sessionVersion) throw new Error('Session changed');
      if (!response.ok) {
        if (response.status === 400 || response.status === 401) await changeSession(null);
        throw new Error(await errorMessage(response));
      }
      await persistSession(parseSession(await response.json()), version);
    })().finally(() => { if (refreshOperation === operation) refreshOperation = null; });
    refreshOperation = operation;
  }
  return refreshOperation.promise;
}

async function request<T>(path: string, init: RequestInit = {}, authenticated = true): Promise<T> {
  const version = sessionVersion;
  const send = () => fetch(`${BASE_URL}${path}`, {
    ...init,
    headers: {
      ...(init.body instanceof FormData ? {} : { 'Content-Type': 'application/json' }),
      ...(authenticated && session ? { Authorization: `Bearer ${session.access_token}` } : {}),
      ...init.headers,
    },
  });
  let response = await send();
  if (authenticated && version !== sessionVersion) throw new Error('Session changed');
  if (response.status === 401 && authenticated && session) {
    await refresh();
    if (version !== sessionVersion) throw new Error('Session changed');
    response = await send();
    if (response.status === 401) await changeSession(null);
  }
  if (authenticated && version !== sessionVersion && response.status !== 401) throw new Error('Session changed');
  if (!response.ok) throw new Error(await errorMessage(response));
  if (response.status === 204) return undefined as T;
  return response.json() as Promise<T>;
}

// React Native's FormData takes a { uri, name, type } descriptor in place of a Blob.
function fileForm(asset: DocumentPickerAsset): FormData {
  const form = new FormData();
  form.append('file', { uri: asset.uri, name: asset.name, type: asset.mimeType || 'application/octet-stream' } as unknown as Blob);
  return form;
}

export const api = {
  getSession: () => session,
  subscribe(listener: (value: Session | null) => void) {
    listeners.add(listener);
    return () => { listeners.delete(listener); };
  },
  async restore() {
    const version = sessionVersion;
    const saved = await SecureStore.getItemAsync(SESSION_KEY);
    if (!saved || version !== sessionVersion) return;
    try {
      updateSession(parseSession(JSON.parse(saved) as unknown));
    } catch {
      await changeSession(null);
    }
  },
  async login(email: string, password: string) {
    const version = sessionVersion;
    const value = await request<unknown>('/auth/mobile/login', { method: 'POST', body: JSON.stringify({ email, password }) }, false);
    if (version !== sessionVersion) throw new Error('Session changed');
    await changeSession(parseSession(value));
  },
  async register(email: string, password: string, full_name: string) {
    const version = sessionVersion;
    const value = await request<unknown>('/auth/mobile/register', { method: 'POST', body: JSON.stringify({ email, password, full_name }) }, false);
    if (version !== sessionVersion) throw new Error('Session changed');
    await changeSession(parseSession(value));
  },
  async logout(): Promise<{ serverRevoked: boolean }> {
    const previous = session;
    const clear = changeSession(null);
    const revoke = previous ? (async () => {
      try {
        const sendLogout = (accessToken: string) => fetch(`${BASE_URL}/auth/logout`, {
          method: 'POST',
          headers: { Authorization: `Bearer ${accessToken}`, 'Content-Type': 'application/json' },
          body: JSON.stringify({ refresh_token: previous.refresh_token }),
        });
        let response = await sendLogout(previous.access_token);
        if (response.status === 401) {
          const refreshed = await fetch(`${BASE_URL}/auth/mobile/refresh`, {
            method: 'POST', headers: { 'Content-Type': 'application/json' },
            body: JSON.stringify({ refresh_token: previous.refresh_token }),
          });
          if (!refreshed.ok) return false;
          response = await sendLogout(parseSession(await refreshed.json()).access_token);
        }
        return response.ok;
      } catch (error) {
        console.error('Could not revoke server session during sign-out', error);
        return false;
      }
    })() : Promise.resolve(true);
    const [, serverRevoked] = await Promise.all([clear, revoke]);
    return { serverRevoked };
  },
  me: () => request<User>('/auth/me'),
  discover: (search = '', offset = 0) => request<Workspace[]>(`/workspaces/discover?${new URLSearchParams({ search, limit: '30', offset: String(offset) })}`),
  groups: () => request<Workspace[]>('/workspaces'),
  group: (id: number) => request<Workspace>(`/workspaces/${id}`),
  createGroup: (data: { name: string; description?: string; subject?: string; visibility: 'public' | 'private' }) =>
    request<Workspace>('/workspaces', { method: 'POST', body: JSON.stringify(data) }),
  joinPublic: (id: number) => request<Workspace>(`/workspaces/${id}/join`, { method: 'POST' }),
  joinCode: (code: string) => request<Workspace>('/workspaces/join', { method: 'POST', body: JSON.stringify({ code }) }),
  posts: (id: number, parentId?: number, before?: number) => request<Post[]>(`/workspaces/${id}/posts?${new URLSearchParams({ ...(parentId ? { parent_id: String(parentId) } : {}), ...(before ? { before: String(before) } : {}) })}`),
  groupDocuments: (id: number) => request<Document[]>(`/workspaces/${id}/documents`),
  post: (id: number, body: string, parentId?: number, replyToId?: number) => request<Post>(`/workspaces/${id}/posts`, {
    method: 'POST', body: JSON.stringify({ body, kind: parentId ? 'update' : 'topic', ...(parentId ? { parent_id: parentId } : {}), ...(replyToId ? { reply_to_id: replyToId } : {}) }),
  }),
  aiChat: (id: number, before?: number) => request<AiExchange[]>(`/workspaces/${id}/ai-chat?${new URLSearchParams(before ? { before: String(before) } : {})}`),
  askAi: (id: number, body: string) => request<Post>(`/workspaces/${id}/posts`, { method: 'POST', body: JSON.stringify({ body, kind: 'update', ask_ai: true }) }),
  postFile: (id: number, miniGroupId: number, asset: DocumentPickerAsset, body?: string, replyToId?: number) => {
    const form = fileForm(asset);
    if (body) form.append('body', body);
    if (replyToId) form.append('reply_to_id', String(replyToId));
    return request<Post>(`/workspaces/${id}/posts/${miniGroupId}/files`, { method: 'POST', body: form });
  },
  uploadToGroup: (id: number, asset: DocumentPickerAsset) => request<Document>(`/workspaces/${id}/documents/upload`, { method: 'POST', body: fileForm(asset) }),
  updateGroup: (id: number, data: { name?: string; subject?: string; description?: string }) =>
    request<Workspace>(`/workspaces/${id}`, { method: 'PATCH', body: JSON.stringify(data) }),
  leaveGroup: (id: number) => request<void>(`/workspaces/${id}/leave`, { method: 'POST' }),
  documents: (offset = 0) => request<Document[]>(`/documents?limit=30&offset=${offset}`),
  upload: (asset: DocumentPickerAsset) => request<Document>('/documents/upload', { method: 'POST', body: fileForm(asset) }),
  conversations: () => request<Conversation[]>('/chat/conversations?limit=30'),
  conversation: async (id: number) => {
    const response = await request<{ messages: (Message & { retrieved_chunks?: unknown; sources?: unknown })[] }>(`/chat/conversations/${id}`);
    return { messages: response.messages.map((message) => ({
      role: message.role, content: message.content,
      citations: parseCitations(message.retrieved_chunks ?? message.sources),
    })) };
  },
  chat: (query: string, language: Language, conversationId?: number) => request<{ answer: string; conversation_id: number; citations: unknown[] }>('/chat', {
    method: 'POST', body: JSON.stringify({ query, language, ...(conversationId ? { conversation_id: conversationId } : {}) }),
  }),
  quizzes: async () => (await request<{ quizzes: Quiz[] }>('/quizzes?page_size=30')).quizzes,
  quiz: (id: number) => request<QuizDetail>(`/quizzes/${id}`),
  startQuiz: (id: number) => request<{ id: number }>(`/quizzes/${id}/attempts`, { method: 'POST' }),
  answerQuiz: (attemptId: number, questionId: number, answer: string) => request<{ is_correct: boolean; correct_answer: string | null; explanation: string | null; attempt_completed: boolean }>(`/quizzes/attempts/${attemptId}/answers`, { method: 'POST', body: JSON.stringify({ question_id: questionId, answer }) }),
  generateQuiz: (documentIds: number[], language: Language) => request<Quiz>('/quizzes/generate', { method: 'POST', body: JSON.stringify({ document_ids: documentIds, num_questions: 5, difficulty: 'medium', language }) }),
  plans: () => request<Plan[]>('/learning/plans?active_only=false'),
  planDays: (id: number) => request<PlanDay[]>(`/learning/plans/${id}/days`),
  completeDay: (id: number, day: number) => request<PlanDay>(`/learning/plans/${id}/days/${day}/complete`, { method: 'POST' }),
  generatePlan: (documentIds: number[]) => request<{ plan: Plan }>('/learning/plans/generate', { method: 'POST', body: JSON.stringify({ document_ids: documentIds, total_days: 7, hours_per_day: 1 }) }),
  gaps: () => request<Gap[]>('/learning/knowledge-gaps?unresolved_only=true'),
};
