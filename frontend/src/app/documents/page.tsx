'use client';

import { useCallback, useEffect, useMemo, useState } from 'react';
import Link from 'next/link';
import {
  FileText,
  FolderOpen,
  Loader2,
  Pencil,
  Plus,
  Share2,
  Trash2,
  Users,
} from 'lucide-react';
import { AppShell } from '@/components/app-shell';
import {
  Badge,
  Card,
  EmptyState,
  PrimaryButton,
  SecondaryButton,
  Skeleton,
  StatusBadge,
} from '@/components/ui';
import { api, Workspace } from '@/lib/api';
import { useI18n } from '@/components/i18n-provider';

interface Doc {
  id: number;
  title: string;
  original_filename: string;
  file_type: string;
  file_size: number;
  status: string;
  topic?: string | null;
  description?: string | null;
  total_chunks: number;
  created_at: string;
  /** Uploader. Differs from the signed-in user for workspace-shared documents. */
  owner_id: number;
  workspace_id?: number | null;
  workspace_name?: string | null;
}

const UNCATEGORIZED = 'Uncategorized';

function formatSize(bytes: number) {
  if (bytes >= 1024 * 1024) return `${(bytes / 1024 / 1024).toFixed(1)} MB`;
  if (bytes >= 1024) return `${Math.round(bytes / 1024)} KB`;
  return `${bytes} B`;
}

export default function DocumentsPage() {
  const { t, formatDate } = useI18n();
  const [documents, setDocuments] = useState<Doc[]>([]);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);
  const [activeTopic, setActiveTopic] = useState<string>('all');
  const [editingId, setEditingId] = useState<number | null>(null);
  const [editTopic, setEditTopic] = useState('');
  const [savingId, setSavingId] = useState<number | null>(null);
  const [deletingId, setDeletingId] = useState<number | null>(null);
  const [confirmDeleteId, setConfirmDeleteId] = useState<number | null>(null);
  const [openingId, setOpeningId] = useState<number | null>(null);
  const [myUserId, setMyUserId] = useState<number | null>(null);
  const [workspaces, setWorkspaces] = useState<Workspace[]>([]);
  const [sharingId, setSharingId] = useState<number | null>(null);
  const [sharePending, setSharePending] = useState(false);

  const load = useCallback(async () => {
    try {
      const docs = (await api.listDocuments({ limit: 100 })) as Doc[];
      setDocuments(docs);
      setError(null);
    } catch (e) {
      setError(e instanceof Error ? e.message : t('docs.loadFailed'));
    } finally {
      setLoading(false);
    }
  }, [t]);

  useEffect(() => {
    void load();
    // Who am I, and where could I share? Both fail quietly — the library still
    // works without them, it just cannot offer the sharing controls.
    api
      .getCurrentUser()
      .then((u) => setMyUserId(u.id))
      .catch(() => setMyUserId(null));
    api
      .listWorkspaces()
      .then(setWorkspaces)
      .catch(() => setWorkspaces([]));
  }, [load]);

  const isMine = (doc: Doc) => myUserId === null || doc.owner_id === myUserId;

  const share = async (doc: Doc, workspaceId: number) => {
    setSharePending(true);
    try {
      await api.shareDocumentToWorkspace(workspaceId, doc.id);
      setSharingId(null);
      await load();
    } catch (e) {
      setError(e instanceof Error ? e.message : t('docs.shareFailed'));
    } finally {
      setSharePending(false);
    }
  };

  const unshare = async (doc: Doc) => {
    if (!doc.workspace_id) return;
    setSharePending(true);
    try {
      await api.unshareDocumentFromWorkspace(doc.workspace_id, doc.id);
      await load();
    } catch (e) {
      setError(e instanceof Error ? e.message : t('docs.unshareFailed'));
    } finally {
      setSharePending(false);
    }
  };

  const topics = useMemo(() => {
    const counts = new Map<string, number>();
    for (const doc of documents) {
      const key = doc.topic?.trim() || UNCATEGORIZED;
      counts.set(key, (counts.get(key) || 0) + 1);
    }
    return Array.from(counts.entries()).sort((a, b) => a[0].localeCompare(b[0]));
  }, [documents]);

  const visible = useMemo(
    () =>
      activeTopic === 'all'
        ? documents
        : documents.filter((d) => (d.topic?.trim() || UNCATEGORIZED) === activeTopic),
    [documents, activeTopic]
  );

  const saveTopic = async (doc: Doc) => {
    setSavingId(doc.id);
    try {
      await api.updateDocument(doc.id, { topic: editTopic });
      setEditingId(null);
      await load();
    } catch (e) {
      setError(e instanceof Error ? e.message : t('docs.updateFailed'));
    } finally {
      setSavingId(null);
    }
  };

  const remove = async (doc: Doc) => {
    setDeletingId(doc.id);
    try {
      await api.deleteDocument(doc.id);
      setConfirmDeleteId(null);
      await load();
    } catch (e) {
      setError(e instanceof Error ? e.message : t('docs.deleteFailed'));
    } finally {
      setDeletingId(null);
    }
  };

  const openFile = async (doc: Doc) => {
    setOpeningId(doc.id);
    setError('');
    try {
      const blob = await api.getDocumentFile(doc.id);
      const url = URL.createObjectURL(blob);
      window.open(url, '_blank', 'noopener');
      // Give the new tab time to load the blob before revoking
      setTimeout(() => URL.revokeObjectURL(url), 60_000);
    } catch (e) {
      setError(e instanceof Error ? e.message : t('docs.openFailed'));
    } finally {
      setOpeningId(null);
    }
  };

  return (
    <AppShell
      title={t('docs.title')}
      actions={
        <Link href="/documents/upload">
          <PrimaryButton>
            <Plus className="h-4 w-4" aria-hidden /> {t('action.upload')}
          </PrimaryButton>
        </Link>
      }
    >
      {error && (
        <div className="mb-4 rounded-lg border border-destructive/30 bg-destructive/10 px-4 py-3 text-sm text-destructive">
          {error}
        </div>
      )}

      {loading ? (
        <div className="space-y-3">
          <Skeleton className="h-9 w-64" />
          <Skeleton className="h-24 w-full" />
          <Skeleton className="h-24 w-full" />
          <Skeleton className="h-24 w-full" />
        </div>
      ) : documents.length === 0 ? (
        <EmptyState
          icon={FileText}
          title={t('docs.emptyTitle')}
          description={t('docs.emptyDescription')}
          action={
            <Link href="/documents/upload">
              <PrimaryButton>
                <Plus className="h-4 w-4" aria-hidden /> {t('docs.uploadFirst')}
              </PrimaryButton>
            </Link>
          }
        />
      ) : (
        <>
          {/* Collection filter chips */}
          <div className="mb-5 flex flex-wrap items-center gap-2">
            <button
              onClick={() => setActiveTopic('all')}
              className={`rounded-full px-3.5 py-1.5 text-sm font-medium transition ${
                activeTopic === 'all'
                  ? 'bg-primary text-primary-foreground'
                  : 'bg-muted text-muted-foreground hover:text-foreground'
              }`}
            >
              {t('docs.all')} · {documents.length}
            </button>
            {topics.map(([topic, count]) => (
              <button
                key={topic}
                onClick={() => setActiveTopic(topic)}
                className={`inline-flex items-center gap-1.5 rounded-full px-3.5 py-1.5 text-sm font-medium transition ${
                  activeTopic === topic
                    ? 'bg-primary text-primary-foreground'
                    : 'bg-muted text-muted-foreground hover:text-foreground'
                }`}
              >
                <FolderOpen className="h-3.5 w-3.5" aria-hidden />
                {topic} · {count}
              </button>
            ))}
          </div>

          <div className="grid gap-3">
            {visible.map((doc) => (
              <Card key={doc.id} className="p-4 sm:p-5">
                <div className="flex flex-wrap items-start justify-between gap-3">
                  <div className="flex min-w-0 flex-1 items-start gap-3">
                    <button
                      onClick={() => void openFile(doc)}
                      disabled={openingId !== null}
                      title={t('docs.openOriginal')}
                      aria-label={`Open ${doc.title}`}
                      className="mt-0.5 flex h-10 w-10 shrink-0 items-center justify-center rounded-lg bg-primary/10 text-primary transition hover:bg-primary/20 disabled:opacity-60"
                    >
                      {openingId === doc.id ? (
                        <Loader2 className="h-5 w-5 animate-spin" aria-hidden />
                      ) : (
                        <FileText className="h-5 w-5" aria-hidden />
                      )}
                    </button>
                    <div className="min-w-0">
                      <button
                        onClick={() => void openFile(doc)}
                        disabled={openingId !== null}
                        title={t('docs.openOriginal')}
                        className="block max-w-full truncate text-left font-medium transition hover:text-primary hover:underline disabled:opacity-60"
                      >
                        {doc.title}
                      </button>
                      <p className="mt-0.5 truncate text-xs text-muted-foreground">
                        {doc.original_filename} · {doc.file_type.toUpperCase()} ·{' '}
                        {formatSize(doc.file_size)} · {t('docs.chunks', { count: doc.total_chunks })} ·{' '}
                        {formatDate(doc.created_at)}
                      </p>
                      <div className="mt-2 flex flex-wrap items-center gap-2">
                        <StatusBadge status={doc.status} />
                        {doc.workspace_name && (
                          <Badge tone="info">
                            <Users className="mr-1 h-3 w-3" aria-hidden />
                            {doc.workspace_name}
                          </Badge>
                        )}
                        {!isMine(doc) && <Badge>{t('docs.sharedWithYou')}</Badge>}
                        {editingId === doc.id ? (
                          <span className="flex items-center gap-1.5">
                            <input
                              autoFocus
                              value={editTopic}
                              onChange={(e) => setEditTopic(e.target.value)}
                              onKeyDown={(e) => {
                                if (e.key === 'Enter') void saveTopic(doc);
                                if (e.key === 'Escape') setEditingId(null);
                              }}
                              placeholder={t('docs.collectionPlaceholder')}
                              className="h-8 w-44 rounded-lg border bg-background px-2.5 text-xs outline-none transition focus:border-primary focus:ring-4 focus:ring-primary/10"
                            />
                            <SecondaryButton
                              className="h-8 px-2.5 py-0 text-xs"
                              onClick={() => void saveTopic(doc)}
                              disabled={savingId === doc.id}
                            >
                              {savingId === doc.id ? (
                                <Loader2 className="h-3 w-3 animate-spin" aria-hidden />
                              ) : (
                                t('docs.save')
                              )}
                            </SecondaryButton>
                          </span>
                        ) : isMine(doc) ? (
                          <button
                            onClick={() => {
                              setEditingId(doc.id);
                              setEditTopic(doc.topic || '');
                            }}
                            className="inline-flex items-center gap-1 rounded-full bg-muted px-2.5 py-0.5 text-xs font-medium text-muted-foreground transition hover:text-foreground"
                            title={t('docs.changeCollection')}
                          >
                            <FolderOpen className="h-3 w-3" aria-hidden />
                            {doc.topic || t('docs.addToCollection')}
                            <Pencil className="h-2.5 w-2.5 opacity-60" aria-hidden />
                          </button>
                        ) : (
                          doc.topic && (
                            <span className="inline-flex items-center gap-1 rounded-full bg-muted px-2.5 py-0.5 text-xs font-medium text-muted-foreground">
                              <FolderOpen className="h-3 w-3" aria-hidden />
                              {doc.topic}
                            </span>
                          )
                        )}
                      </div>
                    </div>
                  </div>
                  <div className="flex shrink-0 items-center gap-2">
                    {isMine(doc) && workspaces.length > 0 && (
                      doc.workspace_id ? (
                        <button
                          onClick={() => void unshare(doc)}
                          disabled={sharePending}
                          className="rounded-lg p-2 text-primary transition hover:bg-primary/10 disabled:opacity-50"
                          title={t('docs.stopSharing', { name: doc.workspace_name ?? t('docs.stopSharingGeneric') })}
                          aria-label={`Stop sharing ${doc.title}`}
                        >
                          <Share2 className="h-4 w-4" aria-hidden />
                        </button>
                      ) : sharingId === doc.id ? (
                        <div className="flex items-center gap-1">
                          <select
                            autoFocus
                            defaultValue=""
                            disabled={sharePending}
                            aria-label={`Share ${doc.title} with a workspace`}
                            onChange={(e) => {
                              const id = Number(e.target.value);
                              if (id) void share(doc, id);
                            }}
                            className="h-8 rounded-lg border bg-background px-2 text-xs outline-none focus:ring-2 focus:ring-primary/40"
                          >
                            <option value="" disabled>
                              {t('docs.shareWith')}
                            </option>
                            {workspaces.map((w) => (
                              <option key={w.id} value={w.id}>
                                {w.name}
                              </option>
                            ))}
                          </select>
                          <button
                            onClick={() => setSharingId(null)}
                            className="rounded-lg border bg-card px-2 py-1 text-xs font-medium transition hover:bg-accent"
                          >
                            {t('action.cancel')}
                          </button>
                        </div>
                      ) : (
                        <button
                          onClick={() => setSharingId(doc.id)}
                          className="rounded-lg p-2 text-muted-foreground transition hover:bg-muted hover:text-primary"
                          title={t('docs.shareWithWorkspace')}
                          aria-label={`Share ${doc.title} with a workspace`}
                        >
                          <Share2 className="h-4 w-4" aria-hidden />
                        </button>
                      )
                    )}
                    {!isMine(doc) ? null : confirmDeleteId === doc.id ? (
                      <>
                        <span className="text-xs text-muted-foreground">{t('docs.deleteQ')}</span>
                        <button
                          onClick={() => void remove(doc)}
                          disabled={deletingId === doc.id}
                          className="rounded-lg bg-destructive px-2.5 py-1.5 text-xs font-medium text-destructive-foreground transition hover:bg-destructive/90 disabled:opacity-50"
                        >
                          {deletingId === doc.id ? (
                            <Loader2 className="h-3.5 w-3.5 animate-spin" aria-hidden />
                          ) : (
                            t('docs.yes')
                          )}
                        </button>
                        <button
                          onClick={() => setConfirmDeleteId(null)}
                          className="rounded-lg border bg-card px-2.5 py-1.5 text-xs font-medium transition hover:bg-accent"
                        >
                          {t('docs.no')}
                        </button>
                      </>
                    ) : (
                      <button
                        onClick={() => setConfirmDeleteId(doc.id)}
                        className="rounded-lg p-2 text-muted-foreground transition hover:bg-destructive/10 hover:text-destructive"
                        title={t('docs.deleteDocument')}
                        aria-label={`Delete ${doc.title}`}
                      >
                        <Trash2 className="h-4 w-4" aria-hidden />
                      </button>
                    )}
                  </div>
                </div>
              </Card>
            ))}
          </div>
        </>
      )}
    </AppShell>
  );
}
