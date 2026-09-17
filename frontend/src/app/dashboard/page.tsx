'use client';

import { useCallback, useEffect, useMemo, useState } from 'react';
import { useRouter } from 'next/navigation';
import Link from 'next/link';
import { AppShell } from '@/components/app-shell';
import {
  ArrowRight,
  BookOpenCheck,
  CalendarDays,
  CheckCircle2,
  Circle,
  FileText,
  Loader2,
  Plus,
  Sparkles,
  Target,
  Trash2,
  X,
} from 'lucide-react';
import { api } from '@/lib/api';
import { StatusBadge } from '@/components/ui';

const API_URL = process.env.NEXT_PUBLIC_API_URL || 'http://localhost:8000/api/v1';

interface User {
  id: number;
  email: string;
  full_name: string | null;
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
  const [user, setUser] = useState<User | null>(null);
  const [documents, setDocuments] = useState<Document[]>([]);
  const [learningPlan, setLearningPlan] = useState<LearningPlan | null>(null);
  const [planDays, setPlanDays] = useState<PlanDay[]>([]);
  const [completingDay, setCompletingDay] = useState<number | null>(null);
  const [recentQuizzes, setRecentQuizzes] = useState<Quiz[]>([]);
  const [loading, setLoading] = useState(true);
  const [deletingDocId, setDeletingDocId] = useState<number | null>(null);
  const [ask, setAsk] = useState('');
  const [goal, setGoal] = useState<string | null>(null);
  // Default hidden so it never flashes before we've read localStorage; the real
  // value is set in the effect below (the dashboard shows a spinner until then).
  const [onboardingDismissed, setOnboardingDismissed] = useState(true);

  const dismissOnboarding = () => {
    localStorage.setItem('ilm_onboarding_dismissed', '1');
    setOnboardingDismissed(true);
  };

  const fetchDashboardData = useCallback(async () => {
    const token = api.getToken();
    if (!token) {
      router.push('/login');
      setLoading(false);
      return;
    }
    const headers = { Authorization: `Bearer ${token}` };

    try {
      const [userRes, docsRes, planRes, quizzesRes] = await Promise.all([
        fetch(`${API_URL}/auth/me`, { headers }),
        fetch(`${API_URL}/documents?limit=20`, { headers }),
        fetch(`${API_URL}/learning/active-plan`, { headers }),
        fetch(`${API_URL}/quizzes?page=1&page_size=8`, { headers }),
      ]);

      if (userRes.ok) setUser(await userRes.json());
      if (docsRes.ok) setDocuments(await docsRes.json());
      if (planRes.ok) {
        const plan = await planRes.json();
        setLearningPlan(plan);
        if (plan?.id) {
          const daysRes = await fetch(`${API_URL}/learning/plans/${plan.id}/days`, { headers });
          if (daysRes.ok) setPlanDays(await daysRes.json());
        } else {
          setPlanDays([]);
        }
      }
      if (quizzesRes.ok) {
        const data = await quizzesRes.json();
        setRecentQuizzes(data.quizzes || []);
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
    const token = api.getToken();
    if (!token) return;
    try {
      const res = await fetch(`${API_URL}/documents?limit=20`, {
        headers: { Authorization: `Bearer ${token}` },
      });
      if (res.ok) setDocuments(await res.json());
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

  const deleteDocument = async (doc: Document) => {
    const confirmed = window.confirm(
      `Delete "${doc.title || doc.original_filename}"?\n\nThis also removes its searchable content. Existing quizzes stay, but new quizzes and chat answers will no longer use this document.`
    );
    if (!confirmed) return;

    setDeletingDocId(doc.id);
    try {
      await api.deleteDocument(doc.id);
      setDocuments((prev) => prev.filter((d) => d.id !== doc.id));
    } catch (error) {
      console.error('Error deleting document:', error);
      alert(error instanceof Error ? error.message : 'Failed to delete the document.');
    } finally {
      setDeletingDocId(null);
    }
  };

  const completeDay = async (dayNumber: number) => {
    if (!learningPlan) return;
    setCompletingDay(dayNumber);
    const token = api.getToken();
    if (!token) {
      router.push('/login');
      setCompletingDay(null);
      return;
    }
    try {
      await fetch(`${API_URL}/learning/plans/${learningPlan.id}/days/${dayNumber}/complete`, {
        method: 'POST',
        headers: { Authorization: `Bearer ${token}` },
      });
      await fetchDashboardData();
    } catch (error) {
      console.error('Error completing day:', error);
    } finally {
      setCompletingDay(null);
    }
  };

  const completedDocuments = useMemo(
    () => documents.filter((doc) => doc.status === 'completed').length,
    [documents]
  );
  const todayTask = useMemo(
    () => (learningPlan ? planDays.find((d) => d.day_number === learningPlan.current_day) : undefined),
    [planDays, learningPlan]
  );

  if (loading) {
    return (
      <div className="flex min-h-screen items-center justify-center bg-background text-muted-foreground">
        <div className="h-5 w-5 animate-spin rounded-full border-2 border-primary border-t-transparent" />
        <span className="ml-3 text-sm font-medium">Loading workspace</span>
      </div>
    );
  }

  const firstName = (user?.full_name || user?.email || 'there').split(' ')[0].split('@')[0];
  const hour = new Date().getHours();
  const greeting = hour < 12 ? 'Good morning' : hour < 18 ? 'Good afternoon' : 'Good evening';

  const onboardingSteps = [
    {
      done: documents.length > 0,
      title: 'Upload your first document',
      desc: 'Your material powers chat, quizzes, and plans.',
      href: '/documents/upload',
      cta: 'Upload',
    },
    {
      done: recentQuizzes.length > 0,
      title: 'Take your first quiz',
      desc: 'Test yourself on what you just uploaded.',
      href: '/quizzes/generate',
      cta: 'Generate a quiz',
    },
    {
      done: !!learningPlan,
      title: 'Create a study plan',
      desc: 'Turn your material into a day-by-day schedule.',
      href: goal ? `/learning-plans/generate?focus=${encodeURIComponent(goal)}` : '/learning-plans/generate',
      cta: 'Create a plan',
    },
  ];
  const showOnboarding = !onboardingDismissed && !onboardingSteps.every((s) => s.done);

  return (
    <AppShell>
      <div className="mx-auto max-w-7xl space-y-6">
        {/* Header + primary quick actions */}
        <div className="flex flex-col gap-4 sm:flex-row sm:items-end sm:justify-between">
          <div>
            <p className="text-sm font-medium text-primary">Your learning workspace</p>
            <h1 className="mt-1 text-3xl font-semibold tracking-tight">
              {greeting}, {firstName}
            </h1>
          </div>
          <div className="flex flex-wrap gap-2">
            <Link
              href="/documents/upload"
              className="inline-flex h-10 items-center rounded-lg bg-primary px-4 text-sm font-semibold text-primary-foreground shadow-sm transition hover:bg-primary/90"
            >
              <Plus className="mr-2 h-4 w-4" />
              Upload
            </Link>
            <Link
              href="/quizzes/generate"
              className="inline-flex h-10 items-center rounded-lg border bg-card px-4 text-sm font-semibold text-foreground shadow-sm transition hover:bg-accent"
            >
              <BookOpenCheck className="mr-2 h-4 w-4" />
              Quiz
            </Link>
          </div>
        </div>

        {/* First-run guide — an ordered path through the core loop for new users */}
        {showOnboarding && (
          <section className="rounded-xl border border-primary/20 bg-primary/5 p-5 shadow-sm">
            <div className="flex items-start justify-between gap-3">
              <div>
                <h2 className="font-serif text-lg font-medium">
                  {goal ? `Let's get you started with ${goal}` : 'Get started in 3 steps'}
                </h2>
                <p className="mt-0.5 text-sm text-muted-foreground">
                  Follow these to see how Ilm AI turns your material into a study loop.
                </p>
              </div>
              <button
                onClick={dismissOnboarding}
                aria-label="Dismiss getting-started guide"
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

        {/* Ask Ilm AI — the product's centre of gravity */}
        <form
          onSubmit={(e) => {
            e.preventDefault();
            const q = ask.trim();
            router.push(q ? `/chat?q=${encodeURIComponent(q)}` : '/chat');
          }}
          className="rounded-xl border bg-card p-4 shadow-sm"
        >
          <label htmlFor="ask" className="flex items-center gap-2 text-sm font-medium text-primary">
            <Sparkles className="h-4 w-4" /> Ask Ilm AI
          </label>
          <div className="mt-2 flex flex-col gap-2 sm:flex-row">
            <input
              id="ask"
              value={ask}
              onChange={(e) => setAsk(e.target.value)}
              placeholder="Ask anything about your materials — you'll get a cited answer"
              className="h-11 flex-1 rounded-lg border bg-background px-4 text-sm outline-none transition focus:border-primary focus:ring-4 focus:ring-primary/10"
            />
            <button
              type="submit"
              className="inline-flex h-11 items-center justify-center gap-2 rounded-lg bg-primary px-5 text-sm font-semibold text-primary-foreground shadow-sm transition hover:bg-primary/90"
            >
              Ask <ArrowRight className="h-4 w-4" />
            </button>
          </div>
        </form>

        {/* Processing notice — only while a document is still being prepared */}
        {processingCount > 0 && (
          <div className="flex items-center gap-3 rounded-xl border border-primary/20 bg-primary/5 px-4 py-3 text-sm">
            <Loader2 className="h-4 w-4 shrink-0 animate-spin text-primary" aria-hidden />
            <span className="text-foreground">
              Preparing {processingCount} document{processingCount === 1 ? '' : 's'}…
              <span className="text-muted-foreground">
                {' '}
                quizzes and chat will use {processingCount === 1 ? 'it' : 'them'} as soon as
                {processingCount === 1 ? ' it is' : ' they are'} ready.
              </span>
            </span>
          </div>
        )}

        {/* Metrics */}
        <div className="grid gap-4 sm:grid-cols-2 xl:grid-cols-4">
          <Metric label="Documents" value={documents.length.toString()} detail={`${completedDocuments} ready to use`} icon={FileText} />
          <Metric label="Quizzes" value={recentQuizzes.length.toString()} detail="Generated sessions" icon={BookOpenCheck} />
          <Metric
            label="Plan day"
            value={learningPlan ? `${learningPlan.current_day}/${learningPlan.total_days}` : '—'}
            detail={learningPlan ? 'Current day' : 'No active plan'}
            icon={CalendarDays}
          />
          <Metric
            label="Progress"
            value={learningPlan ? `${Math.round(learningPlan.completion_percentage)}%` : '—'}
            detail="Plan completion"
            icon={Target}
          />
        </div>

        {/* Main hub: recent work + right rail */}
        <div className="grid gap-6 lg:grid-cols-[1fr_360px]">
          <section className="space-y-6">
            {/* Recent documents */}
            <div className="rounded-xl border bg-card p-5 shadow-sm">
              <SectionHeader
                title="Recent documents"
                subtitle="Source material powering your chat, quizzes, and plans."
                href="/documents"
                linkLabel="All documents"
              />
              <div className="mt-4">
                <DocumentList documents={documents.slice(0, 5)} onDelete={deleteDocument} deletingId={deletingDocId} />
              </div>
            </div>

            {/* Recent quizzes */}
            <div className="rounded-xl border bg-card p-5 shadow-sm">
              <SectionHeader
                title="Recent quizzes"
                subtitle="Practice sessions generated from your materials."
                href="/quizzes/generate"
                linkLabel="New quiz"
              />
              <div className="mt-4">
                {recentQuizzes.length > 0 ? (
                  <div className="grid gap-3 sm:grid-cols-2">
                    {recentQuizzes.slice(0, 4).map((quiz) => (
                      <Link
                        key={quiz.id}
                        href={`/quizzes/${quiz.id}`}
                        className="group rounded-lg border bg-background p-4 transition hover:border-primary/40 hover:shadow-sm"
                      >
                        <div className="flex items-start justify-between gap-3">
                          <h3 className="font-medium text-foreground">{quiz.title}</h3>
                          <span className="shrink-0 rounded-md bg-muted px-2 py-1 text-xs font-medium capitalize text-muted-foreground">
                            {quiz.difficulty}
                          </span>
                        </div>
                        <p className="mt-2 flex items-center gap-1 text-sm text-muted-foreground">
                          {quiz.total_questions} questions
                          <ArrowRight className="h-3.5 w-3.5 opacity-0 transition group-hover:translate-x-0.5 group-hover:opacity-100" />
                        </p>
                      </Link>
                    ))}
                  </div>
                ) : (
                  <EmptyState title="No quizzes yet" href="/quizzes/generate" label="Generate a quiz" />
                )}
              </div>
            </div>
          </section>

          <aside className="space-y-6">
            {/* Active plan / today's focus */}
            <div className="rounded-xl border bg-card p-5 shadow-sm">
              <SectionHeader title="Active plan" href={learningPlan ? '/learning-plans' : undefined} linkLabel="View" />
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
                    Day {learningPlan.current_day} of {learningPlan.total_days} · {Math.round(learningPlan.completion_percentage)}% done
                  </div>

                  {todayTask && (
                    <div className="mt-4 rounded-lg border bg-background p-3">
                      <p className="text-xs font-semibold uppercase tracking-wide text-primary">Today</p>
                      <p className="mt-1 text-sm font-medium text-foreground">{todayTask.title}</p>
                      {!todayTask.is_completed ? (
                        <button
                          onClick={() => completeDay(todayTask.day_number)}
                          disabled={completingDay !== null}
                          className="mt-3 inline-flex h-9 items-center rounded-lg bg-primary px-3 text-xs font-semibold text-primary-foreground transition hover:bg-primary/90 disabled:opacity-50"
                        >
                          {completingDay === todayTask.day_number ? 'Saving…' : 'Mark today done'}
                        </button>
                      ) : (
                        <p className="mt-2 text-xs font-medium text-teal-700 dark:text-teal-300">Completed ✓</p>
                      )}
                    </div>
                  )}
                </div>
              ) : (
                <div className="mt-4">
                  <p className="text-sm text-muted-foreground">Turn your documents into a day-by-day study schedule.</p>
                  <Link
                    href="/learning-plans/generate"
                    className="mt-4 inline-flex h-10 items-center rounded-lg border bg-background px-4 text-sm font-semibold text-foreground transition hover:bg-accent"
                  >
                    Create a plan
                  </Link>
                </div>
              )}
            </div>

          </aside>
        </div>
      </div>
    </AppShell>
  );
}

function Metric({
  label,
  value,
  detail,
  icon: Icon,
}: {
  label: string;
  value: string;
  detail: string;
  icon: typeof FileText;
}) {
  return (
    <div className="rounded-xl border bg-card p-4 shadow-sm">
      <div className="flex items-center justify-between">
        <span className="text-sm font-medium text-muted-foreground">{label}</span>
        <span className="flex h-8 w-8 items-center justify-center rounded-lg bg-primary/10 text-primary">
          <Icon className="h-4 w-4" />
        </span>
      </div>
      <div className="mt-3 font-serif text-3xl font-semibold tracking-tight tabular-nums text-foreground">{value}</div>
      <div className="mt-1 text-xs text-muted-foreground">{detail}</div>
    </div>
  );
}

function SectionHeader({
  title,
  subtitle,
  href,
  linkLabel,
}: {
  title: string;
  subtitle?: string;
  href?: string;
  linkLabel?: string;
}) {
  return (
    <div className="flex items-start justify-between gap-3">
      <div>
        <h2 className="font-serif text-lg font-medium">{title}</h2>
        {subtitle && <p className="mt-0.5 text-sm text-muted-foreground">{subtitle}</p>}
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
  onDelete,
  deletingId,
}: {
  documents: Document[];
  onDelete?: (doc: Document) => void;
  deletingId?: number | null;
}) {
  if (documents.length === 0) {
    return <EmptyState title="No documents yet" href="/documents/upload" label="Upload a document" />;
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
              {new Date(doc.created_at).toLocaleDateString()}
            </div>
          </div>
          <StatusBadge status={doc.status} />
          {onDelete && (
            <button
              onClick={() => onDelete(doc)}
              disabled={deletingId != null}
              aria-label={`Delete ${doc.title}`}
              title="Delete document"
              className="inline-flex h-9 w-9 shrink-0 items-center justify-center rounded-lg border text-muted-foreground transition hover:border-destructive/40 hover:bg-destructive/10 hover:text-destructive disabled:opacity-40"
            >
              {deletingId === doc.id ? (
                <span className="h-4 w-4 animate-spin rounded-full border-2 border-current border-t-transparent" />
              ) : (
                <Trash2 className="h-4 w-4" />
              )}
            </button>
          )}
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
