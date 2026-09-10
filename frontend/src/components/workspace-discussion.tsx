'use client';

import { FormEvent, useEffect, useState } from 'react';
import { api, PostKind, WorkspacePost } from '@/lib/api';
import { useI18n } from '@/components/i18n-provider';
import { Card, PrimaryButton, SecondaryButton } from '@/components/ui';

const PAGE_SIZE = 20;
const ILMAI_MENTION = /(?<![\w#])#ilmai\b/i;

export function WorkspaceDiscussion({ workspaceId }: { workspaceId: number }) {
  const { t } = useI18n();
  return (
    <Card className="p-5 sm:p-6">
      <h2 className="font-serif text-lg font-medium">{t('discussion.title')}</h2>
      <p className="mt-1 mb-5 text-sm text-muted-foreground">{t('discussion.intro')}</p>
      <PostList workspaceId={workspaceId} />
    </Card>
  );
}

function PostList({ workspaceId, parentId }: { workspaceId: number; parentId?: number }) {
  const { t, formatDate } = useI18n();
  const [posts, setPosts] = useState<WorkspacePost[]>([]);
  const [body, setBody] = useState('');
  const [kind, setKind] = useState<PostKind>('question');
  const [loading, setLoading] = useState(true);
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState('');
  const [hasMore, setHasMore] = useState(false);
  const [expanded, setExpanded] = useState<number | null>(null);

  useEffect(() => {
    let active = true;
    api.listWorkspacePosts(workspaceId, parentId).then((items) => {
      if (!active) return;
      setPosts(items);
      setHasMore(items.length === PAGE_SIZE);
    }).catch((err: unknown) => {
      if (active) setError(err instanceof Error ? err.message : 'Could not load discussions.');
    }).finally(() => { if (active) setLoading(false); });
    return () => { active = false; };
  }, [workspaceId, parentId]);

  async function run(action: () => Promise<void>) {
    setBusy(true);
    setError('');
    try { await action(); }
    catch (err) { setError(err instanceof Error ? err.message : t('discussion.failed')); }
    finally { setBusy(false); }
  }

  function submit(event: FormEvent) {
    event.preventDefault();
    if (!body.trim() || busy) return;
    void run(async () => {
      const post = await api.createWorkspacePost(workspaceId, { body: body.trim(), kind, parent_id: parentId });
      setPosts((items) => [post, ...items]);
      setBody('');
      if (ILMAI_MENTION.test(post.body)) {
        if (parentId === undefined) setExpanded(post.id);
        else {
          const replies = await api.listWorkspacePosts(workspaceId, parentId);
          setPosts(replies);
          setHasMore(replies.length === PAGE_SIZE);
        }
      }
    });
  }

  return (
    <div className="space-y-4">
      <form onSubmit={submit} className="space-y-3">
        {parentId === undefined && (
          <label className="flex items-center gap-3 text-sm">
            {t('discussion.type')}
            <select value={kind} onChange={(e) => setKind(e.target.value as PostKind)} className="rounded-lg border bg-background p-2" disabled={busy}>
              <option value="question">{t('discussion.question')}</option>
              <option value="project">{t('discussion.project')}</option>
              <option value="update">{t('discussion.update')}</option>
            </select>
          </label>
        )}
        <label className="block space-y-2 text-sm font-medium">
          <span>{t(parentId === undefined ? 'discussion.prompt' : 'discussion.replyPrompt')}</span>
          <textarea value={body} onChange={(e) => setBody(e.target.value)} required maxLength={4000} rows={3} disabled={busy}
            className="block w-full resize-y rounded-lg border bg-background p-3 font-normal outline-none focus:ring-2 focus:ring-primary/40" />
        </label>
        <p className="text-xs text-muted-foreground">{t('discussion.aiHint')}</p>
        <PrimaryButton type="submit" disabled={busy || loading || !body.trim()}>
          {t(busy && ILMAI_MENTION.test(body) ? 'discussion.aiThinking' : busy ? 'discussion.saving' : parentId === undefined ? 'discussion.post' : 'discussion.reply')}
        </PrimaryButton>
      </form>
      {error && <p role="alert" className="text-sm text-red-600 dark:text-red-400">{error}</p>}
      {loading ? <p role="status" className="text-sm text-muted-foreground">{t('discussion.loading')}</p> : (
        <>
          {!posts.length && !error && <p className="py-4 text-sm text-muted-foreground">{t(parentId === undefined ? 'discussion.empty' : 'discussion.noReplies')}</p>}
          <div className="space-y-3">
            {posts.map((post) => (
              <article key={post.id} className="min-w-0 rounded-lg border p-4">
                <div className="flex flex-wrap items-center gap-2 text-xs text-muted-foreground">
                  <span className="font-semibold text-foreground">{post.author_name}</span>
                  {(post.kind === 'ai' || post.kind === 'ai_error') && <span className="rounded bg-primary/10 px-2 py-0.5 text-primary">{t('discussion.aiLabel')}</span>}
                  <time dateTime={post.created_at}>{formatDate(post.created_at)}</time>
                  {parentId === undefined && <span>{t(`discussion.${post.kind}`)}</span>}
                  {post.resolved && <span className="font-medium text-primary">{t('discussion.resolved')}</span>}
                </div>
                <p className="mt-3 whitespace-pre-wrap break-words text-sm leading-6 [overflow-wrap:anywhere]">{post.kind === 'ai_error' ? t('discussion.aiFailed') : post.body}</p>
                <div className="mt-3 flex flex-wrap items-center gap-3">
                  {parentId === undefined && <button type="button" aria-expanded={expanded === post.id} onClick={() => setExpanded(expanded === post.id ? null : post.id)} className="text-sm font-medium text-primary">{t(expanded === post.id ? 'discussion.hideReplies' : 'discussion.replies')}</button>}
                  {post.can_manage && <>
                    {parentId === undefined && post.kind === 'question' && <button type="button" disabled={busy} className="text-xs text-muted-foreground hover:text-foreground disabled:opacity-50" onClick={() => void run(async () => {
                      const updated = await api.resolveWorkspacePost(workspaceId, post.id, !post.resolved);
                      setPosts((items) => items.map((item) => item.id === post.id ? updated : item));
                    })}>{t(post.resolved ? 'discussion.reopen' : 'discussion.resolve')}</button>}
                    <button type="button" disabled={busy} className="text-xs text-muted-foreground hover:text-red-600 disabled:opacity-50" onClick={() => {
                      if (!window.confirm(t('discussion.deleteConfirm'))) return;
                      void run(async () => {
                        await api.deleteWorkspacePost(workspaceId, post.id);
                        setPosts((items) => items.filter((item) => item.id !== post.id));
                      });
                    }}>{t('discussion.delete')}</button>
                  </>}
                </div>
                {parentId === undefined && expanded === post.id && <div className="mt-4 border-t pt-4"><PostList workspaceId={workspaceId} parentId={post.id} /></div>}
              </article>
            ))}
          </div>
          <div className="flex flex-wrap gap-2">
            <SecondaryButton disabled={busy} onClick={() => void run(async () => {
              const items = await api.listWorkspacePosts(workspaceId, parentId);
              setPosts(items);
              setHasMore(items.length === PAGE_SIZE);
            })}>{t('discussion.refresh')}</SecondaryButton>
            {hasMore && <SecondaryButton disabled={busy} onClick={() => void run(async () => {
              const items = await api.listWorkspacePosts(workspaceId, parentId, posts[posts.length - 1]?.id);
              setPosts((previous) => [...previous, ...items]);
              setHasMore(items.length === PAGE_SIZE);
            })}>{t('discussion.older')}</SecondaryButton>}
          </div>
        </>
      )}
    </div>
  );
}
