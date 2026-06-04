'use client';

import { useEffect, useMemo, useState } from 'react';
import { useRouter } from 'next/navigation';
import Link from 'next/link';
import { ThemeToggle } from '@/components/theme-toggle';
import {
  BookOpenCheck,
  CalendarDays,
  FileText,
  Layers3,
  LogOut,
  MessageSquareText,
  Plus,
  Sparkles,
  Target,
} from 'lucide-react';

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

const tabs = [
  { id: 'overview', label: 'Overview', icon: Sparkles },
  { id: 'documents', label: 'Documents', icon: FileText },
  { id: 'quizzes', label: 'Quizzes', icon: BookOpenCheck },
  { id: 'plan', label: 'Plan', icon: CalendarDays },
  { id: 'chat', label: 'Chat', icon: MessageSquareText },
];

export default function DashboardPage() {
  const router = useRouter();
  const [user, setUser] = useState<User | null>(null);
  const [documents, setDocuments] = useState<Document[]>([]);
  const [learningPlan, setLearningPlan] = useState<LearningPlan | null>(null);
  const [recentQuizzes, setRecentQuizzes] = useState<Quiz[]>([]);
  const [loading, setLoading] = useState(true);
  const [activeTab, setActiveTab] = useState('overview');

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
      if (planRes.ok) setLearningPlan(await planRes.json());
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

  const handleLogout = () => {
    localStorage.removeItem('access_token');
    localStorage.removeItem('refresh_token');
    router.push('/login');
  };

  const completedDocuments = useMemo(() => {
    return documents.filter((doc) => doc.status === 'completed').length;
  }, [documents]);

  if (loading) {
    return (
      <div className="flex min-h-screen items-center justify-center bg-background text-muted-foreground">
        <div className="h-5 w-5 animate-spin rounded-full border-2 border-primary border-t-transparent" />
        <span className="ml-3 text-sm font-medium">Loading workspace</span>
      </div>
    );
  }

  return (
    <div className="min-h-screen bg-background text-foreground">
      <header className="sticky top-0 z-20 border-b border-border/80 bg-background/90 backdrop-blur">
        <div className="mx-auto flex h-16 max-w-7xl items-center justify-between px-4 sm:px-6 lg:px-8">
          <Link href="/" className="flex items-center gap-2 text-lg font-semibold">
            <span className="flex h-9 w-9 items-center justify-center rounded-lg bg-primary text-primary-foreground">
              <Layers3 className="h-5 w-5" />
            </span>
            Ilm AI
          </Link>
          <div className="flex items-center gap-3">
            <ThemeToggle />
            <div className="hidden text-right sm:block">
              <div className="text-sm font-medium text-foreground">{user?.full_name || 'Learner'}</div>
              <div className="text-xs text-muted-foreground">{user?.email}</div>
            </div>
            <button
              onClick={handleLogout}
              className="inline-flex h-9 items-center justify-center rounded-md border border-border bg-background px-3 text-sm font-medium text-foreground hover:bg-accent hover:text-accent-foreground"
            >
              <LogOut className="mr-2 h-4 w-4" />
              Logout
            </button>
          </div>
        </div>
      </header>

      <main className="mx-auto max-w-7xl px-4 py-6 sm:px-6 lg:px-8">
        <div className="mb-6 flex flex-col gap-4 lg:flex-row lg:items-end lg:justify-between">
          <div>
            <p className="text-sm font-medium text-primary">Private learning workspace</p>
            <h1 className="mt-1 text-3xl font-semibold tracking-tight">Dashboard</h1>
          </div>
          <div className="flex flex-wrap gap-2">
            <Link href="/documents/upload" className="inline-flex h-10 items-center rounded-md bg-primary px-4 text-sm font-semibold text-primary-foreground hover:opacity-90">
              <Plus className="mr-2 h-4 w-4" />
              Upload
            </Link>
            <Link href="/quizzes/generate" className="inline-flex h-10 items-center rounded-md border border-border bg-background px-4 text-sm font-semibold text-foreground hover:bg-accent hover:text-accent-foreground">
              <BookOpenCheck className="mr-2 h-4 w-4" />
              Quiz
            </Link>
            <Link href="/chat" className="inline-flex h-10 items-center rounded-md border border-border bg-background px-4 text-sm font-semibold text-foreground hover:bg-accent hover:text-accent-foreground">
              <MessageSquareText className="mr-2 h-4 w-4" />
              Chat
            </Link>
          </div>
        </div>

        <div className="mb-6 overflow-x-auto rounded-lg border border-border bg-card p-1">
          <div className="flex min-w-max gap-1">
            {tabs.map((tab) => {
              const Icon = tab.icon;
              return (
                <button
                  key={tab.id}
                  onClick={() => setActiveTab(tab.id)}
                  className={`inline-flex h-10 items-center rounded-md px-3 text-sm font-medium transition ${
                    activeTab === tab.id
                      ? 'bg-foreground text-background'
                      : 'text-muted-foreground hover:bg-accent hover:text-accent-foreground'
                  }`}
                >
                  <Icon className="mr-2 h-4 w-4" />
                  {tab.label}
                </button>
              );
            })}
          </div>
        </div>

        {activeTab === 'overview' && (
          <div className="grid gap-6 lg:grid-cols-[1fr_360px]">
            <section className="space-y-6">
              <div className="grid gap-4 sm:grid-cols-2 xl:grid-cols-4">
                <Metric label="Documents" value={documents.length.toString()} detail={`${completedDocuments} processed`} icon={FileText} />
                <Metric label="Quizzes" value={recentQuizzes.length.toString()} detail="Generated sessions" icon={BookOpenCheck} />
                <Metric
                  label="Plan"
                  value={learningPlan ? `${learningPlan.current_day}/${learningPlan.total_days}` : '-'}
                  detail="Current day"
                  icon={CalendarDays}
                />
                <Metric
                  label="Progress"
                  value={learningPlan ? `${Math.round(learningPlan.completion_percentage)}%` : '-'}
                  detail="Plan completion"
                  icon={Target}
                />
              </div>

              <div className="rounded-lg border border-border bg-card p-5">
                <div className="mb-4 flex items-center justify-between">
                  <div>
                    <h2 className="text-base font-semibold">Recent documents</h2>
                    <p className="text-sm text-muted-foreground">Source material available to chat, quizzes, and plans.</p>
                  </div>
                  <Link href="/documents/upload" className="text-sm font-semibold text-primary hover:opacity-80">
                    Add material
                  </Link>
                </div>
                <DocumentList documents={documents.slice(0, 5)} />
              </div>
            </section>

            <aside className="space-y-6">
              <div className="rounded-lg border border-border bg-card p-5">
                <h2 className="text-base font-semibold">Next actions</h2>
                <div className="mt-4 space-y-3">
                  <Action href="/documents/upload" icon={FileText} title="Upload material" copy="PDF, DOCX, TXT, MD, or pasted text." />
                  <Action href="/quizzes/generate" icon={BookOpenCheck} title="Generate practice" copy="Create mixed questions from processed documents." />
                  <Action href="/learning-plans/generate" icon={CalendarDays} title="Build a plan" copy="Map documents to days and goals." />
                </div>
              </div>

              <div className="rounded-lg border border-border bg-card p-5">
                <h2 className="text-base font-semibold">Active plan</h2>
                {learningPlan ? (
                  <div className="mt-4">
                    <div className="text-sm font-medium text-foreground">{learningPlan.title}</div>
                    <div className="mt-3 h-2 rounded-full bg-muted">
                      <div
                        className="h-2 rounded-full bg-primary"
                        style={{ width: `${Math.min(100, learningPlan.completion_percentage)}%` }}
                      />
                    </div>
                    <div className="mt-2 text-xs text-muted-foreground">
                      Day {learningPlan.current_day} of {learningPlan.total_days}
                    </div>
                  </div>
                ) : (
                  <Link
                    href="/learning-plans/generate"
                    className="mt-4 inline-flex h-10 items-center rounded-md border border-border bg-background px-4 text-sm font-semibold text-foreground hover:bg-accent hover:text-accent-foreground"
                  >
                    Create plan
                  </Link>
                )}
              </div>
            </aside>
          </div>
        )}

        {activeTab === 'documents' && (
          <Panel title="Documents" actionHref="/documents/upload" actionLabel="Upload document">
            <DocumentList documents={documents} />
          </Panel>
        )}

        {activeTab === 'quizzes' && (
          <Panel title="Quizzes" actionHref="/quizzes/generate" actionLabel="Generate quiz">
            {recentQuizzes.length > 0 ? (
              <div className="grid gap-3 md:grid-cols-2 xl:grid-cols-3">
                {recentQuizzes.map((quiz) => (
                  <Link key={quiz.id} href={`/quizzes/${quiz.id}`} className="rounded-lg border border-border bg-background p-4 hover:border-primary/40 hover:shadow-sm">
                    <div className="flex items-start justify-between gap-3">
                      <div>
                        <h3 className="font-semibold text-foreground">{quiz.title}</h3>
                        <p className="mt-2 text-sm text-muted-foreground">{quiz.total_questions} questions</p>
                      </div>
                      <span className="rounded-md bg-muted px-2 py-1 text-xs font-medium capitalize text-muted-foreground">
                        {quiz.difficulty}
                      </span>
                    </div>
                  </Link>
                ))}
              </div>
            ) : (
              <EmptyState title="No quizzes yet" href="/quizzes/generate" label="Generate quiz" />
            )}
          </Panel>
        )}

        {activeTab === 'plan' && (
          <Panel title="Learning plan" actionHref="/learning-plans/generate" actionLabel="Generate plan">
            {learningPlan ? (
              <div className="rounded-lg border border-border bg-background p-5">
                <h3 className="text-lg font-semibold">{learningPlan.title}</h3>
                <div className="mt-5 h-2 rounded-full bg-muted">
                  <div
                    className="h-2 rounded-full bg-primary"
                    style={{ width: `${Math.min(100, learningPlan.completion_percentage)}%` }}
                  />
                </div>
                <p className="mt-3 text-sm text-muted-foreground">
                  Day {learningPlan.current_day} of {learningPlan.total_days} - {Math.round(learningPlan.completion_percentage)}% complete
                </p>
              </div>
            ) : (
              <EmptyState title="No active learning plan" href="/learning-plans/generate" label="Generate plan" />
            )}
          </Panel>
        )}

        {activeTab === 'chat' && (
          <Panel title="AI chat" actionHref="/chat" actionLabel="Open chat">
            <div className="rounded-lg border border-border bg-background p-5">
              <div className="flex items-start gap-3">
                <MessageSquareText className="mt-1 h-5 w-5 text-primary" />
                <div>
                  <h3 className="font-semibold text-foreground">Ask from your materials</h3>
                  <p className="mt-2 text-sm leading-6 text-muted-foreground">
                    Answers use retrieved source chunks and citations from your private documents.
                  </p>
                </div>
              </div>
            </div>
          </Panel>
        )}
      </main>
    </div>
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
      <div className="rounded-lg border border-border bg-card p-4">
        <div className="flex items-center justify-between">
          <span className="text-sm font-medium text-muted-foreground">{label}</span>
          <Icon className="h-4 w-4 text-primary" />
        </div>
        <div className="mt-3 text-3xl font-semibold tracking-tight text-foreground">{value}</div>
        <div className="mt-1 text-xs text-muted-foreground">{detail}</div>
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
    <Link href={href} className="flex gap-3 rounded-lg border border-border p-3 hover:border-primary/40 hover:bg-accent/50">
      <Icon className="mt-0.5 h-4 w-4 text-primary" />
      <span>
        <span className="block text-sm font-semibold text-foreground">{title}</span>
        <span className="mt-1 block text-xs leading-5 text-muted-foreground">{copy}</span>
      </span>
    </Link>
  );
}

function Panel({
  title,
  actionHref,
  actionLabel,
  children,
}: {
  title: string;
  actionHref: string;
  actionLabel: string;
  children: React.ReactNode;
}) {
  return (
    <section className="rounded-lg border border-border bg-card p-5">
      <div className="mb-5 flex flex-col gap-3 sm:flex-row sm:items-center sm:justify-between">
        <h2 className="text-lg font-semibold">{title}</h2>
        <Link href={actionHref} className="inline-flex h-10 items-center justify-center rounded-md bg-primary px-4 text-sm font-semibold text-primary-foreground hover:opacity-90">
          <Plus className="mr-2 h-4 w-4" />
          {actionLabel}
        </Link>
      </div>
      {children}
    </section>
  );
}

function DocumentList({ documents }: { documents: Document[] }) {
  if (documents.length === 0) {
    return <EmptyState title="No documents yet" href="/documents/upload" label="Upload document" />;
  }

  return (
    <div className="overflow-hidden rounded-lg border border-border">
      <div className="hidden grid-cols-[1fr_140px_120px] border-b border-border bg-muted/50 px-4 py-3 text-xs font-semibold uppercase text-muted-foreground md:grid">
        <div>Name</div>
        <div>Status</div>
        <div>Date</div>
      </div>
      {documents.map((doc) => (
        <div key={doc.id} className="grid gap-3 border-b border-border px-4 py-4 last:border-b-0 md:grid-cols-[1fr_140px_120px] md:items-center">
          <div className="min-w-0">
            <div className="truncate text-sm font-semibold text-foreground">{doc.title}</div>
            <div className="mt-1 truncate text-xs text-muted-foreground">{doc.original_filename}</div>
          </div>
          <div>
            <span className={`inline-flex rounded-md px-2 py-1 text-xs font-semibold capitalize ${
              doc.status === 'completed'
                ? 'bg-emerald-50 text-emerald-700 dark:bg-emerald-950/30 dark:text-emerald-300'
                : doc.status === 'processing'
                ? 'bg-amber-50 text-amber-700 dark:bg-amber-950/30 dark:text-amber-300'
                : 'bg-red-50 text-red-700 dark:bg-red-950/30 dark:text-red-300'
            }`}>
              {doc.status}
            </span>
          </div>
          <div className="text-sm text-muted-foreground">{new Date(doc.created_at).toLocaleDateString()}</div>
        </div>
      ))}
    </div>
  );
}

function EmptyState({ title, href, label }: { title: string; href: string; label: string }) {
  return (
    <div className="rounded-lg border border-dashed border-border bg-muted/30 p-8 text-center">
      <p className="text-sm font-medium text-foreground">{title}</p>
      <Link href={href} className="mt-4 inline-flex h-10 items-center rounded-md bg-foreground px-4 text-sm font-semibold text-background hover:opacity-90">
        {label}
      </Link>
    </div>
  );
}
