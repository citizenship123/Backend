'use client';

import { ChangeEvent, FormEvent, useEffect, useRef, useState } from 'react';
import {
  CornerDownRight,
  FileText,
  Paperclip,
  RefreshCw,
  Reply,
  Send,
  Sparkles,
  Trash2,
  X,
} from 'lucide-react';
import { api, WorkspacePost } from '@/lib/api';
import { useI18n } from '@/components/i18n-provider';
import { errorMessage } from '@/lib/utils';
import { UPLOAD_ACCEPT } from '@/lib/uploads';
import {
  aiAnswerState,
  POLL_INTERVAL_MS,
  POLL_INTERVAL_WAITING_MS,
} from '@/lib/workspace-ai';

const PAGE_SIZE = 20;
const ILMAI_MENTION = /(?<![\w#])#ilmai\b/i;
const REPLY_EXCERPT_LENGTH = 160;

const isFromAi = (post: WorkspacePost) => post.kind === 'ai' || post.kind === 'ai_error';

/** The messages of one mini-group, with the composer underneath. */
export function WorkspaceDiscussion({
  workspaceId,
  miniGroup,
}: {
  workspaceId: number;
  miniGroup: WorkspacePost;
}) {
  return (
    <div className="chat-layout">
      <ChatTimeline key={miniGroup.id} workspaceId={workspaceId} parentId={miniGroup.id} />
    </div>
  );
}

function ChatTimeline({ workspaceId, parentId }: { workspaceId: number; parentId: number }) {
  const { t, formatDate, language } = useI18n();
  const [posts, setPosts] = useState<WorkspacePost[]>([]);
  const [body, setBody] = useState('');
  const [loading, setLoading] = useState(true);
  const [busy, setBusy] = useState(false);
  const [uploadingFile, setUploadingFile] = useState(false);
  const [error, setError] = useState('');
  const [hasMore, setHasMore] = useState(false);
  const [replyingTo, setReplyingTo] = useState<WorkspacePost | null>(null);
  const [highlightedId, setHighlightedId] = useState<number | null>(null);
  const feed = useRef<HTMLDivElement>(null);
  const fileInput = useRef<HTMLInputElement>(null);
  const composer = useRef<HTMLTextAreaElement>(null);
  const stickToBottom = useRef(true);
  const mounted = useRef(true);
  const mutating = useRef(false);
  const fetching = useRef(false);
  const firstLoad = useRef(true);
  const revision = useRef(0);
  // Which messages Ilm AI has answered, so unanswered questions can show progress.
  const answeredIds = new Set(
    posts.filter(isFromAi).map((post) => post.reply_to_id),
  );
  const waitingForAi = posts.some(
    (post) => aiAnswerState(post, answeredIds.has(post.id)) === 'waiting',
  );

  useEffect(() => {
    mounted.current = true;
    composer.current?.focus();
    const refresh = async () => {
      if (fetching.current || mutating.current || document.hidden) return;
      fetching.current = true;
      const startedAt = revision.current;
      try {
        const items = await api.listWorkspacePosts(workspaceId, parentId);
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
          setError(errorMessage(err, t('discussion.loadFailed')));
      } finally {
        fetching.current = false;
        if (mounted.current) setLoading(false);
      }
    };
    void refresh();
    // Check more often while an AI answer is due, so it appears soon after it is written.
    const timer = window.setInterval(
      refresh,
      waitingForAi ? POLL_INTERVAL_WAITING_MS : POLL_INTERVAL_MS,
    );
    document.addEventListener('visibilitychange', refresh);
    return () => {
      mounted.current = false;
      window.clearInterval(timer);
      document.removeEventListener('visibilitychange', refresh);
    };
    // Each mini-group remounts this component; polling must not restart on each message.
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [workspaceId, parentId, waitingForAi]);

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
        kind: 'update',
        parent_id: parentId,
        reply_to_id: replyingTo?.id,
      });
      if (!mounted.current) return;
      stickToBottom.current = true;
      setPosts((items) => [
        post,
        ...items.filter((item) => item.id !== post.id),
      ]);
      setBody('');
      setReplyingTo(null);
    });
  }

  // Post a file into this mini-group; whatever is typed goes along as its message.
  function attachFile(event: ChangeEvent<HTMLInputElement>) {
    const file = event.target.files?.[0];
    event.target.value = ''; // let the same file be chosen again after a failure
    if (!file || busy) return;
    setUploadingFile(true);
    void run(async () => {
      const post = await api.uploadWorkspacePostFile(
        workspaceId,
        parentId,
        file,
        body.trim() || undefined,
        replyingTo?.id,
      );
      if (!mounted.current) return;
      stickToBottom.current = true;
      setPosts((items) => [post, ...items.filter((item) => item.id !== post.id)]);
      setBody('');
      setReplyingTo(null);
    }).finally(() => {
      if (mounted.current) setUploadingFile(false);
    });
  }

  async function openAttachment(documentId: number) {
    try {
      const url = URL.createObjectURL(await api.getDocumentFile(documentId));
      window.open(url, '_blank', 'noopener');
      // Give the new tab time to load the blob before revoking.
      setTimeout(() => URL.revokeObjectURL(url), 60_000);
    } catch (err) {
      if (mounted.current) setError(errorMessage(err, t('docs.openFailed')));
    }
  }

  function startReply(post: WorkspacePost) {
    setReplyingTo(post);
    requestAnimationFrame(() => composer.current?.focus());
  }

  // Scroll to the quoted message, if it is loaded, and flash it.
  function showOriginal(postId: number) {
    const target = feed.current?.querySelector<HTMLElement>(`[data-post-id="${postId}"]`);
    if (!target) return;
    stickToBottom.current = false;
    target.scrollIntoView({ behavior: 'smooth', block: 'center' });
    setHighlightedId(postId);
    window.setTimeout(() => {
      if (mounted.current)
        setHighlightedId((current) => (current === postId ? null : current));
    }, 1600);
  }

  const chronological = [...posts].reverse();
  const message = (post: WorkspacePost) => {
    const fromAi = isFromAi(post);
    const aiState = aiAnswerState(post, answeredIds.has(post.id));
    return (
    <article
      key={post.id}
      data-post-id={post.id}
      className={`chat-message ${post.kind === 'ai_error' ? 'message-failed' : ''} ${
        highlightedId === post.id ? 'message-highlighted' : ''
      }`}
    >
      <span className={`chat-avatar ${fromAi ? 'bot-avatar' : ''}`}>
        {fromAi ? 'IL' : post.author_name[0]?.toUpperCase()}
      </span>
      <div className="message-content">
        <div className="message-byline">
          <strong>{post.author_name}</strong>
          {fromAi && <span className="bot-tag">APP</span>}
          <time dateTime={post.created_at} title={formatDate(post.created_at)}>
            {new Date(post.created_at).toLocaleTimeString(language, {
              hour: '2-digit',
              minute: '2-digit',
            })}
          </time>
        </div>
        {post.reply_to_id && post.reply_to_author && (
          <button
            type="button"
            className="reply-quote"
            title={t('discussion.showOriginal')}
            onClick={() => showOriginal(post.reply_to_id!)}
          >
            <CornerDownRight size={13} aria-hidden="true" />
            <span>
              <strong>
                {t(fromAi ? 'community.aiReplyingTo' : 'discussion.replyingTo', {
                  name: post.reply_to_author,
                })}
              </strong>
              {post.reply_to_excerpt ? ` · ${post.reply_to_excerpt}` : ''}
            </span>
          </button>
        )}
        <p className="message-text">
          {post.kind === 'ai_error'
            ? t('discussion.aiFailed')
            : post.body
                .split(/(#ilmai\b)/gi)
                .map((part, i) =>
                  /^#ilmai$/i.test(part) ? <mark key={i}>{part}</mark> : part,
                )}
        </p>
        {post.attachment && (
          <button
            type="button"
            className="message-attachment"
            title={t('wsd.material.open')}
            onClick={() => void openAttachment(post.attachment!.id)}
          >
            <FileText size={16} aria-hidden="true" />
            <span>{post.attachment.original_filename}</span>
          </button>
        )}
        {aiState === 'waiting' && (
          <p className="ai-pending" role="status">
            <Sparkles size={13} aria-hidden="true" />
            {t('discussion.aiThinking')}
          </p>
        )}
        {aiState === 'missing' && <p className="ai-pending">{t('discussion.aiNoAnswer')}</p>}
        {(post.kind !== 'ai_error' || post.can_manage) && (
          <div className="message-actions">
            {post.kind !== 'ai_error' && (
              <button
                disabled={busy}
                title={t('discussion.replyTo')}
                aria-label={`${t('discussion.replyTo')}: ${post.author_name}`}
                onClick={() => startReply(post)}
              >
                <Reply size={13} />
              </button>
            )}
            {post.can_manage && (
              <button
                disabled={busy}
                title={t('discussion.delete')}
                aria-label={`${t('discussion.delete')}: ${post.author_name}`}
                onClick={() => {
                  if (!window.confirm(t('discussion.deleteConfirm'))) return;
                  void run(async () => {
                    await api.deleteWorkspacePost(workspaceId, post.id);
                    if (mounted.current) {
                      // Deleting a question also removes Ilm AI's answer to it;
                      // members' replies stay, without the quote.
                      setPosts((items) =>
                        items
                          .filter(
                            (item) =>
                              item.id !== post.id &&
                              !(isFromAi(item) && item.reply_to_id === post.id),
                          )
                          .map((item) =>
                            item.reply_to_id === post.id
                              ? {
                                  ...item,
                                  reply_to_id: null,
                                  reply_to_author: null,
                                  reply_to_excerpt: null,
                                }
                              : item,
                          ),
                      );
                      setReplyingTo((current) => (current?.id === post.id ? null : current));
                    }
                  });
                }}
              >
                <Trash2 size={13} />
              </button>
            )}
          </div>
        )}
      </div>
    </article>
    );
  };

  return (
    <div className="chat-timeline">
      <div className="message-toolbar">
        <span>{t('community.threadHint')}</span>
        <button
          className="chat-icon"
          disabled={busy || loading}
          title={t('discussion.refresh')}
          aria-label={t('discussion.refresh')}
          onClick={() =>
            void run(async () => {
              const items = await api.listWorkspacePosts(workspaceId, parentId);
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
        {!loading && !posts.length && (
          <p className="chat-status">{t('discussion.noReplies')}</p>
        )}
      </div>
      <div className="composer-area">
        {error && (
          <p role="alert" className="chat-error">
            {error}
          </p>
        )}
        {busy && (
          <p role="status" className="chat-status">
            {t(uploadingFile ? 'community.uploadingFile' : 'discussion.saving')}
          </p>
        )}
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
        {replyingTo && (
          <div className="composer-reply">
            <CornerDownRight size={14} aria-hidden="true" />
            <span>
              <strong>{t('discussion.replyingTo', { name: replyingTo.author_name })}</strong>
              {` · ${replyingTo.body.slice(0, REPLY_EXCERPT_LENGTH)}`}
            </span>
            <button
              type="button"
              title={t('discussion.cancelReply')}
              aria-label={t('discussion.cancelReply')}
              onClick={() => {
                setReplyingTo(null);
                composer.current?.focus();
              }}
            >
              <X size={14} />
            </button>
          </div>
        )}
        <form className="chat-composer" onSubmit={submit}>
          <input
            ref={fileInput}
            type="file"
            accept={UPLOAD_ACCEPT}
            hidden
            onChange={attachFile}
          />
          <button
            type="button"
            className="attach-file"
            disabled={busy || loading}
            title={t('community.attach')}
            aria-label={t('community.attach')}
            onClick={() => fileInput.current?.click()}
          >
            <Paperclip size={18} />
          </button>
          <textarea
            ref={composer}
            aria-label={t('discussion.replyPrompt')}
            placeholder={t('discussion.replyPrompt')}
            value={body}
            onChange={(event) => setBody(event.target.value)}
            onKeyDown={(event) => {
              if (event.key === 'Escape' && replyingTo) {
                event.preventDefault();
                setReplyingTo(null);
                return;
              }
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
          {t('community.composerHint')}{' '}
          <span>{t('community.keyboardHint')}</span>
        </p>
        <details className="ai-context-note">
          <summary>{t('community.aiPrivacy')}</summary>
          <p>{t('discussion.aiHint')}</p>
          <p>{t('community.fileHint')}</p>
        </details>
      </div>
    </div>
  );
}
