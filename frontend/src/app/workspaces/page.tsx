'use client';

import { FormEvent, useCallback, useEffect, useState } from 'react';
import Link from 'next/link';
import { useRouter } from 'next/navigation';
import {
  Compass,
  FileText,
  Globe,
  KeyRound,
  Lock,
  Plus,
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
} from '@/components/ui';
import { useI18n } from '@/components/i18n-provider';
import { WorkspaceCard } from '@/components/workspace-card';
import { api, Workspace, WorkspaceVisibility } from '@/lib/api';

export default function WorkspacesPage() {
  const { t } = useI18n();
  const router = useRouter();
  const [workspaces, setWorkspaces] = useState<Workspace[]>([]);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);

  const [showCreate, setShowCreate] = useState(false);
  const [creating, setCreating] = useState(false);
  const [name, setName] = useState('');
  const [subject, setSubject] = useState('');
  const [description, setDescription] = useState('');
  const [visibility, setVisibility] = useState<WorkspaceVisibility>('private');

  const [joinCode, setJoinCode] = useState('');
  const [joining, setJoining] = useState(false);
  const [joinError, setJoinError] = useState<string | null>(null);

  const load = useCallback(async () => {
    try {
      setWorkspaces(await api.listWorkspaces());
      setError(null);
    } catch (err) {
      setError(err instanceof Error ? err.message : t('ws.loadFailed'));
    } finally {
      setLoading(false);
    }
  }, [t]);

  useEffect(() => {
    load();
  }, [load]);

  const create = async (e: FormEvent) => {
    e.preventDefault();
    if (!name.trim()) return;
    setCreating(true);
    setError(null);
    try {
      const created = await api.createWorkspace({
        name: name.trim(),
        subject: subject.trim() || undefined,
        description: description.trim() || undefined,
        visibility,
      });
      router.push(`/workspaces/${created.id}`);
    } catch (err) {
      setError(err instanceof Error ? err.message : t('ws.create.failed'));
      setCreating(false);
    }
  };

  const join = async (e: FormEvent) => {
    e.preventDefault();
    if (!joinCode.trim()) return;
    setJoining(true);
    setJoinError(null);
    try {
      const joined = await api.joinWorkspaceWithCode(joinCode.trim());
      router.push(`/workspaces/${joined.id}`);
    } catch (err) {
      setJoinError(err instanceof Error ? err.message : t('ws.join.failed'));
      setJoining(false);
    }
  };

  return (
    <AppShell
      title={t('ws.title')}
      actions={
        <div className="flex gap-2">
          <Link href="/workspaces/discover">
            <SecondaryButton>
              <Compass className="h-4 w-4" />
              <span className="hidden sm:inline">{t('ws.discover')}</span>
            </SecondaryButton>
          </Link>
          <PrimaryButton onClick={() => setShowCreate((v) => !v)}>
            <Plus className="h-4 w-4" />
            <span className="hidden sm:inline">{t('ws.new')}</span>
          </PrimaryButton>
        </div>
      }
    >
      <div className="space-y-6">
        <p className="max-w-2xl text-sm text-muted-foreground">{t('ws.intro')}</p>

        {showCreate && (
          <Card className="p-5 sm:p-6">
            <h2 className="mb-4 font-serif text-lg font-medium">{t('ws.create.heading')}</h2>
            <form onSubmit={create} className="space-y-4">
              <div className="grid gap-4 sm:grid-cols-2">
                <label className="block">
                  <span className="mb-1.5 block text-sm font-medium">{t('ws.create.name')}</span>
                  <input
                    value={name}
                    onChange={(e) => setName(e.target.value)}
                    required
                    maxLength={120}
                    placeholder={t('ws.create.namePlaceholder')}
                    className="h-10 w-full rounded-lg border bg-background px-3 text-sm outline-none focus:ring-2 focus:ring-primary/40"
                  />
                </label>
                <label className="block">
                  <span className="mb-1.5 block text-sm font-medium">
                    {t('ws.create.subject')}{' '}
                    <span className="font-normal text-muted-foreground">
                      {t('ws.create.optional')}
                    </span>
                  </span>
                  <input
                    value={subject}
                    onChange={(e) => setSubject(e.target.value)}
                    maxLength={120}
                    placeholder={t('ws.create.subjectPlaceholder')}
                    className="h-10 w-full rounded-lg border bg-background px-3 text-sm outline-none focus:ring-2 focus:ring-primary/40"
                  />
                </label>
              </div>

              <label className="block">
                <span className="mb-1.5 block text-sm font-medium">
                  {t('ws.create.purpose')}{' '}
                  <span className="font-normal text-muted-foreground">
                    {t('ws.create.optional')}
                  </span>
                </span>
                <textarea
                  value={description}
                  onChange={(e) => setDescription(e.target.value)}
                  rows={2}
                  maxLength={2000}
                  placeholder={t('ws.create.purposePlaceholder')}
                  className="w-full rounded-lg border bg-background px-3 py-2 text-sm outline-none focus:ring-2 focus:ring-primary/40"
                />
              </label>

              <fieldset>
                <legend className="mb-1.5 text-sm font-medium">
                  {t('ws.create.whoCanFind')}
                </legend>
                <div className="grid gap-2 sm:grid-cols-2">
                  <VisibilityOption
                    checked={visibility === 'private'}
                    onSelect={() => setVisibility('private')}
                    icon={<Lock className="h-4 w-4" />}
                    title={t('ws.visibility.private')}
                    description={t('ws.visibility.privateHint')}
                  />
                  <VisibilityOption
                    checked={visibility === 'public'}
                    onSelect={() => setVisibility('public')}
                    icon={<Globe className="h-4 w-4" />}
                    title={t('ws.visibility.public')}
                    description={t('ws.visibility.publicHint')}
                  />
                </div>
              </fieldset>

              {error && <p className="text-sm text-red-600 dark:text-red-400">{error}</p>}

              <div className="flex gap-2">
                <PrimaryButton type="submit" disabled={creating || !name.trim()}>
                  {creating ? t('ws.create.submitting') : t('ws.create.submit')}
                </PrimaryButton>
                <SecondaryButton onClick={() => setShowCreate(false)}>
                  {t('action.cancel')}
                </SecondaryButton>
              </div>
            </form>
          </Card>
        )}

        <Card className="p-5 sm:p-6">
          <div className="flex items-center gap-2">
            <KeyRound className="h-4 w-4 text-primary" aria-hidden />
            <h2 className="font-serif text-lg font-medium">{t('ws.join.heading')}</h2>
          </div>
          <p className="mt-1 text-sm text-muted-foreground">{t('ws.join.hint')}</p>
          <form onSubmit={join} className="mt-3 flex flex-wrap gap-2">
            <input
              value={joinCode}
              onChange={(e) => setJoinCode(e.target.value.toUpperCase())}
              placeholder="ABCD2345"
              maxLength={16}
              aria-label={t('ws.join.label')}
              className="h-10 w-44 rounded-lg border bg-background px-3 font-mono text-sm uppercase tracking-widest outline-none focus:ring-2 focus:ring-primary/40"
            />
            <PrimaryButton type="submit" disabled={joining || !joinCode.trim()}>
              {joining ? t('action.joining') : t('action.join')}
            </PrimaryButton>
          </form>
          {joinError && (
            <p className="mt-2 text-sm text-red-600 dark:text-red-400">{joinError}</p>
          )}
        </Card>

        {loading ? (
          <div className="grid gap-4 sm:grid-cols-2 lg:grid-cols-3">
            {Array.from({ length: 3 }).map((_, i) => (
              <Skeleton key={i} className="h-36" />
            ))}
          </div>
        ) : workspaces.length === 0 ? (
          <EmptyState
            icon={Users}
            title={t('ws.empty.title')}
            description={t('ws.empty.description')}
            action={
              <div className="flex gap-2">
                <PrimaryButton onClick={() => setShowCreate(true)}>
                  <Plus className="h-4 w-4" />
                  {t('ws.new')}
                </PrimaryButton>
                <Link href="/workspaces/discover">
                  <SecondaryButton>
                    <Compass className="h-4 w-4" />
                    {t('ws.discover')}
                  </SecondaryButton>
                </Link>
              </div>
            }
          />
        ) : (
          <div className="grid gap-4 sm:grid-cols-2 lg:grid-cols-3">
            {workspaces.map((w) => (
              <WorkspaceCard key={w.id} workspace={w} />
            ))}
          </div>
        )}
      </div>
    </AppShell>
  );
}

function VisibilityOption({
  checked,
  onSelect,
  icon,
  title,
  description,
}: {
  checked: boolean;
  onSelect: () => void;
  icon: React.ReactNode;
  title: string;
  description: string;
}) {
  return (
    <label
      className={`flex cursor-pointer gap-3 rounded-lg border p-3 transition ${
        checked ? 'border-primary bg-primary/5' : 'hover:bg-muted'
      }`}
    >
      <input
        type="radio"
        name="visibility"
        checked={checked}
        onChange={onSelect}
        className="sr-only"
      />
      <span className="mt-0.5 text-primary">{icon}</span>
      <span className="min-w-0">
        <span className="block text-sm font-medium">{title}</span>
        <span className="block text-xs text-muted-foreground">{description}</span>
      </span>
    </label>
  );
}
