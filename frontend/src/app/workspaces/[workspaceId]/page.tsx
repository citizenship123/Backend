'use client';

import { useCallback, useEffect, useMemo, useState } from 'react';
import Link from 'next/link';
import { useParams, useRouter } from 'next/navigation';
import {
  ArrowLeft,
  BookOpenCheck,
  Check,
  Copy,
  FileText,
  Globe,
  Lock,
  LogOut,
  MessageSquareText,
  RefreshCw,
  Share2,
  Trash2,
  UserMinus,
  Users,
  X,
} from 'lucide-react';
import { WorkspaceDiscussion } from '@/components/workspace-discussion';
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
import { api, SharedDocument, WorkspaceDetail, WorkspaceRole } from '@/lib/api';

interface MyDocument {
  id: number;
  title?: string | null;
  original_filename: string;
  status: string;
}

const ROLE_TONE: Record<WorkspaceRole, 'success' | 'info' | 'default'> = {
  owner: 'success',
  admin: 'info',
  member: 'default',
};

export default function WorkspaceDetailPage() {
  const params = useParams();
  const router = useRouter();
  const workspaceId = Number(params?.workspaceId);

  const [workspace, setWorkspace] = useState<WorkspaceDetail | null>(null);
  const [documents, setDocuments] = useState<SharedDocument[]>([]);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);
  const [busy, setBusy] = useState(false);

  const [showShare, setShowShare] = useState(false);
  const [myDocuments, setMyDocuments] = useState<MyDocument[]>([]);
  const [copied, setCopied] = useState(false);

  const canManage = workspace?.my_role === 'owner' || workspace?.my_role === 'admin';
  const isOwner = workspace?.my_role === 'owner';

  const load = useCallback(async () => {
    if (!Number.isFinite(workspaceId)) return;
    try {
      const [detail, docs] = await Promise.all([
        api.getWorkspace(workspaceId),
        api.listWorkspaceDocuments(workspaceId),
      ]);
      setWorkspace(detail);
      setDocuments(docs);
      setError(null);
    } catch (err) {
      setError(err instanceof Error ? err.message : 'Could not load this workspace.');
    } finally {
      setLoading(false);
    }
  }, [workspaceId]);

  useEffect(() => {
    load();
  }, [load]);

  // Documents of mine that are not already in this workspace.
  const shareable = useMemo(() => {
    const shared = new Set(documents.map((d) => d.id));
    return myDocuments.filter((d) => !shared.has(d.id));
  }, [myDocuments, documents]);

  const openShare = async () => {
    setShowShare(true);
    try {
      const docs = (await api.listDocuments({ limit: 100 })) as MyDocument[];
      setMyDocuments(Array.isArray(docs) ? docs : []);
    } catch {
      setMyDocuments([]);
    }
  };

  const run = async (action: () => Promise<unknown>, after?: () => void) => {
    setBusy(true);
    setError(null);
    try {
      await action();
      if (after) after();
      else await load();
    } catch (err) {
      setError(err instanceof Error ? err.message : 'That did not work.');
    } finally {
      setBusy(false);
    }
  };

  const copyCode = async () => {
    if (!workspace?.join_code) return;
    try {
      await navigator.clipboard.writeText(workspace.join_code);
      setCopied(true);
      setTimeout(() => setCopied(false), 2000);
    } catch {
      // Clipboard can be blocked; the code is on screen to read either way.
    }
  };

  if (loading) {
    return (
      <AppShell title="Workspace">
        <div className="space-y-6">
          <Skeleton className="h-32" />
          <Skeleton className="h-64" />
        </div>
      </AppShell>
    );
  }

  if (!workspace) {
    return (
      <AppShell title="Workspace">
        <EmptyState
          icon={Users}
          title="Workspace not found"
          description={error ?? 'It may have been deleted, or you are no longer a member.'}
          action={
            <Link href="/workspaces">
              <PrimaryButton>Back to workspaces</PrimaryButton>
            </Link>
          }
        />
      </AppShell>
    );
  }

  return (
    <AppShell
      title={workspace.name}
      actions={
        <Link href="/workspaces">
          <SecondaryButton>
            <ArrowLeft className="h-4 w-4" />
            <span className="hidden sm:inline">All workspaces</span>
          </SecondaryButton>
        </Link>
      }
    >
      <div className="space-y-6">
        {error && (
          <Card className="border-red-500/30 p-4">
            <p className="text-sm text-red-600 dark:text-red-400">{error}</p>
          </Card>
        )}

        {/* Header */}
        <Card className="p-5 sm:p-6">
          <div className="flex flex-wrap items-start justify-between gap-3">
            <div className="min-w-0">
              <div className="flex flex-wrap items-center gap-2">
                <h1 className="font-serif text-xl font-semibold">{workspace.name}</h1>
                {workspace.visibility === 'public' ? (
                  <Badge tone="info">
                    <Globe className="mr-1 h-3 w-3" /> Public
                  </Badge>
                ) : (
                  <Badge>
                    <Lock className="mr-1 h-3 w-3" /> Private
                  </Badge>
                )}
                {workspace.my_role && (
                  <Badge tone={ROLE_TONE[workspace.my_role]}>{workspace.my_role}</Badge>
                )}
              </div>
              {workspace.subject && (
                <p className="mt-1 text-xs font-medium uppercase tracking-wide text-primary">
                  {workspace.subject}
                </p>
              )}
              {workspace.description && (
                <p className="mt-2 max-w-2xl text-sm text-muted-foreground">
                  {workspace.description}
                </p>
              )}
            </div>

            <div className="flex flex-wrap gap-2">
              <Link href="/chat">
                <SecondaryButton>
                  <MessageSquareText className="h-4 w-4" />
                  Ask the AI
                </SecondaryButton>
              </Link>
              <Link href="/quizzes/generate">
                <SecondaryButton>
                  <BookOpenCheck className="h-4 w-4" />
                  Quiz me
                </SecondaryButton>
              </Link>
            </div>
          </div>

          {documents.length > 0 && (
            <p className="mt-4 rounded-lg bg-muted/50 px-3 py-2.5 text-sm text-muted-foreground">
              Everything shared here is already part of your library — the AI companion,
              quizzes, and learning plans can all use it.
            </p>
          )}
        </Card>

        <WorkspaceDiscussion key={workspaceId} workspaceId={workspaceId} />

        {/* Join code — managers only */}
        {canManage && workspace.join_code && (
          <Card className="p-5 sm:p-6">
            <h2 className="font-serif text-lg font-medium">Invite people</h2>
            <p className="mt-1 text-sm text-muted-foreground">
              Share this code. Anyone with it can join — no email needed.
            </p>
            <div className="mt-3 flex flex-wrap items-center gap-2">
              <code className="rounded-lg border bg-muted px-4 py-2 font-mono text-lg tracking-[0.3em]">
                {workspace.join_code}
              </code>
              <SecondaryButton onClick={copyCode}>
                {copied ? <Check className="h-4 w-4" /> : <Copy className="h-4 w-4" />}
                {copied ? 'Copied' : 'Copy'}
              </SecondaryButton>
              <SecondaryButton
                disabled={busy}
                onClick={() => run(() => api.rotateWorkspaceJoinCode(workspaceId))}
              >
                <RefreshCw className="h-4 w-4" />
                New code
              </SecondaryButton>
            </div>
            <p className="mt-2 text-xs text-muted-foreground">
              Generating a new code stops the old one from working.
            </p>
          </Card>
        )}

        {/* Shared documents */}
        <Card className="p-5 sm:p-6">
          <div className="mb-4 flex flex-wrap items-center justify-between gap-2">
            <div className="flex items-center gap-2">
              <FileText className="h-4 w-4 text-primary" aria-hidden />
              <h2 className="font-serif text-lg font-medium">
                Shared material ({documents.length})
              </h2>
            </div>
            <PrimaryButton onClick={openShare}>
              <Share2 className="h-4 w-4" />
              Share a document
            </PrimaryButton>
          </div>

          {showShare && (
            <div className="mb-4 rounded-lg border p-4">
              <div className="mb-3 flex items-center justify-between">
                <h3 className="text-sm font-medium">Pick one of your documents</h3>
                <button
                  type="button"
                  onClick={() => setShowShare(false)}
                  aria-label="Close"
                  className="text-muted-foreground hover:text-foreground"
                >
                  <X className="h-4 w-4" />
                </button>
              </div>
              {shareable.length === 0 ? (
                <p className="text-sm text-muted-foreground">
                  Nothing left to share.{' '}
                  <Link href="/documents/upload" className="text-primary hover:underline">
                    Upload a document
                  </Link>{' '}
                  first.
                </p>
              ) : (
                <ul className="max-h-64 space-y-1 overflow-y-auto">
                  {shareable.map((doc) => (
                    <li key={doc.id}>
                      <button
                        type="button"
                        disabled={busy}
                        onClick={() =>
                          run(
                            () => api.shareDocumentToWorkspace(workspaceId, doc.id),
                            () => {
                              setShowShare(false);
                              load();
                            }
                          )
                        }
                        className="flex w-full items-center gap-2 rounded-lg px-3 py-2 text-left text-sm transition hover:bg-muted disabled:opacity-50"
                      >
                        <FileText className="h-4 w-4 shrink-0 text-muted-foreground" />
                        <span className="min-w-0 flex-1 truncate">
                          {doc.title || doc.original_filename}
                        </span>
                        <Share2 className="h-3.5 w-3.5 shrink-0 text-primary" />
                      </button>
                    </li>
                  ))}
                </ul>
              )}
            </div>
          )}

          {documents.length === 0 ? (
            <p className="py-6 text-center text-sm text-muted-foreground">
              Nothing shared yet. Add the first document and everyone here can start
              studying from it.
            </p>
          ) : (
            <ul className="divide-y">
              {documents.map((doc) => (
                <li key={doc.id} className="flex items-center gap-3 py-3">
                  <FileText className="h-4 w-4 shrink-0 text-muted-foreground" />
                  <div className="min-w-0 flex-1">
                    <p className="truncate text-sm font-medium">
                      {doc.title || doc.original_filename}
                    </p>
                    <p className="truncate text-xs text-muted-foreground">
                      {doc.is_mine ? 'Shared by you' : `Shared by ${doc.shared_by_name ?? 'a member'}`}
                      {doc.topic ? ` · ${doc.topic}` : ''}
                    </p>
                  </div>
                  <StatusBadge status={doc.status} />
                  {(doc.is_mine || canManage) && (
                    <button
                      type="button"
                      disabled={busy}
                      title="Remove from workspace"
                      aria-label={`Remove ${doc.title || doc.original_filename} from this workspace`}
                      onClick={() =>
                        run(() => api.unshareDocumentFromWorkspace(workspaceId, doc.id))
                      }
                      className="shrink-0 rounded-lg p-2 text-muted-foreground transition hover:bg-muted hover:text-red-600 disabled:opacity-50"
                    >
                      <X className="h-4 w-4" />
                    </button>
                  )}
                </li>
              ))}
            </ul>
          )}
        </Card>

        {/* Members */}
        <Card className="p-5 sm:p-6">
          <div className="mb-4 flex items-center gap-2">
            <Users className="h-4 w-4 text-primary" aria-hidden />
            <h2 className="font-serif text-lg font-medium">
              Members ({workspace.members.length})
            </h2>
          </div>

          <ul className="divide-y">
            {workspace.members.map((member) => (
              <li key={member.user_id} className="flex items-center gap-3 py-3">
                <span className="flex h-9 w-9 shrink-0 items-center justify-center rounded-full bg-primary text-sm font-semibold text-primary-foreground">
                  {(member.full_name || member.email || '?').charAt(0).toUpperCase()}
                </span>
                <div className="min-w-0 flex-1">
                  <p className="truncate text-sm font-medium">
                    {member.full_name || member.email || 'Member'}
                  </p>
                  <p className="truncate text-xs text-muted-foreground">
                    Joined {new Date(member.joined_at).toLocaleDateString()}
                  </p>
                </div>
                <Badge tone={ROLE_TONE[member.role]}>{member.role}</Badge>

                {canManage && member.role !== 'owner' && (
                  <div className="flex shrink-0 gap-1">
                    <button
                      type="button"
                      disabled={busy}
                      onClick={() =>
                        run(() =>
                          api.updateWorkspaceMemberRole(
                            workspaceId,
                            member.user_id,
                            member.role === 'admin' ? 'member' : 'admin'
                          )
                        )
                      }
                      className="rounded-lg px-2 py-1 text-xs font-medium text-muted-foreground transition hover:bg-muted hover:text-foreground disabled:opacity-50"
                    >
                      {member.role === 'admin' ? 'Make member' : 'Make admin'}
                    </button>
                    <button
                      type="button"
                      disabled={busy}
                      title="Remove from workspace"
                      aria-label={`Remove ${member.full_name || member.email || 'member'}`}
                      onClick={() =>
                        run(() => api.removeWorkspaceMember(workspaceId, member.user_id))
                      }
                      className="rounded-lg p-2 text-muted-foreground transition hover:bg-muted hover:text-red-600 disabled:opacity-50"
                    >
                      <UserMinus className="h-4 w-4" />
                    </button>
                  </div>
                )}
              </li>
            ))}
          </ul>
        </Card>

        {/* Danger zone */}
        <Card className="p-5 sm:p-6">
          <h2 className="font-serif text-lg font-medium">
            {isOwner ? 'Delete this workspace' : 'Leave this workspace'}
          </h2>
          <p className="mt-1 text-sm text-muted-foreground">
            {isOwner
              ? 'Members lose access to the shared material. Nobody loses their own uploads — shared documents simply go back to being private.'
              : 'You lose access to what others shared here. Anything you shared comes back to you.'}
          </p>
          <div className="mt-3">
            {isOwner ? (
              <SecondaryButton
                disabled={busy}
                className="border-red-500/40 text-red-600 hover:bg-red-500/10 dark:text-red-400"
                onClick={() => {
                  if (!confirm(`Delete "${workspace.name}"? This cannot be undone.`)) return;
                  run(
                    () => api.deleteWorkspace(workspaceId),
                    () => router.push('/workspaces')
                  );
                }}
              >
                <Trash2 className="h-4 w-4" />
                Delete workspace
              </SecondaryButton>
            ) : (
              <SecondaryButton
                disabled={busy}
                className="border-red-500/40 text-red-600 hover:bg-red-500/10 dark:text-red-400"
                onClick={() => {
                  if (!confirm(`Leave "${workspace.name}"?`)) return;
                  run(
                    () => api.leaveWorkspace(workspaceId),
                    () => router.push('/workspaces')
                  );
                }}
              >
                <LogOut className="h-4 w-4" />
                Leave workspace
              </SecondaryButton>
            )}
          </div>
        </Card>
      </div>
    </AppShell>
  );
}
