import type { WorkspacePost } from '@/lib/api';

/** How often a group view refreshes, and how often while an AI answer is due. */
export const POLL_INTERVAL_MS = 10_000;
export const POLL_INTERVAL_WAITING_MS = 3_000;

/**
 * How long a question is shown as "Ilm AI is replying". The model is given 60
 * seconds; past this window the answer is not coming and the UI says so.
 */
const ANSWER_WINDOW_MS = 120_000;

export type AiAnswerState = 'none' | 'waiting' | 'missing';

/** Where a message stands with Ilm AI, given whether an answer to it is known. */
export function aiAnswerState(post: WorkspacePost, answered: boolean): AiAnswerState {
  if (!post.asks_ai || answered) return 'none';
  const age = Date.now() - new Date(post.created_at).getTime();
  return age < ANSWER_WINDOW_MS ? 'waiting' : 'missing';
}
