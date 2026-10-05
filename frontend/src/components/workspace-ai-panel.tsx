'use client';

import { FormEvent, useCallback, useEffect, useRef, useState } from 'react';
import { Send, Sparkles, X } from 'lucide-react';
import { api, WorkspaceAiExchange } from '@/lib/api';
import { useI18n } from '@/components/i18n-provider';
import { errorMessage } from '@/lib/utils';
import {
  aiAnswerState,
  POLL_INTERVAL_MS,
  POLL_INTERVAL_WAITING_MS,
} from '@/lib/workspace-ai';

const PAGE_SIZE = 20;

/**
 * The group's shared view of Ilm AI: every question any member asked — here or
 * with #ilmai inside a mini-group — next to its answer.
 *
 * Each answer is attached to the one question it replies to, so the feed stays
 * readable when several members ask at the same time.
 */
export function WorkspaceAiPanel({
  workspaceId,
  openableTopicIds,
  onOpenTopic,
  onClose,
}: {
  workspaceId: number;
  /** Mini-groups the page can navigate to; others are shown by name only. */
  openableTopicIds: ReadonlySet<number>;
  onOpenTopic: (topicId: number) => void;
  onClose: () => void;
}) {
  const { t, language } = useI18n();
  const [exchanges, setExchanges] = useState<WorkspaceAiExchange[]>([]);
  const [question, setQuestion] = useState('');
  const [loading, setLoading] = useState(true);
  const [sending, setSending] = useState(false);
  const [hasMore, setHasMore] = useState(false);
  const [error, setError] = useState('');
  const feed = useRef<HTMLDivElement>(null);
  const stickToBottom = useRef(true);

  const waitingForAi = exchanges.some(
    (exchange) => aiAnswerState(exchange.question, exchange.answer !== null) === 'waiting',
  );

  const refresh = useCallback(async () => {
    if (document.hidden) return;
    try {
      const latest = await api.listWorkspaceAiChat(workspaceId);
      setExchanges((previous) => {
        // Replace the newest page, keeping older pages the reader has loaded.
        const oldest = latest.at(-1)?.question.id ?? 0;
        const older =
          latest.length === PAGE_SIZE
            ? previous.filter((exchange) => exchange.question.id < oldest)
            : [];
        return [...latest, ...older];
      });
      setHasMore((current) => current || latest.length === PAGE_SIZE);
      setError('');
    } catch (err) {
      setError(errorMessage(err, t('discussion.loadFailed')));
    } finally {
      setLoading(false);
    }
  }, [workspaceId, t]);

  useEffect(() => {
    void refresh();
    const timer = window.setInterval(
      () => void refresh(),
      waitingForAi ? POLL_INTERVAL_WAITING_MS : POLL_INTERVAL_MS,
    );
    const onVisible = () => void refresh();
    document.addEventListener('visibilitychange', onVisible);
    return () => {
      window.clearInterval(timer);
      document.removeEventListener('visibilitychange', onVisible);
    };
  }, [refresh, waitingForAi]);

  useEffect(() => {
    if (stickToBottom.current && feed.current) {
      feed.current.scrollTop = feed.current.scrollHeight;
    }
  }, [exchanges]);

  async function ask(event: FormEvent) {
    event.preventDefault();
    const body = question.trim();
    if (!body || sending) return;
    setSending(true);
    setError('');
    try {
      const posted = await api.createWorkspacePost(workspaceId, {
        body,
        kind: 'update',
        ask_ai: true,
      });
      stickToBottom.current = true;
      setExchanges((previous) => [
        { question: posted, answer: null, topic_id: null, topic_name: null },
        ...previous.filter((exchange) => exchange.question.id !== posted.id),
      ]);
      setQuestion('');
    } catch (err) {
      setError(errorMessage(err, t('discussion.failed')));
    } finally {
      setSending(false);
    }
  }

  async function loadOlder() {
    const oldest = exchanges.at(-1)?.question.id;
    if (oldest === undefined) return;
    try {
      const older = await api.listWorkspaceAiChat(workspaceId, oldest);
      stickToBottom.current = false;
      setExchanges((previous) => [
        ...previous,
        ...older.filter(
          (item) => !previous.some((known) => known.question.id === item.question.id),
        ),
      ]);
      setHasMore(older.length === PAGE_SIZE);
    } catch (err) {
      setError(errorMessage(err, t('discussion.loadFailed')));
    }
  }

  const time = (value: string) =>
    new Date(value).toLocaleTimeString(language, { hour: '2-digit', minute: '2-digit' });
  const oldestFirst = [...exchanges].reverse();

  return (
    <aside className="community-members ai-panel" aria-label={t('community.aiPanel')}>
      <div className="member-heading">
        <p className="channel-label">
          <Sparkles size={13} aria-hidden="true" /> {t('community.aiPanel')}
        </p>
        <button className="chat-icon" onClick={onClose} aria-label={t('community.close')}>
          <X size={16} />
        </button>
      </div>
      <p className="ai-panel-hint">{t('community.aiPanelHint')}</p>

      <div
        className="ai-panel-feed"
        ref={feed}
        onScroll={() => {
          const el = feed.current;
          if (el) stickToBottom.current = el.scrollHeight - el.scrollTop - el.clientHeight < 90;
        }}
      >
        {hasMore && (
          <button className="older-messages" onClick={() => void loadOlder()}>
            {t('community.aiOlder')}
          </button>
        )}
        {loading && (
          <p className="chat-status" role="status">
            {t('discussion.loading')}
          </p>
        )}
        {!loading && exchanges.length === 0 && (
          <p className="ai-panel-empty">{t('community.aiPanelEmpty')}</p>
        )}
        {oldestFirst.map(({ question: asked, answer, topic_id, topic_name }) => {
          const state = aiAnswerState(asked, answer !== null);
          return (
            <article className="ai-exchange" key={asked.id}>
              <header>
                <strong>{asked.author_name}</strong>
                <time dateTime={asked.created_at}>{time(asked.created_at)}</time>
                {topic_id !== null &&
                  topic_name &&
                  (openableTopicIds.has(topic_id) ? (
                    <button className="ai-exchange-topic" onClick={() => onOpenTopic(topic_id)}>
                      {topic_name}
                    </button>
                  ) : (
                    <span className="ai-exchange-topic">{topic_name}</span>
                  ))}
              </header>
              <p className="ai-exchange-question">{asked.body}</p>
              {answer && (
                <p className={`ai-exchange-answer ${answer.kind === 'ai_error' ? 'failed' : ''}`}>
                  {answer.kind === 'ai_error' ? t('discussion.aiFailed') : answer.body}
                </p>
              )}
              {state === 'waiting' && (
                <p className="ai-pending" role="status">
                  <Sparkles size={13} aria-hidden="true" />
                  {t('discussion.aiThinking')}
                </p>
              )}
              {state === 'missing' && <p className="ai-pending">{t('discussion.aiNoAnswer')}</p>}
            </article>
          );
        })}
      </div>

      {error && (
        <p role="alert" className="chat-error">
          {error}
        </p>
      )}
      <form className="ai-panel-composer" onSubmit={ask}>
        <textarea
          aria-label={t('community.aiAskPlaceholder')}
          placeholder={t('community.aiAskPlaceholder')}
          value={question}
          onChange={(event) => setQuestion(event.target.value)}
          onKeyDown={(event) => {
            if (event.key === 'Enter' && !event.shiftKey && !event.nativeEvent.isComposing) {
              event.preventDefault();
              event.currentTarget.form?.requestSubmit();
            }
          }}
          rows={2}
          maxLength={4000}
          disabled={sending}
        />
        <button
          type="submit"
          className="send-message"
          disabled={sending || !question.trim()}
          aria-label={t('community.aiAskSend')}
        >
          <Send size={17} />
        </button>
      </form>
      <p className="ai-panel-note">{t('community.aiPanelVisible')}</p>
    </aside>
  );
}
