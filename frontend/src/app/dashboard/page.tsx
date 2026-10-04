'use client';

import { useCallback, useEffect, useMemo, useState } from 'react';
import { useRouter } from 'next/navigation';
import Link from 'next/link';
import { AppShell } from '@/components/app-shell';
import {
  ArrowUpRight,
  CalendarCheck,
  CheckCircle2,
  Circle,
  FileText,
  ListChecks,
  Loader2,
  MessageCircle,
  UploadCloud,
  X,
} from 'lucide-react';
import { api } from '@/lib/api';
import { StatusBadge } from '@/components/ui';
import { AnimatedLogo } from '@/components/logo';
import { useI18n } from '@/components/i18n-provider';

interface User {
  id: number;
  email: string;
  full_name?: string | null;
  preferred_language: string;
}

interface Document {
  id: number;
  title: string;
  original_filename: string;
  status: string;
  created_at: string;
}

interface LearningPlan {
  id: number;
  title: string;
  total_days: number;
  completion_percentage: number;
  current_day: number;
}

interface Quiz {
  id: number;
  title: string;
  difficulty: string;
  total_questions: number;
  created_at: string;
}

interface PlanDay {
  id: number;
  day_number: number;
  title: string;
  estimated_minutes?: number | null;
  is_completed: boolean;
  activities?: { type: string; duration?: number; description: string }[] | null;
}

export default function DashboardPage() {
  const router = useRouter();
  const { t, formatDate } = useI18n();
  const [user, setUser] = useState<User | null>(null);
  const [documents, setDocuments] = useState<Document[]>([]);
  const [learningPlan, setLearningPlan] = useState<LearningPlan | null>(null);
  const [planDays, setPlanDays] = useState<PlanDay[]>([]);
  const [completingDay, setCompletingDay] = useState<number | null>(null);
  const [recentQuizzes, setRecentQuizzes] = useState<Quiz[]>([]);
  const [loading, setLoading] = useState(true);
  const [goal, setGoal] = useState<string | null>(null);
  // Default hidden so it never flashes before we've read localStorage; the real
  // value is set in the effect below (the dashboard shows a spinner until then).
  const [onboardingDismissed, setOnboardingDismissed] = useState(true);

  const dismissOnboarding = () => {
    localStorage.setItem('ilm_onboarding_dismissed', '1');
    setOnboardingDismissed(true);
  };

  const fetchDashboardData = useCallback(async () => {
    try {
      const [userResult, docsResult, planResult, quizzesResult] = await Promise.allSettled([
        api.getCurrentUser(),
        api.listDocuments({ limit: 20 }) as Promise<Document[]>,
        api.getActivePlan<LearningPlan>(),
        api.getQuizzes({ page: 1, page_size: 8 }) as Promise<{ quizzes: Quiz[] }>,
      ]);

      if (userResult.status === 'rejected' && !api.getToken()) {
        router.push('/login');
        return;
      }
      if (userResult.status === 'fulfilled') setUser(userResult.value);
      if (docsResult.status === 'fulfilled') setDocuments(docsResult.value);
      if (quizzesResult.status === 'fulfilled') setRecentQuizzes(quizzesResult.value.quizzes || []);
      if (planResult.status === 'fulfilled') {
        const plan = planResult.value;
        setLearningPlan(plan);
        if (plan?.id) {
          setPlanDays(await api.getLearningPlanDays(plan.id));
        } else {
          setPlanDays([]);
        }
      }
    } catch (error) {
      console.error('Error fetching dashboard data:', error);
    } finally {
      setLoading(false);
    }
  }, [router]);

  useEffect(() => {
    void api.restoreSession().then((authenticated) => {
      if (!authenticated) {
        router.push('/login');
        return;
      }
      setGoal(localStorage.getItem('ilm_goal'));
      setOnboardingDismissed(localStorage.getItem('ilm_onboarding_dismissed') === '1');
      void fetchDashboardData();
    });
  }, [router, fetchDashboardData]);

  // Lightweight refresh of just the documents list (used while polling).
  const refreshDocuments = async () => {
    try {
      setDocuments(await (api.listDocuments({ limit: 20 }) as Promise<Document[]>));
    } catch {
      /* ignore — the next poll will retry */
    }
  };

  const processingCount = useMemo(
    () => documents.filter((d) => d.status === 'pending' || d.status === 'processing').length,
    [documents]
  );

  // While a document is still being processed, poll so its status flips to
  // "ready" on its own — the user never has to refresh to start quizzing.
  useEffect(() => {
    if (processingCount === 0) return;
    const timer = setTimeout(() => void refreshDocuments(), 4000);
    return () => clearTimeout(timer);
  }, [processingCount, documents]);

  const completeDay = async (dayNumber: number) => {
    if (!learningPlan) return;
    setCompletingDay(dayNumber);
    try {
      await api.completePlanDay(learningPlan.id, dayNumber);
      await fetchDashboardData();
    } catch (error) {
      console.error('Error completing day:', error);
    } finally {
      setCompletingDay(null);
    }
  };

  const todayTask = useMemo(
    () => (learningPlan ? planDays.find((d) => d.day_number === learningPlan.current_day) : undefined),
    [planDays, learningPlan]
  );

  if (loading) {
    return (
      <div className="flex min-h-screen items-center justify-center bg-background text-muted-foreground">
        <div className="h-5 w-5 animate-spin rounded-full border-2 border-primary border-t-transparent" />
        <span className="ml-3 text-sm font-medium">{t('dashboard.loading')}</span>
      </div>
    );
  }

  const firstName = (user?.full_name || user?.email || 'there').split(' ')[0].split('@')[0];
  const hour = new Date().getHours();
  const greeting = hour < 12 ? t('dashboard.morning') : hour < 18 ? t('dashboard.afternoon') : t('dashboard.evening');

  const onboardingSteps = [
    {
      done: documents.length > 0,
      title: t('dashboard.uploadFirst'),
      desc: t('dashboard.uploadHint'),
      href: '/documents/upload',
      cta: t('action.upload'),
    },
    {
      done: recentQuizzes.length > 0,
      title: t('dashboard.firstQuiz'),
      desc: t('dashboard.quizHint'),
      href: '/quizzes/generate',
      cta: t('dashboard.generateQuiz'),
    },
    {
      done: !!learningPlan,
      title: t('dashboard.createPlan'),
      desc: t('dashboard.planHint'),
      href: goal ? `/learning-plans/generate?focus=${encodeURIComponent(goal)}` : '/learning-plans/generate',
      cta: t('dashboard.createPlan'),
    },
  ];
  const quickActions = [
    { href: '/chat', title: t('nav.companion'), desc: t('chat.askHint'), Icon: MessageCircle, tone: 'bg-primary/10 text-primary' },
    { href: '/documents/upload', title: t('dashboard.uploadDocument'), desc: t('dashboard.uploadHint'), Icon: UploadCloud, tone: 'bg-cyan-500/15 text-cyan-700 dark:text-cyan-300' },
    { href: '/quizzes/generate', title: t('dashboard.generateQuiz'), desc: t('dashboard.quizHint'), Icon: ListChecks, tone: 'bg-amber-500/15 text-amber-700 dark:text-amber-300' },
    { href: '/learning-plans/generate', title: t('dashboard.createPlan'), desc: t('dashboard.planHint'), Icon: CalendarCheck, tone: 'bg-teal-500/15 text-teal-700 dark:text-teal-300' },
  ];
  const showOnboarding = !onboardingDismissed && !onboardingSteps.every((s) => s.done);

  return (
    <AppShell>
      <div className="mx-auto max-w-7xl space-y-6">
        <div className="relative overflow-hidden rounded-3xl border border-primary/15 bg-gradient-to-br from-primary/10 via-card to-accent/60 p-6 shadow-sm sm:p-8">
          <div className="relative z-10 max-w-xl">
            <p className="text-xs font-bold uppercase tracking-[0.12em] text-primary">{t('dashboard.workspace')}</p>
            <h1 className="mt-2 text-3xl font-semibold tracking-tight sm:text-4xl">
              {greeting}, {firstName}
            </h1>
            <p className="mt-3 text-sm leading-6 text-muted-foreground">{t('dashboard.resume')}</p>
          </div>
          <div className="pointer-events-none absolute right-8 top-1/2 hidden -translate-y-1/2 sm:block" aria-hidden="true">
            <AnimatedLogo size={112} />
          </div>
        </div>

        <nav aria-label={t('nav.study')} className="grid grid-cols-2 gap-3 lg:grid-cols-4">
          {quickActions.map(({ href, title, desc, Icon, tone }) => (
            <Link
              key={href}
              href={href}
              className="group flex flex-col gap-3 rounded-2xl border bg-card p-3.5 sm:p-4 shadow-sm transition hover:-translate-y-0.5 hover:border-primary/40 hover:shadow-md"
            >
              <div className="flex items-center justify-between">
                <span className={`flex h-10 w-10 items-center justify-center rounded-xl ${tone}`}>
                  <Icon className="h-5 w-5" aria-hidden />
                </span>
                <ArrowUpRight className="h-4 w-4 text-muted-foreground/50 transition group-hover:text-primary" aria-hidden />
              </div>
              <div>
                <p className="text-sm font-semibold text-foreground">{title}</p>
                <p className="mt-1 hidden line-clamp-2 text-xs leading-5 text-muted-foreground sm:block">{desc}</p>
              </div>
            </Link>
          ))}
        </nav>

        {/* First-run guide — an ordered path through the core loop for new users */}
        {showOnboarding && (
          <section className="rounded-2xl border border-primary/20 bg-card p-5 shadow-sm sm:p-6">
            <div className="flex items-start justify-between gap-3">
              <div>
                <h2 className="text-lg font-semibold">
                  {goal ? t('dashboard.getStartedGoal', { goal }) : t('dashboard.getStarted')}
                </h2>
                <p className="mt-0.5 text-sm text-muted-foreground">
                  {t('dashboard.guide')}
                </p>
              </div>
              <button
                onClick={dismissOnboarding}
                aria-label={t('dashboard.dismiss')}
                className="rounded-md p-1.5 text-muted-foreground transition hover:bg-background hover:text-foreground"
              >
                <X className="h-4 w-4" />
              </button>
            </div>
            <ol className="mt-4 space-y-2">
              {onboardingSteps.map((step, i) => {
                const isNext = !step.done && onboardingSteps.slice(0, i).every((s) => s.done);
                return (
                  <li
                    key={step.title}
                    className={`flex items-center gap-3 rounded-lg border bg-card p-3 ${
                      step.done ? 'opacity-70' : ''
                    }`}
                  >
                    {step.done ? (
                      <CheckCircle2 className="h-5 w-5 shrink-0 text-teal-600 dark:text-teal-400" aria-hidden />
                    ) : (
                      <Circle className={`h-5 w-5 shrink-0 ${isNext ? 'text-primary' : 'text-muted-foreground/50'}`} aria-hidden />
                    )}
                    <div className="min-w-0 flex-1">
                      <p className={`text-sm font-medium ${step.done ? 'text-muted-foreground line-through' : 'text-foreground'}`}>
                        {step.title}
                      </p>
                      {!step.done && <p className="text-xs text-muted-foreground">{step.desc}</p>}
                    </div>
                    {!step.done && (
                      <Link
                        href={step.href}
                        className={`inline-flex h-9 shrink-0 items-center rounded-lg px-3 text-sm font-semibold transition ${
                          isNext
                            ? 'bg-primary text-primary-foreground shadow-sm hover:bg-primary/90'
                            : 'border bg-card text-foreground hover:bg-accent'
                        }`}
                      >
                        {step.cta}
                      </Link>
                    )}
                  </li>
                );
              })}
            </ol>
          </section>
        )}

        {/* Processing notice — only while a document is still being prepared */}
        {processingCount > 0 && (
          <div className="flex items-center gap-3 rounded-xl border border-primary/20 bg-primary/5 px-4 py-3 text-sm">
            <Loader2 className="h-4 w-4 shrink-0 animate-spin text-primary" aria-hidden />
            <span className="text-foreground">
              {t('dashboard.processing', { count: processingCount })}{' '}
              <span className="text-muted-foreground">{t('dashboard.processingHint')}</span>
            </span>
          </div>
        )}

        <div className="grid gap-6 lg:grid-cols-[minmax(0,1fr)_360px]">
          <section className="rounded-2xl border bg-card p-5 shadow-sm sm:p-6">
            <SectionHeader title={t('dashboard.today')} href={learningPlan ? '/learning-plans' : undefined} linkLabel={t('dashboard.openPlan')} />
              {learningPlan ? (
                <div className="mt-4">
                  <div className="text-sm font-medium text-foreground">{learningPlan.title}</div>
                  <div className="mt-3 h-2 overflow-hidden rounded-full bg-muted">
                    <div
                      className="h-full rounded-full bg-primary transition-all"
                      style={{ width: `${Math.min(100, learningPlan.completion_percentage)}%` }}
                    />
                  </div>
                  <div className="mt-2 text-xs text-muted-foreground">
                    {t('dashboard.dayProgress', { current: learningPlan.current_day, total: learningPlan.total_days, percent: Math.round(learningPlan.completion_percentage) })}
                  </div>

                  {todayTask && (
                    <div className="mt-4 rounded-lg border bg-background p-4">
                      <p className="mt-1 text-sm font-medium text-foreground">{todayTask.title}</p>
                      {!todayTask.is_completed ? (
                        <button
                          onClick={() => completeDay(todayTask.day_number)}
                          disabled={completingDay !== null}
                          className="mt-3 inline-flex h-9 items-center rounded-lg bg-primary px-3 text-xs font-semibold text-primary-foreground transition hover:bg-primary/90 disabled:opacity-50"
                        >
                          {completingDay === todayTask.day_number ? t('dashboard.saving') : t('dashboard.markDone')}
                        </button>
                      ) : (
                        <p className="mt-2 text-xs font-medium text-teal-700 dark:text-teal-300">{t('dashboard.completed')}</p>
                      )}
                    </div>
                  )}
                </div>
              ) : (
                <div className="mt-4">
                  <p className="text-sm text-muted-foreground">{t('dashboard.noPlan')}</p>
                  <Link
                    href="/learning-plans/generate"
                    className="mt-4 inline-flex h-10 items-center rounded-lg border bg-background px-4 text-sm font-semibold text-foreground transition hover:bg-accent"
                  >
                    {t('dashboard.createPlan')}
                  </Link>
                </div>
              )}
          </section>

          <section className="rounded-2xl border bg-card p-5 shadow-sm sm:p-6">
            <SectionHeader title={t('dashboard.recentDocuments')} href="/documents" linkLabel={t('dashboard.viewAll')} />
            <div className="mt-4">
              <DocumentList documents={documents.slice(0, 3)} formatDate={formatDate} emptyTitle={t('dashboard.noDocuments')} uploadLabel={t('dashboard.uploadDocument')} />
            </div>
          </section>
        </div>
      </div>
    </AppShell>
  );
}

function SectionHeader({
  title,
  href,
  linkLabel,
}: {
  title: string;
  href?: string;
  linkLabel?: string;
}) {
  return (
    <div className="flex items-start justify-between gap-3">
      <div>
        <h2 className="text-lg font-semibold">{title}</h2>
      </div>
      {href && linkLabel && (
        <Link href={href} className="shrink-0 whitespace-nowrap text-sm font-semibold text-primary hover:opacity-80">
          {linkLabel}
        </Link>
      )}
    </div>
  );
}

function DocumentList({
  documents,
  formatDate,
  emptyTitle,
  uploadLabel,
}: {
  documents: Document[];
  formatDate: (value: string | Date) => string;
  emptyTitle: string;
  uploadLabel: string;
}) {
  if (documents.length === 0) {
    return <EmptyState title={emptyTitle} href="/documents/upload" label={uploadLabel} />;
  }

  return (
    <div className="divide-y divide-border overflow-hidden rounded-lg border">
      {documents.map((doc) => (
        <div key={doc.id} className="flex items-center gap-3 px-4 py-3">
          <span className="flex h-9 w-9 shrink-0 items-center justify-center rounded-lg bg-muted text-muted-foreground">
            <FileText className="h-4 w-4" />
          </span>
          <div className="min-w-0 flex-1">
            <div className="truncate text-sm font-medium text-foreground">{doc.title}</div>
            <div className="mt-0.5 truncate text-xs text-muted-foreground">
              {formatDate(doc.created_at)}
            </div>
          </div>
          <StatusBadge status={doc.status} />
        </div>
      ))}
    </div>
  );
}

function EmptyState({ title, href, label }: { title: string; href: string; label: string }) {
  return (
    <div className="rounded-lg border border-dashed bg-muted/30 p-8 text-center">
      <p className="text-sm font-medium text-foreground">{title}</p>
      <Link
        href={href}
        className="mt-4 inline-flex h-10 items-center rounded-lg bg-primary px-4 text-sm font-semibold text-primary-foreground transition hover:bg-primary/90"
      >
        {label}
      </Link>
    </div>
  );
}
