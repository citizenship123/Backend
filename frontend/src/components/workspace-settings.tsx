'use client';

import { FormEvent, useEffect, useState } from 'react';
import { Check, Copy, LogOut, RefreshCw, Trash2 } from 'lucide-react';
import { Badge, Card, PrimaryButton, SecondaryButton } from '@/components/ui';
import { api, WorkspaceDetail, WorkspaceVisibility } from '@/lib/api';
import { useI18n } from '@/components/i18n-provider';

const FIELD =
  'mt-1 w-full rounded-lg border bg-background px-3 py-2 text-sm outline-none ring-primary/40 focus:ring-2 disabled:opacity-60';
const DANGER = 'border-red-500/40 text-red-600 hover:bg-red-500/10 dark:text-red-400';

/**
 * Everything that configures a group, in one place: its details, who can find
 * and join it, who owns it, and leaving or deleting it.
 *
 * Owners and admins can edit; other members see the same facts read-only and
 * can leave. The server enforces the same split.
 */
export function WorkspaceSettings({
  workspace,
  busy,
  run,
  onGone,
}: {
  workspace: WorkspaceDetail;
  busy: boolean;
  /** Runs an action with shared busy/error handling, then reloads the group. */
  run: (action: () => Promise<unknown>, after?: () => void) => Promise<void>;
  /** Called after the member has left or deleted the group. */
  onGone: () => void;
}) {
  const { t } = useI18n();
  const canManage = workspace.my_role === 'owner' || workspace.my_role === 'admin';
  const isOwner = workspace.my_role === 'owner';

  const [name, setName] = useState(workspace.name);
  const [subject, setSubject] = useState(workspace.subject ?? '');
  const [description, setDescription] = useState(workspace.description ?? '');
  const [saved, setSaved] = useState(false);
  const [copied, setCopied] = useState(false);
  const [newOwnerId, setNewOwnerId] = useState('');

  // Reflect the stored values again after a save or another admin's change.
  useEffect(() => {
    setName(workspace.name);
    setSubject(workspace.subject ?? '');
    setDescription(workspace.description ?? '');
  }, [workspace.name, workspace.subject, workspace.description]);

  const detailsChanged =
    name.trim() !== workspace.name ||
    subject.trim() !== (workspace.subject ?? '') ||
    description.trim() !== (workspace.description ?? '');

  const saveDetails = (event: FormEvent) => {
    event.preventDefault();
    if (!name.trim() || !detailsChanged) return;
    setSaved(false);
    void run(async () => {
      await api.updateWorkspace(workspace.id, {
        name: name.trim(),
        subject: subject.trim(),
        description: description.trim(),
      });
      setSaved(true);
    });
  };

  const copyCode = async () => {
    if (!workspace.join_code) return;
    try {
      await navigator.clipboard.writeText(workspace.join_code);
      setCopied(true);
      setTimeout(() => setCopied(false), 2000);
    } catch {
      // Clipboard can be blocked; the code is on screen to read either way.
    }
  };

  const transferTargets = workspace.members.filter((member) => member.role !== 'owner');
  const transfer = () => {
    const target = transferTargets.find((member) => String(member.user_id) === newOwnerId);
    if (!target) return;
    const targetName = target.full_name || t('wsd.role.member');
    if (!confirm(t('wsd.settings.confirmTransfer', { name: targetName, group: workspace.name })))
      return;
    void run(async () => {
      await api.transferWorkspaceOwnership(workspace.id, target.user_id);
      setNewOwnerId('');
    });
  };

  return (
    <>
      {canManage ? (
        <Card className="p-5 sm:p-6">
          <h2 className="font-serif text-lg font-medium">{t('wsd.settings.general')}</h2>
          <form className="mt-4 space-y-4" onSubmit={saveDetails}>
            <label className="block text-sm font-medium">
              {t('wsd.settings.name')}
              <input
                className={FIELD}
                value={name}
                onChange={(event) => setName(event.target.value)}
                maxLength={120}
                required
                disabled={busy}
              />
            </label>
            <label className="block text-sm font-medium">
              {t('wsd.settings.subject')}
              <input
                className={FIELD}
                value={subject}
                onChange={(event) => setSubject(event.target.value)}
                maxLength={120}
                disabled={busy}
              />
            </label>
            <label className="block text-sm font-medium">
              {t('wsd.settings.description')}
              <textarea
                className={FIELD}
                value={description}
                onChange={(event) => setDescription(event.target.value)}
                maxLength={2000}
                rows={3}
                disabled={busy}
              />
            </label>
            <div className="flex items-center gap-3">
              <PrimaryButton type="submit" disabled={busy || !name.trim() || !detailsChanged}>
                {t('wsd.settings.save')}
              </PrimaryButton>
              {saved && !detailsChanged && (
                <span className="flex items-center gap-1 text-sm text-muted-foreground" role="status">
                  <Check className="h-4 w-4" />
                  {t('wsd.settings.saved')}
                </span>
              )}
            </div>
          </form>
        </Card>
      ) : (
        <Card className="p-5 sm:p-6">
          <h2 className="font-serif text-lg font-medium">{t('wsd.settings.about')}</h2>
          <dl className="mt-4 space-y-3 text-sm">
            <div>
              <dt className="text-muted-foreground">{t('wsd.settings.name')}</dt>
              <dd className="font-medium">{workspace.name}</dd>
            </div>
            {workspace.subject && (
              <div>
                <dt className="text-muted-foreground">{t('wsd.settings.subject')}</dt>
                <dd>{workspace.subject}</dd>
              </div>
            )}
            {workspace.description && (
              <div>
                <dt className="text-muted-foreground">{t('wsd.settings.description')}</dt>
                <dd className="whitespace-pre-wrap">{workspace.description}</dd>
              </div>
            )}
            <div>
              <dt className="text-muted-foreground">{t('wsd.settings.visibility')}</dt>
              <dd>
                {t(
                  workspace.visibility === 'public'
                    ? 'wsd.settings.visibilityPublic'
                    : 'wsd.settings.visibilityPrivate',
                )}
              </dd>
            </div>
            <div>
              <dt className="text-muted-foreground">{t('wsd.settings.yourRole')}</dt>
              <dd>
                <Badge>{t(`wsd.role.${workspace.my_role ?? 'member'}`)}</Badge>
              </dd>
            </div>
          </dl>
          <p className="mt-4 text-xs text-muted-foreground">{t('wsd.settings.managedBy')}</p>
        </Card>
      )}

      {canManage && (
        <Card className="p-5 sm:p-6">
          <h2 className="font-serif text-lg font-medium">{t('wsd.settings.access')}</h2>
          <label className="mt-4 block text-sm font-medium">
            {t('wsd.settings.visibility')}
            <select
              className={FIELD}
              value={workspace.visibility}
              disabled={busy}
              onChange={(event) =>
                void run(() =>
                  api.updateWorkspace(workspace.id, {
                    visibility: event.target.value as WorkspaceVisibility,
                  }),
                )
              }
            >
              <option value="private">{t('wsd.settings.private')}</option>
              <option value="public">{t('wsd.settings.public')}</option>
            </select>
          </label>

          <div className="mt-6 border-t pt-5">
            <h3 className="text-sm font-medium">{t('wsd.invite.heading')}</h3>
            <label className="mt-3 flex items-center gap-2 text-sm">
              <input
                type="checkbox"
                className="h-4 w-4"
                checked={workspace.join_code_enabled ?? false}
                disabled={busy}
                onChange={(event) =>
                  void run(() =>
                    api.updateWorkspace(workspace.id, {
                      join_code_enabled: event.target.checked,
                    }),
                  )
                }
              />
              {t('wsd.settings.joinCode')}
            </label>
            {workspace.join_code_enabled && workspace.join_code ? (
              <>
                <p className="mt-3 text-sm text-muted-foreground">{t('wsd.invite.hint')}</p>
                <div className="mt-3 flex flex-wrap items-center gap-2">
                  <code className="rounded-lg border bg-muted px-4 py-2 font-mono text-lg tracking-[0.3em]">
                    {workspace.join_code}
                  </code>
                  <SecondaryButton onClick={copyCode}>
                    {copied ? <Check className="h-4 w-4" /> : <Copy className="h-4 w-4" />}
                    {t(copied ? 'wsd.copied' : 'wsd.copy')}
                  </SecondaryButton>
                  <SecondaryButton
                    disabled={busy}
                    onClick={() => void run(() => api.rotateWorkspaceJoinCode(workspace.id))}
                  >
                    <RefreshCw className="h-4 w-4" />
                    {t('wsd.invite.newCode')}
                  </SecondaryButton>
                </div>
                <p className="mt-2 text-xs text-muted-foreground">{t('wsd.invite.rotateHint')}</p>
              </>
            ) : (
              <p className="mt-3 text-sm text-muted-foreground">{t('wsd.settings.joinCodeOff')}</p>
            )}
          </div>
        </Card>
      )}

      {isOwner && transferTargets.length > 0 && (
        <Card className="p-5 sm:p-6">
          <h2 className="font-serif text-lg font-medium">{t('wsd.settings.ownership')}</h2>
          <p className="mt-1 text-sm text-muted-foreground">{t('wsd.settings.ownershipHint')}</p>
          <div className="mt-3 flex flex-wrap items-center gap-2">
            <select
              className={`${FIELD} mt-0 max-w-xs`}
              aria-label={t('wsd.settings.chooseMember')}
              value={newOwnerId}
              disabled={busy}
              onChange={(event) => setNewOwnerId(event.target.value)}
            >
              <option value="">{t('wsd.settings.chooseMember')}</option>
              {transferTargets.map((member) => (
                <option key={member.user_id} value={member.user_id}>
                  {member.full_name || member.email || t('wsd.role.member')}
                </option>
              ))}
            </select>
            <SecondaryButton disabled={busy || !newOwnerId} onClick={transfer}>
              {t('wsd.settings.transfer')}
            </SecondaryButton>
          </div>
        </Card>
      )}

      <Card className="p-5 sm:p-6">
        <h2 className="font-serif text-lg font-medium">
          {t(isOwner ? 'wsd.danger.delete' : 'wsd.danger.leave')}
        </h2>
        <p className="mt-1 text-sm text-muted-foreground">
          {t(isOwner ? 'wsd.danger.deleteHint' : 'wsd.danger.leaveHint')}
        </p>
        <div className="mt-3">
          {isOwner ? (
            <SecondaryButton
              disabled={busy}
              className={DANGER}
              onClick={() => {
                if (!confirm(t('wsd.danger.confirmDelete', { name: workspace.name }))) return;
                void run(() => api.deleteWorkspace(workspace.id), onGone);
              }}
            >
              <Trash2 className="h-4 w-4" />
              {t('wsd.danger.deleteButton')}
            </SecondaryButton>
          ) : (
            <SecondaryButton
              disabled={busy}
              className={DANGER}
              onClick={() => {
                if (!confirm(t('wsd.danger.confirmLeave', { name: workspace.name }))) return;
                void run(() => api.leaveWorkspace(workspace.id), onGone);
              }}
            >
              <LogOut className="h-4 w-4" />
              {t('wsd.danger.leaveButton')}
            </SecondaryButton>
          )}
        </div>
      </Card>
    </>
  );
}
