'use client';

import { ChangeEvent, useCallback, useEffect, useMemo, useRef, useState } from 'react';
import Link from 'next/link';
import { useRouter } from 'next/navigation';
import { FileText, Share2, Upload, UserMinus, Users, X } from 'lucide-react';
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
import { useI18n } from '@/components/i18n-provider';
import { WorkspaceSettings } from '@/components/workspace-settings';
import { UPLOAD_ACCEPT } from '@/lib/uploads';
import { errorMessage } from '@/lib/utils';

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

export function WorkspaceResources({
  workspaceId,
  section,
  onChange,
}: {
  workspaceId: number;
  section: 'documents' | 'members' | 'settings';
  onChange: (workspace: WorkspaceDetail) => void;
}) {
  const router = useRouter();
  const { t } = useI18n();

  const [workspace, setWorkspace] = useState<WorkspaceDetail | null>(null);
  const [documents, setDocuments] = useState<SharedDocument[]>([]);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);
  const [busy, setBusy] = useState(false);

  const [showShare, setShowShare] = useState(false);
  const [myDocuments, setMyDocuments] = useState<MyDocument[]>([]);
  const [uploading, setUploading] = useState(false);
  const fileInput = useRef<HTMLInputElement>(null);

  const canManage =
    workspace?.my_role === 'owner' || workspace?.my_role === 'admin';

  const load = useCallback(async () => {
    if (!Number.isFinite(workspaceId)) return;
    try {
      const [detail, docs] = await Promise.all([
        api.getWorkspace(workspaceId),
        api.listWorkspaceDocuments(workspaceId),
      ]);
      setWorkspace(detail);
      onChange(detail);
      setDocuments(docs);
      setError(null);
    } catch (err) {
      setError(errorMessage(err, t('wsd.loadFailed')));
    } finally {
      setLoading(false);
    }
  }, [workspaceId, onChange, t]);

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
      setError(errorMessage(err, t('wsd.actionFailed')));
    } finally {
      setBusy(false);
    }
  };

  // Upload from this device straight into the group, without going through
  // the member's own library first.
  const uploadFile = async (event: ChangeEvent<HTMLInputElement>) => {
    const file = event.target.files?.[0];
    event.target.value = ''; // let the same file be chosen again after a failure
    if (!file) return;
    setUploading(true);
    await run(() => api.uploadWorkspaceDocument(workspaceId, file));
    setUploading(false);
  };

  const openFile = async (documentId: number) => {
    setError(null);
    try {
      const url = URL.createObjectURL(await api.getDocumentFile(documentId));
      window.open(url, '_blank', 'noopener');
      // Give the new tab time to load the blob before revoking.
      setTimeout(() => URL.revokeObjectURL(url), 60_000);
    } catch (err) {
      setError(errorMessage(err, t('docs.openFailed')));
    }
  };

  if (loading) {
    return (
      <div className="p-6">
        <div className="space-y-6">
          <Skeleton className="h-32" />
          <Skeleton className="h-64" />
        </div>
      </div>
    );
  }

  if (!workspace) {
    return (
      <div className="p-6">
        <EmptyState
          icon={Users}
          title={t('wsd.notFound')}
          description={error ?? t('wsd.notFoundHint')}
          action={
            <Link href="/workspaces">
              <PrimaryButton>{t('wsd.backToWorkspaces')}</PrimaryButton>
            </Link>
          }
        />
      </div>
    );
  }

  return (
    <div className="community-resources p-5 sm:p-8">
      <div className="space-y-6">
        {error && (
          <Card className="border-red-500/30 p-4">
            <p className="text-sm text-red-600 dark:text-red-400">{error}</p>
          </Card>
        )}

        {section === 'documents' && (
          <Card className="p-5 sm:p-6">
            <div className="mb-4 flex flex-wrap items-center justify-between gap-2">
              <div className="flex items-center gap-2">
                <FileText className="h-4 w-4 text-primary" aria-hidden />
                <h2 className="font-serif text-lg font-medium">
                  {t('wsd.material.heading', { count: documents.length })}
                </h2>
              </div>
              <div className="flex flex-wrap gap-2">
                <input
                  ref={fileInput}
                  type="file"
                  accept={UPLOAD_ACCEPT}
                  className="hidden"
                  onChange={uploadFile}
                />
                <PrimaryButton disabled={busy} onClick={() => fileInput.current?.click()}>
                  <Upload className="h-4 w-4" />
                  {t(uploading ? 'wsd.material.uploading' : 'wsd.material.upload')}
                </PrimaryButton>
                <SecondaryButton disabled={busy} onClick={openShare}>
                  <Share2 className="h-4 w-4" />
                  {t('wsd.material.fromLibrary')}
                </SecondaryButton>
              </div>
            </div>
            <p className="-mt-2 mb-4 text-xs text-muted-foreground">
              {t('wsd.material.fileTypes')}
            </p>

            {showShare && (
              <div className="mb-4 rounded-lg border p-4">
                <div className="mb-3 flex items-center justify-between">
                  <h3 className="text-sm font-medium">{t('wsd.material.pick')}</h3>
                  <button
                    type="button"
                    onClick={() => setShowShare(false)}
                    aria-label={t('wsd.close')}
                    className="text-muted-foreground hover:text-foreground"
                  >
                    <X className="h-4 w-4" />
                  </button>
                </div>
                {shareable.length === 0 ? (
                  <p className="text-sm text-muted-foreground">
                    {t('wsd.material.nothingLeft')}{' '}
                    <button
                      type="button"
                      className="text-primary hover:underline"
                      onClick={() => fileInput.current?.click()}
                    >
                      {t('wsd.material.upload')}
                    </button>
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
                              () =>
                                api.shareDocumentToWorkspace(
                                  workspaceId,
                                  doc.id,
                                ),
                              () => {
                                setShowShare(false);
                                load();
                              },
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
                {t('wsd.material.empty')}
              </p>
            ) : (
              <ul className="divide-y">
                {documents.map((doc) => (
                  <li key={doc.id} className="flex items-center gap-3 py-3">
                    <FileText className="h-4 w-4 shrink-0 text-muted-foreground" />
                    <div className="min-w-0 flex-1">
                      <button
                        type="button"
                        title={t('wsd.material.open')}
                        onClick={() => void openFile(doc.id)}
                        className="block max-w-full truncate text-left text-sm font-medium hover:text-primary hover:underline"
                      >
                        {doc.title || doc.original_filename}
                      </button>
                      <p className="truncate text-xs text-muted-foreground">
                        {doc.is_mine
                          ? t('wsd.material.sharedByYou')
                          : t('wsd.material.sharedBy', {
                              name: doc.shared_by_name ?? t('wsd.material.someone'),
                            })}
                        {doc.topic ? ` · ${doc.topic}` : ''}
                      </p>
                    </div>
                    <StatusBadge status={doc.status} />
                    {(doc.is_mine || canManage) && (
                      <button
                        type="button"
                        disabled={busy}
                        title={t('wsd.material.remove')}
                        aria-label={`${t('wsd.material.remove')}: ${doc.title || doc.original_filename}`}
                        onClick={() =>
                          run(() =>
                            api.unshareDocumentFromWorkspace(
                              workspaceId,
                              doc.id,
                            ),
                          )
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
        )}

        {section === 'members' && (
          <Card className="p-5 sm:p-6">
            <div className="mb-4 flex items-center gap-2">
              <Users className="h-4 w-4 text-primary" aria-hidden />
              <h2 className="font-serif text-lg font-medium">
                {t('wsd.members.heading', { count: workspace.members.length })}
              </h2>
            </div>

            <ul className="divide-y">
              {workspace.members.map((member) => (
                <li
                  key={member.user_id}
                  className="flex items-center gap-3 py-3"
                >
                  <span className="flex h-9 w-9 shrink-0 items-center justify-center rounded-full bg-primary text-sm font-semibold text-primary-foreground">
                    {(member.full_name || member.email || '?')
                      .charAt(0)
                      .toUpperCase()}
                  </span>
                  <div className="min-w-0 flex-1">
                    <p className="truncate text-sm font-medium">
                      {member.full_name || member.email || t('wsd.role.member')}
                    </p>
                    <p className="truncate text-xs text-muted-foreground">
                      {t('wsd.members.joined', {
                        date: new Date(member.joined_at).toLocaleDateString(),
                      })}
                    </p>
                  </div>
                  <Badge tone={ROLE_TONE[member.role]}>{t(`wsd.role.${member.role}`)}</Badge>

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
                              member.role === 'admin' ? 'member' : 'admin',
                            ),
                          )
                        }
                        className="rounded-lg px-2 py-1 text-xs font-medium text-muted-foreground transition hover:bg-muted hover:text-foreground disabled:opacity-50"
                      >
                        {t(member.role === 'admin' ? 'wsd.members.makeMember' : 'wsd.members.makeAdmin')}
                      </button>
                      <button
                        type="button"
                        disabled={busy}
                        title={t('wsd.members.remove')}
                        aria-label={`${t('wsd.members.remove')}: ${member.full_name || member.email || t('wsd.role.member')}`}
                        onClick={() =>
                          run(() =>
                            api.removeWorkspaceMember(
                              workspaceId,
                              member.user_id,
                            ),
                          )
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
        )}

        {section === 'settings' && (
          <WorkspaceSettings
            workspace={workspace}
            busy={busy}
            run={run}
            onGone={() => router.push('/workspaces')}
          />
        )}
      </div>
    </div>
  );
}
