// Use the build-time env var when present. Otherwise fall back by host so a
// deployed build still reaches the hosted API even if NEXT_PUBLIC_API_URL was
// never set on the platform — only local dev falls back to localhost.
const FALLBACK_API =
  typeof window !== 'undefined' &&
  !/^(localhost|127\.0\.0\.1)$/.test(window.location.hostname)
    ? 'https://ilm-ai-api.onrender.com/api/v1'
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
}

export interface AuthResponse {
  access_token: string;
  refresh_token: string;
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
  correct_answer: string;
  explanation?: string | null;
  source_chunk_id?: number | null;
  source_page?: number | null;
  source_text?: string | null;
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
  kind: PostKind | 'ai_thread' | 'ai' | 'ai_error';
  body: string;
  parent_id: number | null;
  resolved: boolean;
  created_at: string;
  can_manage: boolean;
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

class ApiClient {
  private token: string | null = null;
  private refreshToken: string | null = null;

  constructor() {
    if (typeof window !== 'undefined') {
      this.token = sessionStorage.getItem('access_token');
      // Refresh credentials live in an HttpOnly cookie and are shared by tabs.
      localStorage.removeItem('access_token');
      localStorage.removeItem('refresh_token');
    }
  }

  setToken(token: string | null) {
    this.token = token;
    if (typeof window !== 'undefined') {
      if (token) {
        sessionStorage.setItem('access_token', token);
      } else {
        sessionStorage.removeItem('access_token');
      }
    }
  }

  setRefreshToken(token: string | null) {
    this.refreshToken = token;
    if (typeof window !== 'undefined') {
      if (token) {
        // Kept in memory only for compatibility with older API deployments.
      } else {
        this.refreshToken = null;
      }
    }
  }

  getToken() {
    return this.token;
  }

  getRefreshToken() {
    return this.refreshToken;
  }

  async restoreSession() {
    return !!this.token || this.tryRefreshToken();
  }

  private isRefreshing = false;
  private refreshPromise: Promise<boolean> | null = null;

  private async tryRefreshToken(): Promise<boolean> {
    if (this.isRefreshing && this.refreshPromise) {
      return this.refreshPromise;
    }

    this.isRefreshing = true;
    this.refreshPromise = (async () => {
      try {
        const response = await fetch(`${API_URL}/auth/refresh`, {
          method: 'POST',
          credentials: 'include',
          headers: { 'Content-Type': 'application/json' },
          body: JSON.stringify(
            this.refreshToken ? { refresh_token: this.refreshToken } : {}
          ),
        });

        if (!response.ok) {
          this.setToken(null);
          this.setRefreshToken(null);
          return false;
        }

        const data: AuthResponse = await response.json();
        this.setToken(data.access_token);
        this.setRefreshToken(data.refresh_token);
        return true;
      } catch {
        this.setToken(null);
        this.setRefreshToken(null);
        return false;
      } finally {
        this.isRefreshing = false;
        this.refreshPromise = null;
      }
    })();

    return this.refreshPromise;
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

    if (response.status === 401) {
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
    this.setRefreshToken(response.refresh_token);
    return response;
  }

  async register(email: string, password: string, full_name?: string): Promise<AuthResponse> {
    const response = await this.request<AuthResponse>('/auth/register', {
      method: 'POST',
      body: JSON.stringify({ email, password, full_name }),
    });
    this.setToken(response.access_token);
    this.setRefreshToken(response.refresh_token);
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
    await this.request('/auth/logout', { method: 'POST' });
    this.setToken(null);
    this.setRefreshToken(null);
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
  async getLearningPlans(active_only = true) {
    return this.request(`/learning/plans?active_only=${active_only}`);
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
  async listDocuments(params?: { limit?: number; offset?: number; status?: string }) {
    const searchParams = new URLSearchParams();
    if (params?.limit) searchParams.set('limit', params.limit.toString());
    if (params?.offset) searchParams.set('offset', params.offset.toString());
    if (params?.status) searchParams.set('status', params.status);
    return this.request(`/documents?${searchParams.toString()}`);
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
    if (response.status === 401 && this.refreshToken) {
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
    sources: any[];
    citations: any[];
    confidence: string;
    model: string;
    tokens_used: number;
    conversation_id: number;
    message_id: number;
    knowledge_gap?: any;
  }> {
    return this.request('/chat', {
      method: 'POST',
      body: JSON.stringify(data),
    });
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
      onDone: (meta: {
        citations: any[];
        confidence: string;
        model: string;
        tokens_used: number;
        conversation_id: number;
        message_id: number;
        knowledge_gap?: any;
      }) => void;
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

    if (response.status === 401 && this.refreshToken) {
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
            let event: any;
            try {
              event = JSON.parse(line.slice(6));
            } catch {
              continue;
            }
            if (event.type === 'delta') {
              handlers.onDelta(event.text);
            } else if (event.type === 'done') {
              handlers.onDone(event);
            } else if (event.type === 'error') {
              throw new Error(event.detail || 'Streaming failed');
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

    if (response.status === 401 && this.refreshToken) {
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
  async uploadDocument(
    file: File,
    title?: string,
    description?: string,
    topic?: string
  ): Promise<any> {
    const url = `${API_URL}/documents/upload`;
    const formData = new FormData();
    formData.append('file', file);
    if (title) formData.append('title', title);
    if (description) formData.append('description', description);
    if (topic) formData.append('topic', topic);

    const headers: Record<string, string> = {};
    if (this.token) {
      headers['Authorization'] = `Bearer ${this.token}`;
    }

    let response = await fetch(url, {
      method: 'POST',
      headers,
      body: formData,
    });

    if (response.status === 401 && this.refreshToken) {
      const refreshed = await this.tryRefreshToken();
      if (refreshed) {
        headers['Authorization'] = `Bearer ${this.token}`;
        response = await fetch(url, {
          method: 'POST',
          headers,
          body: formData,
        });
      }
    }

    if (!response.ok) {
      const error = await response.json().catch(() => ({ detail: 'Upload failed' }));
      throw new Error(error.detail || 'Upload failed');
    }

    return response.json();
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
    this.setRefreshToken(response.refresh_token);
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

  async getLearningPlan(planId: number): Promise<any> {
    return this.request(`/learning/plans/${planId}`);
  }

  async getLearningPlanDays(planId: number): Promise<any[]> {
    return this.request(`/learning/plans/${planId}/days`);
  }

  // === Documents: collections/topics ===

  async listDocumentTopics(): Promise<{ topic: string; documents: number }[]> {
    return this.request('/documents/topics');
  }

  async updateDocument(
    documentId: number,
    data: { title?: string; description?: string; topic?: string }
  ): Promise<any> {
    return this.request(`/documents/${documentId}`, {
      method: 'PATCH',
      body: JSON.stringify(data),
    });
  }

  async listWorkspacePosts(workspaceId: number, parentId?: number, before?: number, kind?: PostKind | 'ai_thread'): Promise<WorkspacePost[]> {
    const q = new URLSearchParams();
    if (parentId !== undefined) q.set('parent_id', String(parentId));
    if (before !== undefined) q.set('before', String(before));
    if (kind !== undefined) q.set('kind', kind);
    return this.request(`/workspaces/${workspaceId}/posts?${q}`);
  }

  async createWorkspacePost(workspaceId: number, data: { body: string; kind: PostKind; parent_id?: number }): Promise<WorkspacePost> {
    return this.request(`/workspaces/${workspaceId}/posts`, { method: 'POST', body: JSON.stringify(data) });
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
