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
import { WorkspaceCard } from '@/components/workspace-card';
import { api, Workspace, WorkspaceVisibility } from '@/lib/api';

export default function WorkspacesPage() {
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
      setError(err instanceof Error ? err.message : 'Could not load your workspaces.');
    } finally {
      setLoading(false);
    }
  }, []);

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
      setError(err instanceof Error ? err.message : 'Could not create the workspace.');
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
      setJoinError(err instanceof Error ? err.message : 'Could not join with that code.');
      setJoining(false);
    }
  };

  return (
    <AppShell
      title="Workspaces"
      actions={
        <div className="flex gap-2">
          <Link href="/workspaces/discover">
            <SecondaryButton>
              <Compass className="h-4 w-4" />
              <span className="hidden sm:inline">Discover</span>
            </SecondaryButton>
          </Link>
          <PrimaryButton onClick={() => setShowCreate((v) => !v)}>
            <Plus className="h-4 w-4" />
            <span className="hidden sm:inline">New workspace</span>
          </PrimaryButton>
        </div>
      }
    >
      <div className="space-y-6">
        <p className="max-w-2xl text-sm text-muted-foreground">
          A workspace is where a course, a lab, or a study group keeps its material together.
          Share a document into one and everyone in it can chat with the AI about it, quiz
          themselves on it, and build learning plans from it.
        </p>

        {showCreate && (
          <Card className="p-5 sm:p-6">
            <h2 className="mb-4 font-serif text-lg font-medium">Start a workspace</h2>
            <form onSubmit={create} className="space-y-4">
              <div className="grid gap-4 sm:grid-cols-2">
                <label className="block">
                  <span className="mb-1.5 block text-sm font-medium">Name</span>
                  <input
                    value={name}
                    onChange={(e) => setName(e.target.value)}
                    required
                    maxLength={120}
                    placeholder="Organic Chemistry 201"
                    className="h-10 w-full rounded-lg border bg-background px-3 text-sm outline-none focus:ring-2 focus:ring-primary/40"
                  />
                </label>
                <label className="block">
                  <span className="mb-1.5 block text-sm font-medium">
                    Field of study{' '}
                    <span className="font-normal text-muted-foreground">(optional)</span>
                  </span>
                  <input
                    value={subject}
                    onChange={(e) => setSubject(e.target.value)}
                    maxLength={120}
                    placeholder="Chemistry"
                    className="h-10 w-full rounded-lg border bg-background px-3 text-sm outline-none focus:ring-2 focus:ring-primary/40"
                  />
                </label>
              </div>

              <label className="block">
                <span className="mb-1.5 block text-sm font-medium">
                  What is it for?{' '}
                  <span className="font-normal text-muted-foreground">(optional)</span>
                </span>
                <textarea
                  value={description}
                  onChange={(e) => setDescription(e.target.value)}
                  rows={2}
                  maxLength={2000}
                  placeholder="Second-year reaction mechanisms — notes, past papers, and problem sets."
                  className="w-full rounded-lg border bg-background px-3 py-2 text-sm outline-none focus:ring-2 focus:ring-primary/40"
                />
              </label>

              <fieldset>
                <legend className="mb-1.5 text-sm font-medium">Who can find it</legend>
                <div className="grid gap-2 sm:grid-cols-2">
                  <VisibilityOption
                    checked={visibility === 'private'}
                    onSelect={() => setVisibility('private')}
                    icon={<Lock className="h-4 w-4" />}
                    title="Private"
                    description="Only people you give the join code to."
                  />
                  <VisibilityOption
                    checked={visibility === 'public'}
                    onSelect={() => setVisibility('public')}
                    icon={<Globe className="h-4 w-4" />}
                    title="Public"
                    description="Listed in Discover so anyone can join."
                  />
                </div>
              </fieldset>

              {error && <p className="text-sm text-red-600 dark:text-red-400">{error}</p>}

              <div className="flex gap-2">
                <PrimaryButton type="submit" disabled={creating || !name.trim()}>
                  {creating ? 'Creating…' : 'Create workspace'}
                </PrimaryButton>
                <SecondaryButton onClick={() => setShowCreate(false)}>Cancel</SecondaryButton>
              </div>
            </form>
          </Card>
        )}

        <Card className="p-5 sm:p-6">
          <div className="flex items-center gap-2">
            <KeyRound className="h-4 w-4 text-primary" aria-hidden />
            <h2 className="font-serif text-lg font-medium">Join with a code</h2>
          </div>
          <p className="mt-1 text-sm text-muted-foreground">
            Someone shared an eight-character code with you? Enter it here.
          </p>
          <form onSubmit={join} className="mt-3 flex flex-wrap gap-2">
            <input
              value={joinCode}
              onChange={(e) => setJoinCode(e.target.value.toUpperCase())}
              placeholder="ABCD2345"
              maxLength={16}
              aria-label="Join code"
              className="h-10 w-44 rounded-lg border bg-background px-3 font-mono text-sm uppercase tracking-widest outline-none focus:ring-2 focus:ring-primary/40"
            />
            <PrimaryButton type="submit" disabled={joining || !joinCode.trim()}>
              {joining ? 'Joining…' : 'Join'}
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
            title="You are not in any workspace yet"
            description="Create one for your course or research group, join with a code, or browse the public ones."
            action={
              <div className="flex gap-2">
                <PrimaryButton onClick={() => setShowCreate(true)}>
                  <Plus className="h-4 w-4" />
                  New workspace
                </PrimaryButton>
                <Link href="/workspaces/discover">
                  <SecondaryButton>
                    <Compass className="h-4 w-4" />
                    Discover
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
