import { HOSTED_API_URL } from './hosted-api';

// Use the build-time env var when present. Otherwise fall back by host so a
// deployed build still reaches the hosted API even if NEXT_PUBLIC_API_URL was
// never set on the platform — only local dev falls back to localhost.
const FALLBACK_API =
  typeof window !== 'undefined' &&
  !/^(localhost|127\.0\.0\.1)$/.test(window.location.hostname)
    ? HOSTED_API_URL
    : 'http://localhost:8000/api/v1';

const API_URL = process.env.NEXT_PUBLIC_API_URL || FALLBACK_API;

export interface User {
  id: number;
  uuid: string;
  email: string;
  full_name?: string;
  is_active: boolean;
  is_verified: boolean;
  role: string;
  preferred_language: string;
  /** False for Google-only accounts, which have no password to change. */
  has_password: boolean;
}

export interface AuthResponse {
  access_token: string;
  token_type: string;
  user: User;
}

export interface QuizQuestion {
  id: number;
  quiz_id: number;
  question_text: string;
  question_type: 'mcq' | 'true_false' | 'short_answer' | 'fill_blank';
  option_a?: string | null;
  option_b?: string | null;
  option_c?: string | null;
  option_d?: string | null;
  is_true_false: boolean;
  source_chunk_id?: number | null;
  source_page?: number | null;
  difficulty: string;
  points: number;
  order_index: number;
  created_at: string;
}

export interface Quiz {
  id: number;
  title: string;
  description?: string | null;
  difficulty: string;
  time_limit_minutes?: number | null;
  passing_score: number;
  document_ids?: string | null;
  total_questions: number;
  language: string;
  topic?: string | null;
  created_at: string;
  updated_at: string;
  average_score?: number | null;
  questions?: QuizQuestion[];
}

export type PostKind = 'topic' | 'question' | 'project' | 'update';

export interface WorkspacePost {
  id: number;
  author_name: string;
  kind: PostKind | 'ai' | 'ai_error';
  body: string;
  parent_id: number | null;
  resolved: boolean;
  created_at: string;
  can_manage: boolean;
  /** True when this message was sent to Ilm AI. */
  asks_ai: boolean;
  /** The message this one replies to (or, on an AI reply, the question it answers), with enough to quote it. */
  reply_to_id: number | null;
  reply_to_author: string | null;
  reply_to_excerpt: string | null;
  /** The file attached to the message, while it is still shared in the group. */
  attachment: PostAttachment | null;
}

export interface PostAttachment {
  id: number;
  title: string | null;
  original_filename: string;
  file_type: string;
  status: string;
}

/** One question to Ilm AI and its answer, as shown in the group's AI panel. */
export interface WorkspaceAiExchange {
  question: WorkspacePost;
  /** null while the answer is still being generated. */
  answer: WorkspacePost | null;
  /** The mini-group it was asked in; null when asked from the AI panel. */
  topic_id: number | null;
  topic_name: string | null;
}

export type WorkspaceRole = 'owner' | 'admin' | 'member';
export type WorkspaceVisibility = 'private' | 'public';

export interface Workspace {
  id: number;
  uuid: string;
  name: string;
  description?: string | null;
  subject?: string | null;
  visibility: WorkspaceVisibility;
  created_at: string;
  member_count: number;
  document_count: number;
  /** null when browsing Discover and not yet a member */
  my_role?: WorkspaceRole | null;
  /** only sent to members who can manage the workspace */
  join_code?: string | null;
  join_code_enabled?: boolean | null;
}

export interface WorkspaceMember {
  user_id: number;
  full_name?: string | null;
  email?: string | null;
  avatar_url?: string | null;
  role: WorkspaceRole;
  joined_at: string;
}

export interface WorkspaceDetail extends Workspace {
  members: WorkspaceMember[];
}

export interface SharedDocument {
  id: number;
  title?: string | null;
  original_filename: string;
  file_type: string;
  status: string;
  topic?: string | null;
  created_at: string;
  shared_by_id: number;
  shared_by_name?: string | null;
  is_mine: boolean;
}

export interface ScoreTrendPoint {
  date: string;
  average_score: number;
  attempts: number;
}

export interface ProfileStats {
  email: string;
  full_name?: string | null;
  member_since?: string | null;
  sessions_completed: number;
  average_score?: number | null;
  best_score?: number | null;
  pass_rate?: number | null;
  topics_covered: string[];
  documents_count: number;
  conversations_count: number;
  active_plans: number;
  score_trend: ScoreTrendPoint[];
  knowledge_gaps_open: number;
  knowledge_gaps_resolved: number;
  active_goal?: {
    id: number;
    title: string;
    description?: string | null;
    target_date?: string | null;
    days_remaining?: number | null;
    progress_percentage: number;
  } | null;
  current_streak?: number | null;
  best_streak?: number | null;
}

export interface LearningGoal {
  id: number;
  title: string;
  description?: string | null;
  target_date?: string | null;
  is_active: boolean;
  progress_percentage: number;
  created_at: string;
}

/** The fields of a document that listing screens rely on. */
export interface DocumentSummary {
  id: number;
  title: string;
  original_filename: string;
  status: string;
}

export interface LearningPlanDetail {
  id: number;
  title: string;
  description: string | null;
  total_days: number;
  hours_per_day: number;
  completion_percentage: number;
  ai_model: string | null;
  is_active: boolean;
}

/** A plan as shown in the plans list, with its schedule position. */
export interface LearningPlanSummary extends LearningPlanDetail {
  start_date: string | null;
  current_day: number | null;
}

export interface LearningPlanDay {
  id: number;
  day_number: number;
  title: string;
  scheduled_date: string | null;
  estimated_minutes: number;
  is_completed: boolean;
  activities: Array<{ type: string; duration: number; description: string }> | null;
  document_sections: unknown;
}

export interface ChatCitation {
  index: number;
  document_id: number;
  document_title: string;
  page_number?: number;
  section_title?: string | null;
  content: string;
}

export interface UploadedDocument {
  id: number;
  title: string | null;
  original_filename: string;
  total_chunks: number;
  status: string;
}

function isRecord(value: unknown): value is Record<string, unknown> {
  return typeof value === 'object' && value !== null && !Array.isArray(value);
}

function parseLearningPlan(value: unknown): LearningPlanDetail {
  if (!isRecord(value) || typeof value.id !== 'number' || typeof value.title !== 'string' ||
      typeof value.total_days !== 'number' || typeof value.hours_per_day !== 'number' ||
      typeof value.completion_percentage !== 'number' || typeof value.is_active !== 'boolean') {
    throw new Error('Invalid learning plan response');
  }
  return {
    id: value.id,
    title: value.title,
    description: typeof value.description === 'string' ? value.description : null,
    total_days: value.total_days,
    hours_per_day: value.hours_per_day,
    completion_percentage: value.completion_percentage,
    ai_model: typeof value.ai_model === 'string' ? value.ai_model : null,
    is_active: value.is_active,
  };
}

function parseLearningPlanSummaries(value: unknown): LearningPlanSummary[] {
  if (!Array.isArray(value)) throw new Error('Invalid learning plans response');
  return value.map((item: unknown) => ({
    ...parseLearningPlan(item),
    start_date: isRecord(item) && typeof item.start_date === 'string' ? item.start_date : null,
    current_day: isRecord(item) && typeof item.current_day === 'number' ? item.current_day : null,
  }));
}

function parseLearningPlanDays(value: unknown): LearningPlanDay[] {
  if (!Array.isArray(value)) throw new Error('Invalid learning plan days response');
  return value.map((day: unknown) => {
    if (!isRecord(day) || typeof day.id !== 'number' || typeof day.day_number !== 'number' ||
        typeof day.title !== 'string' || typeof day.is_completed !== 'boolean' ||
        typeof day.estimated_minutes !== 'number') {
      throw new Error('Invalid learning plan day response');
    }
    return {
      id: day.id,
      day_number: day.day_number,
      title: day.title,
      scheduled_date: typeof day.scheduled_date === 'string' ? day.scheduled_date : null,
      estimated_minutes: day.estimated_minutes,
      is_completed: day.is_completed,
      activities: Array.isArray(day.activities) ? day.activities.flatMap((activity: unknown) => {
        if (!isRecord(activity) || typeof activity.type !== 'string' ||
            typeof activity.duration !== 'number' || typeof activity.description !== 'string') return [];
        return [{ type: activity.type, duration: activity.duration, description: activity.description }];
      }) : null,
      document_sections: day.document_sections,
    };
  });
}

function parseCitations(value: unknown): ChatCitation[] {
  if (!Array.isArray(value)) return [];
  return value.flatMap((entry): ChatCitation[] => {
    if (!isRecord(entry) || typeof entry.document_id !== 'number' ||
        typeof entry.index !== 'number' || typeof entry.content !== 'string') return [];
    return [{
      index: entry.index,
      document_id: entry.document_id,
      document_title: typeof entry.document_title === 'string' ? entry.document_title : 'Document',
      page_number: typeof entry.page_number === 'number' ? entry.page_number : undefined,
      section_title: typeof entry.section_title === 'string' ? entry.section_title : null,
      content: entry.content,
    }];
  });
}

function parseStreamDone(value: Record<string, unknown>) {
  if (typeof value.conversation_id !== 'number' || typeof value.message_id !== 'number' ||
      typeof value.confidence !== 'string' || typeof value.model !== 'string' ||
      typeof value.tokens_used !== 'number') {
    throw new Error('Invalid chat stream response');
  }
  return {
    citations: parseCitations(value.citations),
    confidence: value.confidence,
    model: value.model,
    tokens_used: value.tokens_used,
    conversation_id: value.conversation_id,
    message_id: value.message_id,
    knowledge_gap: isRecord(value.knowledge_gap) ? value.knowledge_gap : null,
  };
}

class ApiClient {
  private token: string | null = null;
  private sessionVersion = 0;

  constructor() {
    if (typeof window !== 'undefined') {
      this.token = sessionStorage.getItem('access_token');
      // Refresh credentials live in an HttpOnly cookie and are shared by tabs.
      localStorage.removeItem('access_token');
      localStorage.removeItem('refresh_token');
    }
  }

  setToken(token: string | null) {
    this.sessionVersion += 1;
    this.token = token;
    if (typeof window !== 'undefined') {
      if (token) {
        sessionStorage.setItem('access_token', token);
      } else {
        sessionStorage.removeItem('access_token');
      }
    }
  }

  getToken() {
    return this.token;
  }

  /**
   * Ask the API to start up. The free hosting plan puts it to sleep when idle,
   * so pages a visitor sees before signing in call this to have it awake by
   * the time they submit a form. Fire-and-forget: the result is not needed.
   */
  wakeBackend(): void {
    if (typeof window === 'undefined') return;
    const health = new URL('/health', new URL(API_URL, window.location.origin)).toString();
    fetch(health, { mode: 'no-cors' }).catch(() => undefined);
  }

  async restoreSession() {
    return !!this.token || this.tryRefreshToken();
  }

  private refreshOperation: { version: number; promise: Promise<boolean> } | null = null;

  private async tryRefreshToken(): Promise<boolean> {
    const version = this.sessionVersion;
    if (this.refreshOperation?.version === version) {
      return this.refreshOperation.promise;
    }

    const operation = { version, promise: Promise.resolve(false) };
    operation.promise = (async () => {
      try {
        const response = await fetch(`${API_URL}/auth/refresh`, {
          method: 'POST',
          credentials: 'include',
          headers: { 'Content-Type': 'application/json' },
          body: '{}',
        });

        if (version !== this.sessionVersion) return false;
        if (!response.ok) {
          this.setToken(null);
          return false;
        }

        const data: unknown = await response.json();
        if (version !== this.sessionVersion) return false;
        if (!isRecord(data) || typeof data.access_token !== 'string' || !data.access_token) {
          throw new Error('Invalid refresh response');
        }
        this.setToken(data.access_token);
        return true;
      } catch {
        if (version === this.sessionVersion) this.setToken(null);
        return false;
      } finally {
        if (this.refreshOperation === operation) this.refreshOperation = null;
      }
    })();

    this.refreshOperation = operation;
    return operation.promise;
  }

  private async request<T>(
    endpoint: string,
    options: RequestInit = {}
  ): Promise<T> {
    const url = `${API_URL}${endpoint}`;
    const headers: Record<string, string> = {
      'Content-Type': 'application/json',
      ...(options.headers as Record<string, string> | undefined),
    };

    if (this.token) {
      headers['Authorization'] = `Bearer ${this.token}`;
    }

    let response = await fetch(url, {
      ...options,
      headers,
      credentials: 'include',
    });

    if (response.status === 401 && ![
      '/auth/login', '/auth/register', '/auth/google',
    ].includes(endpoint) && !endpoint.startsWith('/auth/password-reset/')) {
      const refreshed = await this.tryRefreshToken();
      if (refreshed) {
        headers['Authorization'] = `Bearer ${this.token}`;
        response = await fetch(url, {
          ...options,
          headers,
          credentials: 'include',
        });
      }
    }

    if (!response.ok) {
      const error = await response.json().catch(() => ({ detail: 'An error occurred' }));
      throw new Error(error.detail || 'An error occurred');
    }

    if (response.status === 204) {
      return undefined as T;
    }

    return response.json();
  }

  // Auth endpoints
  async login(email: string, password: string): Promise<AuthResponse> {
    const response = await this.request<AuthResponse>('/auth/login', {
      method: 'POST',
      body: JSON.stringify({ email, password }),
    });
    this.setToken(response.access_token);
    return response;
  }

  async register(email: string, password: string, full_name?: string): Promise<AuthResponse> {
    const response = await this.request<AuthResponse>('/auth/register', {
      method: 'POST',
      body: JSON.stringify({ email, password, full_name }),
    });
    this.setToken(response.access_token);
    return response;
  }

  async requestPasswordReset(email: string): Promise<void> {
    await this.request('/auth/password-reset/request', {
      method: 'POST',
      body: JSON.stringify({ email }),
    });
  }

  async confirmPasswordReset(token: string, newPassword: string): Promise<void> {
    await this.request('/auth/password-reset/confirm', {
      method: 'POST',
      body: JSON.stringify({ token, new_password: newPassword }),
    });
  }

  async logout() {
    // Invalidate refreshes started before logout, including responses that arrive later.
    this.sessionVersion += 1;
    await this.request('/auth/logout', { method: 'POST' });
    this.setToken(null);
    if (typeof window !== 'undefined') {
      // Clear per-user first-run state so it doesn't leak to the next account
      // signed in on a shared browser.
      localStorage.removeItem('ilm_goal');
      localStorage.removeItem('ilm_onboarding_dismissed');
      window.location.href = '/login';
    }
  }

  async getCurrentUser(): Promise<User> {
    return this.request<User>('/auth/me');
  }

  /** Change profile fields; fields left out are not changed. */
  async updateProfile(data: {
    full_name?: string;
    preferred_language?: 'en' | 'uz' | 'ru';
  }): Promise<User> {
    return this.request<User>('/auth/me', { method: 'PUT', body: JSON.stringify(data) });
  }

  /** Changes the password. Every session, including this one, is signed out. */
  async changePassword(currentPassword: string, newPassword: string): Promise<void> {
    await this.request('/auth/change-password', {
      method: 'POST',
      body: JSON.stringify({ current_password: currentPassword, new_password: newPassword }),
    });
  }

  // Quiz endpoints
  async getQuizzes(params?: { page?: number; page_size?: number; difficulty?: string }) {
    const searchParams = new URLSearchParams();
    if (params?.page) searchParams.set('page', params.page.toString());
    if (params?.page_size) searchParams.set('page_size', params.page_size.toString());
    if (params?.difficulty) searchParams.set('difficulty', params.difficulty);
    return this.request(`/quizzes?${searchParams.toString()}`);
  }

  async generateQuiz(data: {
    document_ids: number[];
    num_questions?: number;
    difficulty?: string;
    question_types?: string[];
    topic?: string;
    language?: string;
  }) {
    return this.request('/quizzes/generate', {
      method: 'POST',
      body: JSON.stringify(data),
    });
  }

  async getQuiz(quizId: number): Promise<Quiz> {
    return this.request<Quiz>(`/quizzes/${quizId}`);
  }

  async startQuizAttempt(quizId: number) {
    return this.request(`/quizzes/${quizId}/attempts`, { method: 'POST' });
  }

  async submitAnswer(attemptId: number, questionId: number, answer: string) {
    return this.request(`/quizzes/attempts/${attemptId}/answers`, {
      method: 'POST',
      body: JSON.stringify({ question_id: questionId, answer }),
    });
  }

  async getQuizAttempt(attemptId: number) {
    return this.request(`/quizzes/attempts/${attemptId}`);
  }

  // Learning plan endpoints
  async getLearningPlans(active_only = true): Promise<LearningPlanSummary[]> {
    return parseLearningPlanSummaries(
      await this.request<unknown>(`/learning/plans?active_only=${active_only}`)
    );
  }

  async getActivePlan<T>(): Promise<T | null> {
    return this.request<T | null>('/learning/active-plan');
  }

  async generateLearningPlan(data: {
    goal_id?: number;
    document_ids?: number[];
    total_days?: number;
    hours_per_day?: number;
    title?: string;
    description?: string;
    focus_areas?: string[];
  }) {
    const response = await this.request<{ plan: unknown }>('/learning/plans/generate', {
      method: 'POST',
      body: JSON.stringify(data),
    });
    return response.plan;
  }

  async getPlanProgress(planId: number) {
    return this.request(`/learning/plans/${planId}/progress`);
  }

  async completePlanDay(planId: number, dayNumber: number, time_spent?: number) {
    const params = time_spent ? `?time_spent=${time_spent}` : '';
    return this.request(`/learning/plans/${planId}/days/${dayNumber}/complete${params}`, {
      method: 'POST',
    });
  }

  // Knowledge gaps
  async getKnowledgeGaps(unresolved_only = true) {
    return this.request(`/learning/knowledge-gaps?unresolved_only=${unresolved_only}`);
  }

  // Document management
  async listDocuments(params?: {
    limit?: number;
    offset?: number;
    status?: string;
  }): Promise<DocumentSummary[]> {
    const searchParams = new URLSearchParams();
    if (params?.limit) searchParams.set('limit', params.limit.toString());
    if (params?.offset) searchParams.set('offset', params.offset.toString());
    if (params?.status) searchParams.set('status', params.status);
    return this.request<DocumentSummary[]>(`/documents?${searchParams.toString()}`);
  }

  async getDocument(documentId: number): Promise<DocumentSummary> {
    return this.request<DocumentSummary>(`/documents/${documentId}`);
  }

  async deleteDocument(documentId: number): Promise<void> {
    await this.request(`/documents/${documentId}`, { method: 'DELETE' });
  }

  /** Fetch the original uploaded file as a Blob (authenticated). */
  async getDocumentFile(documentId: number): Promise<Blob> {
    const url = `${API_URL}/documents/${documentId}/file`;
    const headers: Record<string, string> = {};
    if (this.token) headers['Authorization'] = `Bearer ${this.token}`;

    let response = await fetch(url, { headers });
    if (response.status === 401) {
      const refreshed = await this.tryRefreshToken();
      if (refreshed) {
        headers['Authorization'] = `Bearer ${this.token}`;
        response = await fetch(url, { headers });
      }
    }
    if (!response.ok) {
      const error = await response.json().catch(() => ({ detail: 'Could not open the file' }));
      throw new Error(error.detail || 'Could not open the file');
    }
    return response.blob();
  }

  // Chat
  async chatWithDocuments(data: {
    query: string;
    document_ids?: number[];
    conversation_id?: number;
    language?: string;
  }): Promise<{
    answer: string;
    sources: unknown[];
    citations: ChatCitation[];
    confidence: string;
    model: string;
    tokens_used: number;
    conversation_id: number;
    message_id: number;
    knowledge_gap?: Record<string, unknown> | null;
  }> {
    const response = await this.request<unknown>('/chat', {
      method: 'POST',
      body: JSON.stringify(data),
    });
    if (!isRecord(response) || typeof response.answer !== 'string' ||
        typeof response.confidence !== 'string' || typeof response.model !== 'string' ||
        typeof response.tokens_used !== 'number' ||
        typeof response.conversation_id !== 'number' || typeof response.message_id !== 'number') {
      throw new Error('Invalid chat response');
    }
    return {
      answer: response.answer,
      sources: Array.isArray(response.sources) ? response.sources : [],
      citations: parseCitations(response.citations),
      confidence: response.confidence,
      model: response.model,
      tokens_used: response.tokens_used,
      conversation_id: response.conversation_id,
      message_id: response.message_id,
      knowledge_gap: isRecord(response.knowledge_gap) ? response.knowledge_gap : null,
    };
  }

  // Streaming chat via Server-Sent Events
  async chatStreamWithDocuments(
    data: {
      query: string;
      document_ids?: number[];
      conversation_id?: number;
      language?: string;
    },
    handlers: {
      onDelta: (text: string) => void;
      onDone: (meta: ReturnType<typeof parseStreamDone>) => void;
      // Lets the caller cancel an in-flight stream (the "Stop generating" button).
      signal?: AbortSignal;
    }
  ): Promise<void> {
    const url = `${API_URL}/chat/stream`;
    const makeRequest = () =>
      fetch(url, {
        method: 'POST',
        headers: {
          'Content-Type': 'application/json',
          ...(this.token ? { Authorization: `Bearer ${this.token}` } : {}),
        },
        body: JSON.stringify(data),
        signal: handlers.signal,
      });

    let response = await makeRequest();

    if (response.status === 401) {
      const refreshed = await this.tryRefreshToken();
      if (refreshed) {
        response = await makeRequest();
      }
    }

    if (!response.ok || !response.body) {
      const error = await response.json().catch(() => ({ detail: 'An error occurred' }));
      throw new Error(error.detail || 'An error occurred');
    }

    const reader = response.body.getReader();
    const decoder = new TextDecoder();
    let buffer = '';

    try {
      while (true) {
        const { done, value } = await reader.read();
        if (done) break;
        buffer += decoder.decode(value, { stream: true });

        // SSE events are separated by a blank line
        const events = buffer.split('\n\n');
        buffer = events.pop() || '';

        for (const rawEvent of events) {
          for (const line of rawEvent.split('\n')) {
            if (!line.startsWith('data: ')) continue;
            let event: unknown;
            try {
              event = JSON.parse(line.slice(6));
            } catch {
              continue;
            }
            if (!isRecord(event)) continue;
            if (event.type === 'delta' && typeof event.text === 'string') {
              handlers.onDelta(event.text);
            } else if (event.type === 'done') {
              handlers.onDone(parseStreamDone(event));
            } else if (event.type === 'error') {
              throw new Error(typeof event.detail === 'string' ? event.detail : 'Streaming failed');
            }
          }
        }
      }
    } catch (err) {
      // A user-initiated stop (AbortController) is not an error — keep whatever
      // was streamed so far. Re-throw anything else for the caller to surface.
      if (err instanceof DOMException && err.name === 'AbortError') return;
      if (err instanceof Error && err.name === 'AbortError') return;
      throw err;
    }
  }

  // Conversation history
  async getConversations(
    limit = 20
  ): Promise<Array<{ id: number; title: string | null; updated_at: string; message_count: number }>> {
    return this.request(`/chat/conversations?limit=${limit}`);
  }

  async getConversation(
    id: number
  ): Promise<{ messages: Array<{ role: string; content: string; sources?: unknown }> }> {
    return this.request(`/chat/conversations/${id}`);
  }

  async deleteConversation(id: number): Promise<void> {
    await this.request(`/chat/conversations/${id}`, { method: 'DELETE' });
  }

  // Voice message transcription (uses FormData, handled separately from JSON requests)
  async transcribeAudio(audio: Blob, language?: string): Promise<{ text: string }> {
    const url = `${API_URL}/chat/transcribe`;
    const extension = (audio.type.split(';')[0].split('/')[1] || 'webm').replace('x-', '');
    const formData = new FormData();
    formData.append('audio', audio, `voice.${extension}`);
    if (language) formData.append('language', language);

    const makeRequest = () =>
      fetch(url, {
        method: 'POST',
        headers: this.token ? { Authorization: `Bearer ${this.token}` } : {},
        body: formData,
      });

    let response = await makeRequest();

    if (response.status === 401) {
      const refreshed = await this.tryRefreshToken();
      if (refreshed) {
        response = await makeRequest();
      }
    }

    if (!response.ok) {
      const error = await response.json().catch(() => ({ detail: 'Transcription failed' }));
      throw new Error(error.detail || 'Transcription failed');
    }

    return response.json();
  }

  // Document upload (uses FormData, handled separately from JSON requests)
  /** POST multipart form data, refreshing the session once if it has expired. */
  private async postForm(endpoint: string, formData: FormData): Promise<unknown> {
    const send = () =>
      fetch(`${API_URL}${endpoint}`, {
        method: 'POST',
        // No Content-Type: the browser sets the multipart boundary itself.
        headers: this.token ? { Authorization: `Bearer ${this.token}` } : {},
        body: formData,
      });

    let response = await send();
    if (response.status === 401 && (await this.tryRefreshToken())) {
      response = await send();
    }
    if (!response.ok) {
      const error = await response.json().catch(() => ({ detail: 'Upload failed' }));
      throw new Error(error.detail || 'Upload failed');
    }
    return response.json();
  }

  async uploadDocument(
    file: File,
    title?: string,
    description?: string,
    topic?: string
  ): Promise<UploadedDocument> {
    const formData = new FormData();
    formData.append('file', file);
    if (title) formData.append('title', title);
    if (description) formData.append('description', description);
    if (topic) formData.append('topic', topic);

    const payload = await this.postForm('/documents/upload', formData);
    if (!isRecord(payload) || typeof payload.id !== 'number' ||
        typeof payload.original_filename !== 'string' ||
        typeof payload.total_chunks !== 'number' || typeof payload.status !== 'string') {
      throw new Error('Invalid document upload response');
    }
    return {
      id: payload.id,
      title: typeof payload.title === 'string' ? payload.title : null,
      original_filename: payload.original_filename,
      total_chunks: payload.total_chunks,
      status: payload.status,
    };
  }

  // === Telegram ===

  async generateTelegramLinkCode(): Promise<{
    status: string;
    link_code: string;
    expires_in: number;
    bot_username: string | null;
    deep_link: string | null;
    instructions: string;
  }> {
    return this.request('/telegram/link/generate-code', { method: 'POST' });
  }

  async getTelegramLinkStatus(): Promise<{
    is_linked: boolean;
    telegram_username: string | null;
    telegram_id: string | null;
  }> {
    return this.request('/telegram/link/me');
  }

  async unlinkTelegram(): Promise<{ status: string; message: string }> {
    return this.request('/telegram/link/me', { method: 'DELETE' });
  }

  // === Google OAuth ===

  async loginWithGoogle(idToken: string): Promise<AuthResponse> {
    const response = await this.request<AuthResponse>('/auth/google', {
      method: 'POST',
      body: JSON.stringify({ token: idToken }),
    });
    this.setToken(response.access_token);
    return response;
  }

  // === Profile ===

  async getProfileStats(): Promise<ProfileStats> {
    return this.request<ProfileStats>('/profile/stats');
  }

  // === Learning goals ===

  async getLearningGoals(): Promise<LearningGoal[]> {
    return this.request<LearningGoal[]>('/learning/goals');
  }

  async createLearningGoal(data: {
    title: string;
    description?: string;
    target_date?: string;
  }): Promise<LearningGoal> {
    return this.request<LearningGoal>('/learning/goals', {
      method: 'POST',
      body: JSON.stringify(data),
    });
  }

  async updateLearningGoal(
    goalId: number,
    data: { title?: string; description?: string; target_date?: string; is_active?: boolean }
  ): Promise<LearningGoal> {
    return this.request<LearningGoal>(`/learning/goals/${goalId}`, {
      method: 'PUT',
      body: JSON.stringify(data),
    });
  }

  // === Learning plan detail ===

  async getLearningPlan(planId: number): Promise<LearningPlanDetail> {
    return parseLearningPlan(await this.request<unknown>(`/learning/plans/${planId}`));
  }

  async getLearningPlanDays(planId: number): Promise<LearningPlanDay[]> {
    return parseLearningPlanDays(await this.request<unknown>(`/learning/plans/${planId}/days`));
  }

  // === Documents: collections/topics ===

  async listDocumentTopics(): Promise<{ topic: string; documents: number }[]> {
    return this.request('/documents/topics');
  }

  async updateDocument(
    documentId: number,
    data: { title?: string; description?: string; topic?: string }
  ): Promise<Record<string, unknown>> {
    return this.request(`/documents/${documentId}`, {
      method: 'PATCH',
      body: JSON.stringify(data),
    });
  }

  async listWorkspacePosts(workspaceId: number, parentId?: number, before?: number, kind?: PostKind): Promise<WorkspacePost[]> {
    const q = new URLSearchParams();
    if (parentId !== undefined) q.set('parent_id', String(parentId));
    if (before !== undefined) q.set('before', String(before));
    if (kind !== undefined) q.set('kind', kind);
    return this.request(`/workspaces/${workspaceId}/posts?${q}`);
  }

  async createWorkspacePost(
    workspaceId: number,
    data: {
      body: string;
      kind: PostKind;
      parent_id?: number;
      reply_to_id?: number;
      ask_ai?: boolean;
    }
  ): Promise<WorkspacePost> {
    return this.request(`/workspaces/${workspaceId}/posts`, { method: 'POST', body: JSON.stringify(data) });
  }

  /** Post a file into a mini-group; it is also shared with the whole group. */
  async uploadWorkspacePostFile(
    workspaceId: number,
    miniGroupId: number,
    file: File,
    body?: string,
    replyToId?: number
  ): Promise<WorkspacePost> {
    const formData = new FormData();
    formData.append('file', file);
    if (body) formData.append('body', body);
    if (replyToId !== undefined) formData.append('reply_to_id', String(replyToId));
    const payload = await this.postForm(
      `/workspaces/${workspaceId}/posts/${miniGroupId}/files`,
      formData
    );
    return payload as WorkspacePost;
  }

  /** Upload a file from this device straight into the group's shared documents. */
  async uploadWorkspaceDocument(workspaceId: number, file: File): Promise<SharedDocument> {
    const formData = new FormData();
    formData.append('file', file);
    const payload = await this.postForm(`/workspaces/${workspaceId}/documents/upload`, formData);
    return payload as SharedDocument;
  }

  async listWorkspaceAiChat(workspaceId: number, before?: number): Promise<WorkspaceAiExchange[]> {
    const q = new URLSearchParams();
    if (before !== undefined) q.set('before', String(before));
    return this.request(`/workspaces/${workspaceId}/ai-chat?${q}`);
  }

  async resolveWorkspacePost(workspaceId: number, postId: number, resolved: boolean): Promise<WorkspacePost> {
    return this.request(`/workspaces/${workspaceId}/posts/${postId}`, { method: 'PATCH', body: JSON.stringify({ resolved }) });
  }

  async deleteWorkspacePost(workspaceId: number, postId: number): Promise<void> {
    return this.request(`/workspaces/${workspaceId}/posts/${postId}`, { method: 'DELETE' });
  }

  // === Workspaces ===

  async listWorkspaces(): Promise<Workspace[]> {
    return this.request('/workspaces');
  }

  async discoverWorkspaces(params?: {
    subject?: string;
    search?: string;
    limit?: number;
    offset?: number;
  }): Promise<Workspace[]> {
    const q = new URLSearchParams();
    if (params?.subject) q.set('subject', params.subject);
    if (params?.search) q.set('search', params.search);
    if (params?.limit) q.set('limit', String(params.limit));
    if (params?.offset) q.set('offset', String(params.offset));
    const qs = q.toString();
    return this.request(`/workspaces/discover${qs ? `?${qs}` : ''}`);
  }

  async listWorkspaceSubjects(): Promise<{ subject: string; workspaces: number }[]> {
    return this.request('/workspaces/subjects');
  }

  async createWorkspace(data: {
    name: string;
    description?: string;
    subject?: string;
    visibility?: WorkspaceVisibility;
  }): Promise<Workspace> {
    return this.request('/workspaces', { method: 'POST', body: JSON.stringify(data) });
  }

  async getWorkspace(workspaceId: number): Promise<WorkspaceDetail> {
    return this.request(`/workspaces/${workspaceId}`);
  }

  async updateWorkspace(
    workspaceId: number,
    data: {
      name?: string;
      description?: string;
      subject?: string;
      visibility?: WorkspaceVisibility;
      join_code_enabled?: boolean;
    }
  ): Promise<Workspace> {
    return this.request(`/workspaces/${workspaceId}`, {
      method: 'PATCH',
      body: JSON.stringify(data),
    });
  }

  async joinWorkspaceWithCode(code: string): Promise<Workspace> {
    return this.request('/workspaces/join', {
      method: 'POST',
      body: JSON.stringify({ code }),
    });
  }

  async joinPublicWorkspace(workspaceId: number): Promise<Workspace> {
    return this.request(`/workspaces/${workspaceId}/join`, { method: 'POST' });
  }

  async rotateWorkspaceJoinCode(workspaceId: number): Promise<Workspace> {
    return this.request(`/workspaces/${workspaceId}/join-code/rotate`, { method: 'POST' });
  }

  async leaveWorkspace(workspaceId: number): Promise<void> {
    await this.request(`/workspaces/${workspaceId}/leave`, { method: 'POST' });
  }

  async deleteWorkspace(workspaceId: number): Promise<void> {
    await this.request(`/workspaces/${workspaceId}`, { method: 'DELETE' });
  }

  async listWorkspaceMembers(workspaceId: number): Promise<WorkspaceMember[]> {
    return this.request(`/workspaces/${workspaceId}/members`);
  }

  async updateWorkspaceMemberRole(
    workspaceId: number,
    userId: number,
    role: WorkspaceRole
  ): Promise<WorkspaceMember> {
    return this.request(`/workspaces/${workspaceId}/members/${userId}`, {
      method: 'PATCH',
      body: JSON.stringify({ role }),
    });
  }

  async removeWorkspaceMember(workspaceId: number, userId: number): Promise<void> {
    await this.request(`/workspaces/${workspaceId}/members/${userId}`, { method: 'DELETE' });
  }

  async transferWorkspaceOwnership(workspaceId: number, userId: number): Promise<void> {
    await this.request(`/workspaces/${workspaceId}/members/${userId}/transfer-ownership`, {
      method: 'POST',
    });
  }

  async listWorkspaceDocuments(workspaceId: number): Promise<SharedDocument[]> {
    return this.request(`/workspaces/${workspaceId}/documents`);
  }

  async shareDocumentToWorkspace(workspaceId: number, documentId: number): Promise<void> {
    await this.request(`/workspaces/${workspaceId}/documents/${documentId}`, { method: 'POST' });
  }

  async unshareDocumentFromWorkspace(workspaceId: number, documentId: number): Promise<void> {
    await this.request(`/workspaces/${workspaceId}/documents/${documentId}`, { method: 'DELETE' });
  }
}

export const api = new ApiClient();
