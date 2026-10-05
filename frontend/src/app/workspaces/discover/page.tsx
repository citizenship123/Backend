'use client';

import { FormEvent, useEffect, useState } from 'react';
import Link from 'next/link';
import { useRouter } from 'next/navigation';
import { ArrowLeft, Compass, Search, Users } from 'lucide-react';
import { AppShell } from '@/components/app-shell';
import { Card, EmptyState, PrimaryButton, SecondaryButton, Skeleton } from '@/components/ui';
import { useI18n } from '@/components/i18n-provider';
import { WorkspaceCard } from '@/components/workspace-card';
import { api, Workspace } from '@/lib/api';
import { errorMessage } from '@/lib/utils';

export default function DiscoverPage() {
  const { t } = useI18n();
  const router = useRouter();
  const [workspaces, setWorkspaces] = useState<Workspace[]>([]);
  const [subjects, setSubjects] = useState<{ subject: string; workspaces: number }[]>([]);
  const [activeSubject, setActiveSubject] = useState<string | null>(null);
  const [search, setSearch] = useState('');
  const [submittedSearch, setSubmittedSearch] = useState('');
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);
  const [page, setPage] = useState(0);
  const [joiningId, setJoiningId] = useState<number | null>(null);

  useEffect(() => {
    let active = true;
    setLoading(true);
    setError(null);
    api.discoverWorkspaces({
      subject: activeSubject ?? undefined,
      search: submittedSearch || undefined,
      limit: 30,
      offset: page * 30,
    }).then((results) => {
      if (active) setWorkspaces(results);
    }).catch((err: unknown) => {
      if (active) {
        setWorkspaces([]);
        setError(errorMessage(err, t('discover.loadFailed')));
      }
    }).finally(() => { if (active) setLoading(false); });
    return () => { active = false; };
  }, [activeSubject, submittedSearch, page, t]);

  useEffect(() => {
    api
      .listWorkspaceSubjects()
      .then(setSubjects)
      .catch(() => setSubjects([]));
  }, []);

  const submitSearch = (e: FormEvent) => {
    e.preventDefault();
    setSubmittedSearch(search.trim());
    setPage(0);
  };

  const join = async (workspaceId: number) => {
    setJoiningId(workspaceId);
    try {
      await api.joinPublicWorkspace(workspaceId);
      router.push(`/workspaces/${workspaceId}`);
    } catch (err) {
      setError(errorMessage(err, t('discover.joinFailed')));
      setJoiningId(null);
    }
  };

  return (
    <AppShell
      title={t('discover.title')}
      actions={
        <Link href="/workspaces">
          <SecondaryButton>
            <ArrowLeft className="h-4 w-4" />
            <span>{t('discover.myWorkspaces')}</span>
          </SecondaryButton>
        </Link>
      }
    >
      <div className="mx-auto max-w-7xl space-y-6">
        <section className="rounded-3xl border border-primary/15 bg-gradient-to-br from-primary/10 via-card to-card p-5 shadow-sm sm:p-8">
          <p className="max-w-2xl text-sm leading-6 text-muted-foreground">{t('discover.intro')}</p>

          <form onSubmit={submitSearch} className="mt-5 flex flex-col gap-2 sm:max-w-2xl sm:flex-row">
            <div className="relative min-w-0 flex-1">
              <Search
                className="pointer-events-none absolute left-3 top-1/2 h-4 w-4 -translate-y-1/2 text-muted-foreground"
                aria-hidden
              />
              <input
                value={search}
                onChange={(e) => setSearch(e.target.value)}
                placeholder={t('discover.searchPlaceholder')}
                aria-label={t('discover.searchLabel')}
                className="h-11 w-full rounded-xl border bg-background pl-10 pr-3 text-sm outline-none focus:ring-2 focus:ring-primary/40"
              />
            </div>
            <PrimaryButton type="submit" className="min-h-11">{t('action.search')}</PrimaryButton>
          </form>

          {subjects.length > 0 && (
            <div className="mt-5 flex flex-wrap gap-2">
              <button
                type="button"
                aria-pressed={activeSubject === null}
                onClick={() => { setActiveSubject(null); setPage(0); }}
                className={`min-h-9 rounded-full px-3 py-1 text-xs font-medium transition-colors ${
                  activeSubject === null
                    ? 'bg-primary text-primary-foreground'
                    : 'bg-muted text-muted-foreground hover:text-foreground'
                }`}
              >
                {t('discover.allFields')}
              </button>
              {subjects.map(({ subject, workspaces: count }) => (
                <button
                  key={subject}
                  type="button"
                  aria-pressed={activeSubject === subject}
                  onClick={() => { setActiveSubject(subject); setPage(0); }}
                  className={`min-h-9 rounded-full px-3 py-1 text-xs font-medium transition-colors ${
                    activeSubject === subject
                      ? 'bg-primary text-primary-foreground'
                      : 'bg-muted text-muted-foreground hover:text-foreground'
                  }`}
                >
                  {subject} ({count})
                </button>
              ))}
            </div>
          )}
        </section>

        {error && (
          <Card className="border-red-500/30 p-4">
            <p className="text-sm text-red-600 dark:text-red-400">{error}</p>
          </Card>
        )}

        {loading ? (
          <div className="grid gap-4 sm:grid-cols-2 lg:grid-cols-3">
            {Array.from({ length: 6 }).map((_, i) => (
              <Skeleton key={i} className="h-36" />
            ))}
          </div>
        ) : workspaces.length === 0 ? (
          <EmptyState
            icon={Compass}
            title={t('discover.empty.title')}
            description={
              submittedSearch || activeSubject
                ? t('discover.empty.noMatch')
                : t('discover.empty.beFirst')
            }
            action={
              <Link href="/workspaces">
                <PrimaryButton>{t('discover.empty.action')}</PrimaryButton>
              </Link>
            }
          />
        ) : (
          <div className="grid gap-4 sm:grid-cols-2 lg:grid-cols-3">
            {workspaces.map((w) =>
              w.my_role ? (
                <WorkspaceCard key={w.id} workspace={w} />
              ) : (
                <Card key={w.id} className="flex h-full flex-col p-5">
                  <h3 className="font-serif text-base font-medium leading-snug">{w.name}</h3>
                  {w.subject && (
                    <p className="mt-1 text-xs font-medium uppercase tracking-wide text-primary">
                      {w.subject}
                    </p>
                  )}
                  {w.description && (
                    <p className="mt-2 line-clamp-3 text-sm text-muted-foreground">
                      {w.description}
                    </p>
                  )}
                  <div className="mt-3 flex items-center gap-1 text-xs text-muted-foreground">
                    <Users className="h-3.5 w-3.5" />
                    {t('ws.members', { count: w.member_count })} ·{' '}
                    {t('discover.shared', { count: w.document_count })}
                  </div>
                  <div className="mt-4 pt-1">
                    <PrimaryButton
                      onClick={() => join(w.id)}
                      disabled={joiningId !== null}
                      className="w-full"
                    >
                      {joiningId === w.id ? t('action.joining') : t('action.join')}
                    </PrimaryButton>
                  </div>
                </Card>
              )
            )}
          </div>
        )}
        {!loading && !error && (page > 0 || workspaces.length === 30) && (
          <nav aria-label={t('discover.pagination')} className="flex items-center justify-between gap-3">
            <SecondaryButton disabled={page === 0} onClick={() => setPage((value) => value - 1)}>{t('discover.previous')}</SecondaryButton>
            <span className="text-sm text-muted-foreground">{t('discover.page', { count: page + 1 })}</span>
            <SecondaryButton disabled={workspaces.length < 30} onClick={() => setPage((value) => value + 1)}>{t('discover.next')}</SecondaryButton>
          </nav>
        )}
      </div>
    </AppShell>
  );
}
