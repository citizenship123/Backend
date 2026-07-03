'use client';

import { useEffect, useMemo, useState } from 'react';
import { useRouter } from 'next/navigation';
import Link from 'next/link';
import { AppShell } from '@/components/app-shell';
import {
  ArrowRight,
  BookOpenCheck,
  CalendarDays,
  FileText,
  MessageSquareText,
  Plus,
  Sparkles,
  Target,
  Trash2,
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

  useEffect(() => {
    const token = localStorage.getItem('access_token');
    if (!token) {
      router.push('/login');
      return;
    }
    void fetchDashboardData();
  }, [router]);

  const fetchDashboardData = async () => {
    const token = localStorage.getItem('access_token');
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
  };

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
    const token = localStorage.getItem('access_token');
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
            <Link
              href="/chat"
              className="inline-flex h-10 items-center rounded-lg border bg-card px-4 text-sm font-semibold text-foreground shadow-sm transition hover:bg-accent"
            >
              <MessageSquareText className="mr-2 h-4 w-4" />
              Chat
            </Link>
          </div>
        </div>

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

            {/* Next steps */}
            <div className="rounded-xl border bg-card p-5 shadow-sm">
              <h2 className="font-serif text-lg font-medium">Next steps</h2>
              <div className="mt-4 space-y-3">
                <Action href="/documents/upload" icon={FileText} title="Upload material" copy="PDF, DOCX, TXT, MD, or pasted text." />
                <Action href="/chat" icon={MessageSquareText} title="Ask your documents" copy="Get grounded, cited answers." />
                <Action href="/gaps" icon={Target} title="Review knowledge gaps" copy="See what to study next from quiz results." />
              </div>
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

function Action({
  href,
  icon: Icon,
  title,
  copy,
}: {
  href: string;
  icon: typeof FileText;
  title: string;
  copy: string;
}) {
  return (
    <Link href={href} className="flex gap-3 rounded-lg border p-3 transition hover:border-primary/40 hover:bg-accent/50">
      <span className="mt-0.5 flex h-8 w-8 shrink-0 items-center justify-center rounded-lg bg-primary/10 text-primary">
        <Icon className="h-4 w-4" />
      </span>
      <span>
        <span className="block text-sm font-semibold text-foreground">{title}</span>
        <span className="mt-0.5 block text-xs leading-5 text-muted-foreground">{copy}</span>
      </span>
    </Link>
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
