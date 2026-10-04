'use client';

import { FormEvent, useEffect, useRef, useState } from 'react';
import {
  Check,
  Hash,
  MessageSquare,
  Plus,
  RefreshCw,
  Send,
  Sparkles,
  Trash2,
} from 'lucide-react';
import { api, PostKind, WorkspacePost } from '@/lib/api';
import { useI18n } from '@/components/i18n-provider';
import { errorMessage } from '@/lib/utils';

const PAGE_SIZE = 20;
const ILMAI_MENTION = /(?<![\w#])#ilmai\b/i;

export function WorkspaceDiscussion({
  workspaceId,
  channel = 'general',
  kind,
  openPost,
  onSelectPost,
  onAiThread,
  onNewDiscussion,
}: {
  workspaceId: number;
  channel?: string;
  kind?: PostKind;
  openPost?: WorkspacePost | null;
  onSelectPost?: (post: WorkspacePost) => void;
  onAiThread?: (post: WorkspacePost) => void;
  onNewDiscussion?: () => void;
}) {
  if (openPost) {
    return (
      <div className="chat-layout">
        <ChatTimeline
          key={openPost.id}
          workspaceId={workspaceId}
          channel={channel}
          parent={openPost}
          onThread={onSelectPost}
          onAiThread={onAiThread}
        />
      </div>
    );
  }

  return (
    <div className="chat-layout">
      <ChatTimeline
        workspaceId={workspaceId}
        channel={channel}
        kind={kind}
        onThread={onSelectPost}
        onNewDiscussion={onNewDiscussion}
      />
    </div>
  );
}

function ChatTimeline({
  workspaceId,
  channel,
  kind,
  parent,
  onThread,
  onAiThread,
  onNewDiscussion,
}: {
  workspaceId: number;
  channel: string;
  kind?: PostKind;
  parent?: WorkspacePost;
  onThread?: (post: WorkspacePost) => void;
  onAiThread?: (post: WorkspacePost) => void;
  onNewDiscussion?: () => void;
}) {
  const { t, formatDate, language } = useI18n();
  const [posts, setPosts] = useState<WorkspacePost[]>([]);
  const [body, setBody] = useState('');
  const [loading, setLoading] = useState(true);
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState('');
  const [hasMore, setHasMore] = useState(false);
  const feed = useRef<HTMLDivElement>(null);
  const composer = useRef<HTMLTextAreaElement>(null);
  const stickToBottom = useRef(true);
  const mounted = useRef(true);
  const mutating = useRef(false);
  const fetching = useRef(false);
  const firstLoad = useRef(true);
  const revision = useRef(0);
  const parentId = parent?.id;

  useEffect(() => {
    mounted.current = true;
    if (parentId) composer.current?.focus();
    const refresh = async () => {
      if (fetching.current || mutating.current || document.hidden) return;
      fetching.current = true;
      const startedAt = revision.current;
      try {
        const items = await api.listWorkspacePosts(
          workspaceId,
          parentId,
          undefined,
          kind,
        );
        if (!mounted.current || startedAt !== revision.current) return;
        setPosts((previous) => {
          // O(n) time/space: preserve older pages; replace the refreshed window, including deletions.
          const oldest = items.at(-1)?.id ?? 0;
          const older =
            items.length === PAGE_SIZE
              ? previous.filter((item) => item.id < oldest)
              : [];
          return [...items, ...older];
        });
        if (firstLoad.current || items.length < PAGE_SIZE)
          setHasMore(items.length === PAGE_SIZE);
        firstLoad.current = false;
        setError('');
      } catch (err) {
        if (mounted.current)
          setError(
            errorMessage(err, 'Could not load messages.'),
          );
      } finally {
        fetching.current = false;
        if (mounted.current) setLoading(false);
      }
    };
    void refresh();
    const timer = window.setInterval(refresh, 10000);
    document.addEventListener('visibilitychange', refresh);
    return () => {
      mounted.current = false;
      window.clearInterval(timer);
      document.removeEventListener('visibilitychange', refresh);
    };
    // Each channel/thread remounts this component; polling must not restart on each message.
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [workspaceId, parentId, kind]);

  useEffect(() => {
    if (stickToBottom.current && feed.current)
      feed.current.scrollTop = feed.current.scrollHeight;
  }, [posts, loading, busy]);

  async function run(action: () => Promise<void>) {
    if (mutating.current) return;
    revision.current += 1;
    mutating.current = true;
    setBusy(true);
    setError('');
    try {
      await action();
    } catch (err) {
      if (mounted.current)
        setError(errorMessage(err, t('discussion.failed')));
    } finally {
      mutating.current = false;
      if (mounted.current) {
        setBusy(false);
        composer.current?.focus();
      }
    }
  }

  function submit(event: FormEvent) {
    event.preventDefault();
    if (!body.trim() || busy) return;
    void run(async () => {
      const post = await api.createWorkspacePost(workspaceId, {
        body: body.trim(),
        kind: kind || 'update',
        parent_id: parentId,
      });
      if (!mounted.current) return;
      stickToBottom.current = true;
      setPosts((items) => [
        post,
        ...items.filter((item) => item.id !== post.id),
      ]);
      setBody('');
      if (post.kind === 'ai_thread') {
        onAiThread?.(post);
        onThread?.(post);
      } else if (parent?.kind === 'ai_thread') {
        const replies = await api.listWorkspacePosts(workspaceId, parentId);
        if (mounted.current) setPosts(replies);
      }
    });
  }

  const chronological = [...posts].reverse();
  const message = (post: WorkspacePost, original = false) => (
    <article
      key={post.id}
      className={`chat-message ${post.kind === 'ai_error' ? 'message-failed' : ''}`}
    >
      <span
        className={`chat-avatar ${post.kind === 'ai' || post.kind === 'ai_error' ? 'bot-avatar' : ''}`}
      >
        {post.kind === 'ai' || post.kind === 'ai_error' ? 'IL' : post.author_name[0]?.toUpperCase()}
      </span>
      <div className="message-content">
        <div className="message-byline">
          <strong>{post.author_name}</strong>
          {(post.kind === 'ai' || post.kind === 'ai_error') && <span className="bot-tag">APP</span>}
          <time dateTime={post.created_at} title={formatDate(post.created_at)}>
            {new Date(post.created_at).toLocaleTimeString(language, {
              hour: '2-digit',
              minute: '2-digit',
            })}
          </time>
          {post.resolved && (
            <span className="resolved-tag">
              <Check size={12} />
              {t('discussion.resolved')}
            </span>
          )}
        </div>
        <p className="message-text">
          {post.kind === 'ai_error'
            ? t('discussion.aiFailed')
            : post.body
                .split(/(#ilmai\b)/gi)
                .map((part, i) =>
                  /^#ilmai$/i.test(part) ? <mark key={i}>{part}</mark> : part,
                )}
        </p>
        {!original && (
          <div className="message-actions">
            {(!parentId || post.kind === 'ai_thread') && (
              <button onClick={() => onThread?.(post)} className="thread-link">
                <MessageSquare size={14} />
                {t(post.kind === 'ai_thread' ? 'community.openAiThread' : 'community.openThread')}
              </button>
            )}
            {post.can_manage && (
              <>
                {!parentId && post.kind === 'question' && (
                  <button
                    disabled={busy}
                    title={t(
                      post.resolved
                        ? 'discussion.reopen'
                        : 'discussion.resolve',
                    )}
                    onClick={() =>
                      void run(async () => {
                        const updated = await api.resolveWorkspacePost(
                          workspaceId,
                          post.id,
                          !post.resolved,
                        );
                        if (mounted.current)
                          setPosts((items) =>
                            items.map((item) =>
                              item.id === post.id ? updated : item,
                            ),
                          );
                      })
                    }
                  >
                    {t(
                      post.resolved
                        ? 'discussion.reopen'
                        : 'discussion.resolve',
                    )}
                  </button>
                )}
                <button
                  disabled={busy}
                  title={t('discussion.delete')}
                  aria-label={`${t('discussion.delete')}: ${post.author_name}`}
                  onClick={() => {
                    if (!window.confirm(t('discussion.deleteConfirm'))) return;
                    void run(async () => {
                      await api.deleteWorkspacePost(workspaceId, post.id);
                      if (mounted.current) {
                        setPosts((items) =>
                          items.filter((item) => item.id !== post.id),
                        );
                      }
                    });
                  }}
                >
                  <Trash2 size={13} />
                </button>
              </>
            )}
          </div>
        )}
      </div>
    </article>
  );

  return (
    <div className="chat-timeline">
      <div className="message-toolbar">
        <span>
          {parent ? t('community.threadHint') : t('community.channelHint')}
        </span>
        <button
          className="chat-icon"
          disabled={busy || loading}
          title={t('discussion.refresh')}
          aria-label={t('discussion.refresh')}
          onClick={() =>
            void run(async () => {
              const items = await api.listWorkspacePosts(
                workspaceId,
                parentId,
                undefined,
                kind,
              );
              if (mounted.current) {
                setPosts(items);
                setHasMore(items.length === PAGE_SIZE);
                stickToBottom.current = true;
              }
            })
          }
        >
          <RefreshCw size={16} />
        </button>
      </div>
      <div
        className="message-feed"
        ref={feed}
        onScroll={() => {
          const el = feed.current;
          if (el)
            stickToBottom.current =
              el.scrollHeight - el.scrollTop - el.clientHeight < 90;
        }}
      >
        {parent ? (
          <div className="thread-original">{message(parent, true)}</div>
        ) : (
          <div className="channel-welcome">
            <span className="welcome-hash">
              <Hash size={34} />
            </span>
            <h2>{t('community.welcome', { channel })}</h2>
            <p>{t('community.chooseDiscussion')}</p>
            {onNewDiscussion && (
              <button className="welcome-action" onClick={onNewDiscussion}>
                <Plus size={18} />
                {t('community.newDiscussion')}
              </button>
            )}
          </div>
        )}
        {loading && (
          <p className="chat-status" role="status">
            {t('discussion.loading')}
          </p>
        )}
        {hasMore && (
          <button
            className="older-messages"
            disabled={busy}
            onClick={() =>
              void run(async () => {
                const height = feed.current?.scrollHeight || 0;
                const top = feed.current?.scrollTop || 0;
                const items = await api.listWorkspacePosts(
                  workspaceId,
                  parentId,
                  posts.at(-1)?.id,
                  kind,
                );
                if (!mounted.current) return;
                stickToBottom.current = false;
                setPosts((previous) => [
                  ...previous,
                  ...items.filter(
                    (item) => !previous.some((old) => old.id === item.id),
                  ),
                ]);
                setHasMore(items.length === PAGE_SIZE);
                requestAnimationFrame(() => {
                  if (feed.current)
                    feed.current.scrollTop =
                      top + feed.current.scrollHeight - height;
                });
              })
            }
          >
            {t('discussion.older')}
          </button>
        )}
        {chronological.map((post, index) => (
          <div key={post.id}>
            {(index === 0 ||
              formatDate(chronological[index - 1].created_at) !==
                formatDate(post.created_at)) && (
              <div className="message-date">
                <span>{formatDate(post.created_at)}</span>
              </div>
            )}
            {message(post)}
          </div>
        ))}
        {!loading && !posts.length && parent && (
          <p className="chat-status">{t('discussion.noReplies')}</p>
        )}
      </div>
      {parent && (parent.kind === 'topic' || parent.kind === 'ai_thread') && <div className="composer-area">
        {error && (
          <p role="alert" className="chat-error">
            {error}
          </p>
        )}
        {busy && (
          <p role="status" className="chat-status">
            {t(
              parent.kind === 'ai_thread' || ILMAI_MENTION.test(body)
                ? 'discussion.aiThinking'
                : 'discussion.saving',
            )}
          </p>
        )}
        {parent.kind === 'topic' && (
          <button
            type="button"
            className="ask-ai"
            onClick={() => {
              setBody((value) => ILMAI_MENTION.test(value) ? value : `#ilmai ${value}`);
              requestAnimationFrame(() => composer.current?.focus());
            }}
          >
            <Sparkles size={15} />
            {t('wsd.askAI')}
          </button>
        )}
        <form className="chat-composer" onSubmit={submit}>
          <textarea
            ref={composer}
            aria-label={
              parent
                ? t('discussion.replyPrompt')
                : t('community.message', { channel })
            }
            placeholder={
              parent
                ? t('discussion.replyPrompt')
                : t('community.message', { channel })
            }
            value={body}
            onChange={(event) => setBody(event.target.value)}
            onKeyDown={(event) => {
              if (
                event.key === 'Enter' &&
                !event.shiftKey &&
                !event.nativeEvent.isComposing &&
                window.matchMedia('(min-width: 768px)').matches
              ) {
                event.preventDefault();
                event.currentTarget.form?.requestSubmit();
              }
            }}
            rows={1}
            maxLength={4000}
            required
            disabled={busy}
          />
          <button
            type="submit"
            className="send-message"
            disabled={busy || loading || !body.trim()}
            aria-label={t('discussion.reply')}
          >
            <Send size={19} />
          </button>
        </form>
        <p className="composer-hint">
          {t(parent.kind === 'ai_thread' ? 'community.aiConversationHint' : 'community.composerHint')}{' '}
          <span>{t('community.keyboardHint')}</span>
        </p>
        <details className="ai-context-note">
          <summary>{t('community.aiPrivacy')}</summary>
          <p>{t('discussion.aiHint')}</p>
        </details>
      </div>}
      {parent && parent.kind !== 'topic' && parent.kind !== 'ai_thread' && (
        <p className="chat-status">{t('community.archivedDiscussion')}</p>
      )}
    </div>
  );
}
