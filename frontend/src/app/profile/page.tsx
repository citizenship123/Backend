'use client';

import { FormEvent, useCallback, useEffect, useState } from 'react';
import Link from 'next/link';
import {
  AlertTriangle,
  BookOpenCheck,
  Brain,
  CalendarDays,
  CheckCircle2,
  Crown,
  FileText,
  Flame,
  MessageSquareText,
  Pencil,
  Sparkles,
  Tags,
  Target,
  TrendingUp,
  Trophy,
  X,
} from 'lucide-react';
import { AppShell } from '@/components/app-shell';
import {
  Badge,
  Card,
  EmptyState,
  PrimaryButton,
  SecondaryButton,
  Skeleton,
  StatCard,
  TrendChart,
} from '@/components/ui';
import { api, ProfileStats } from '@/lib/api';

function formatPercent(value?: number | null) {
  if (value === null || value === undefined) return '—';
  return `${Math.round(value)}%`;
}

function formatDate(value?: string | null) {
  if (!value) return null;
  const date = new Date(value);
  if (Number.isNaN(date.getTime())) return null;
  return date.toLocaleDateString('en-US', { year: 'numeric', month: 'long', day: 'numeric' });
}

function ProgressBar({ percentage }: { percentage: number }) {
  return (
    <div className="h-2 w-full rounded-full bg-muted">
      <div
        className="h-2 rounded-full bg-primary transition-all"
        style={{ width: `${Math.min(100, Math.max(0, percentage))}%` }}
      />
    </div>
  );
}

function UsageMeter({
  label,
  used,
  limit,
}: {
  label: string;
  used: number;
  limit?: number | null;
}) {
  if (limit === null || limit === undefined) {
    return (
      <div>
        <div className="mb-1.5 flex items-center justify-between text-sm">
          <span className="font-medium">{label}</span>
          <Badge tone="success">Unlimited</Badge>
        </div>
      </div>
    );
  }
  const pct = limit > 0 ? (used / limit) * 100 : 0;
  return (
    <div>
      <div className="mb-1.5 flex items-center justify-between text-sm">
        <span className="font-medium">{label}</span>
        <span className="text-xs text-muted-foreground">
          {used} of {limit} used
        </span>
      </div>
      <ProgressBar percentage={pct} />
    </div>
  );
}

function GoalForm({
  initialTitle = '',
  initialDescription = '',
  initialDate = '',
  saving,
  submitLabel,
  onSubmit,
  onCancel,
}: {
  initialTitle?: string;
  initialDescription?: string;
  initialDate?: string;
  saving: boolean;
  submitLabel: string;
  onSubmit: (data: { title: string; description?: string; target_date?: string }) => void;
  onCancel?: () => void;
}) {
  const [title, setTitle] = useState(initialTitle);
  const [description, setDescription] = useState(initialDescription);
  const [targetDate, setTargetDate] = useState(initialDate);

  const handleSubmit = (e: FormEvent) => {
    e.preventDefault();
    if (!title.trim()) return;
    onSubmit({
      title: title.trim(),
      description: description.trim() || undefined,
      target_date: targetDate || undefined,
    });
  };

  const inputClass =
    'w-full rounded-lg border bg-background px-3 py-2 text-sm outline-none transition focus:border-primary focus:ring-2 focus:ring-primary/20';

  return (
    <form onSubmit={handleSubmit} className="space-y-3">
      <div>
        <label htmlFor="goal-title" className="mb-1 block text-sm font-medium">
          Goal title <span className="text-destructive">*</span>
        </label>
        <input
          id="goal-title"
          type="text"
          value={title}
          onChange={(e) => setTitle(e.target.value)}
          placeholder="e.g. Master Organic Chemistry basics"
          required
          className={inputClass}
        />
      </div>
      <div>
        <label htmlFor="goal-description" className="mb-1 block text-sm font-medium">
          Description <span className="text-muted-foreground">(optional)</span>
        </label>
        <textarea
          id="goal-description"
          value={description}
          onChange={(e) => setDescription(e.target.value)}
          placeholder="What does success look like?"
          rows={2}
          className={inputClass}
        />
      </div>
      <div>
        <label htmlFor="goal-date" className="mb-1 block text-sm font-medium">
          Target date <span className="text-muted-foreground">(optional)</span>
        </label>
        <input
          id="goal-date"
          type="date"
          value={targetDate}
          onChange={(e) => setTargetDate(e.target.value)}
          className={inputClass}
        />
      </div>
      <div className="flex items-center gap-2 pt-1">
        <PrimaryButton type="submit" disabled={saving || !title.trim()}>
          {saving ? 'Saving…' : submitLabel}
        </PrimaryButton>
        {onCancel && (
          <SecondaryButton onClick={onCancel} disabled={saving}>
            Cancel
          </SecondaryButton>
        )}
      </div>
    </form>
  );
}

export default function ProfilePage() {
  const [stats, setStats] = useState<ProfileStats | null>(null);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);
  const [editingGoal, setEditingGoal] = useState(false);
  const [savingGoal, setSavingGoal] = useState(false);
  const [goalError, setGoalError] = useState<string | null>(null);

  const fetchStats = useCallback(async (showSkeleton = false) => {
    if (showSkeleton) setLoading(true);
    try {
      const data = await api.getProfileStats();
      setStats(data);
      setError(null);
    } catch (err) {
      setError(err instanceof Error ? err.message : 'Failed to load your profile stats.');
    } finally {
      setLoading(false);
    }
  }, []);

  useEffect(() => {
    void fetchStats(true);
  }, [fetchStats]);

  const saveGoal = async (data: { title: string; description?: string; target_date?: string }) => {
    setSavingGoal(true);
    setGoalError(null);
    try {
      if (stats?.active_goal) {
        await api.updateLearningGoal(stats.active_goal.id, data);
      } else {
        await api.createLearningGoal(data);
      }
      setEditingGoal(false);
      await fetchStats();
    } catch (err) {
      setGoalError(err instanceof Error ? err.message : 'Failed to save your goal.');
    } finally {
      setSavingGoal(false);
    }
  };

  const isPremium = stats?.usage?.is_premium ?? stats?.plan?.toLowerCase() !== 'free';
  const memberSince = formatDate(stats?.member_since);
  const goal = stats?.active_goal;
  const goalTargetDate = formatDate(goal?.target_date);

  return (
    <AppShell title="Profile & Progress">
      {loading ? (
        <div className="space-y-6">
          <div className="grid grid-cols-1 gap-4 sm:grid-cols-2 lg:grid-cols-4">
            {Array.from({ length: 4 }).map((_, i) => (
              <Skeleton key={i} className="h-28" />
            ))}
          </div>
          <div className="grid grid-cols-1 gap-4 sm:grid-cols-2 lg:grid-cols-4">
            {Array.from({ length: 4 }).map((_, i) => (
              <Skeleton key={i} className="h-28" />
            ))}
          </div>
          <Skeleton className="h-52" />
          <div className="grid grid-cols-1 gap-6 lg:grid-cols-2">
            <Skeleton className="h-64" />
            <Skeleton className="h-64" />
          </div>
        </div>
      ) : error ? (
        <Card className="border-destructive/30 bg-destructive/5 p-6">
          <div className="flex items-start gap-3">
            <AlertTriangle className="mt-0.5 h-5 w-5 shrink-0 text-destructive" />
            <div>
              <p className="font-medium text-destructive">
                Could not load your profile
              </p>
              <p className="mt-1 text-sm text-muted-foreground">{error}</p>
              <SecondaryButton className="mt-4" onClick={() => void fetchStats(true)}>
                Try again
              </SecondaryButton>
            </div>
          </div>
        </Card>
      ) : stats ? (
        <div className="space-y-6">
          {/* Quiz performance stats */}
          <div className="grid grid-cols-1 gap-4 sm:grid-cols-2 lg:grid-cols-4">
            <StatCard
              icon={BookOpenCheck}
              label="Sessions completed"
              value={stats.sessions_completed}
              hint="Finished quiz attempts"
            />
            <StatCard
              icon={TrendingUp}
              label="Average score"
              value={formatPercent(stats.average_score)}
              hint="Across all sessions"
              accent="bg-teal-500/15 text-teal-700 dark:text-teal-300"
            />
            <StatCard
              icon={Trophy}
              label="Best score"
              value={formatPercent(stats.best_score)}
              hint="Your personal record"
              accent="bg-amber-500/15 text-amber-600 dark:text-amber-400"
            />
            <StatCard
              icon={CheckCircle2}
              label="Pass rate"
              value={formatPercent(stats.pass_rate)}
              hint="Sessions above passing score"
            />
          </div>

          {/* Activity stats */}
          <div className="grid grid-cols-1 gap-4 sm:grid-cols-2 lg:grid-cols-4">
            <StatCard icon={FileText} label="Documents" value={stats.documents_count} />
            <StatCard
              icon={MessageSquareText}
              label="Conversations"
              value={stats.conversations_count}
            />
            <StatCard
              icon={Brain}
              label="Open gaps"
              value={stats.knowledge_gaps_open}
              hint={`${stats.knowledge_gaps_resolved} resolved`}
              accent={
                stats.knowledge_gaps_open > 0
                  ? 'bg-red-500/15 text-red-600 dark:text-red-400'
                  : 'bg-teal-500/15 text-teal-700 dark:text-teal-300'
              }
            />
            <StatCard
              icon={Flame}
              label="Current streak"
              value={stats.current_streak ?? 0}
              hint={`Best streak: ${stats.best_streak ?? 0} days`}
              accent="bg-amber-500/15 text-amber-600 dark:text-amber-400"
            />
          </div>

          {/* Score trend */}
          <Card className="p-5 sm:p-6">
            <div className="mb-4 flex items-center gap-2">
              <TrendingUp className="h-4 w-4 text-primary" aria-hidden />
              <h2 className="font-serif text-lg font-medium">Knowledge score trend</h2>
            </div>
            {stats.score_trend.length > 0 ? (
              <div>
                <TrendChart points={stats.score_trend} height={140} />
                <div className="mt-2 flex justify-between text-xs text-muted-foreground">
                  <span>{new Date(stats.score_trend[0].date).toLocaleDateString()}</span>
                  <span>
                    {new Date(
                      stats.score_trend[stats.score_trend.length - 1].date
                    ).toLocaleDateString()}
                  </span>
                </div>
              </div>
            ) : (
              <div className="flex flex-col items-center justify-center py-10 text-center">
                <span className="mb-3 flex h-11 w-11 items-center justify-center rounded-full bg-muted">
                  <TrendingUp className="h-5 w-5 text-muted-foreground" />
                </span>
                <p className="text-sm font-medium">No trend data yet</p>
                <p className="mt-1 text-sm text-muted-foreground">
                  Complete quizzes to see your trend.
                </p>
              </div>
            )}
          </Card>

          <div className="grid grid-cols-1 gap-6 lg:grid-cols-2">
            {/* Learning goal */}
            <Card className="p-5 sm:p-6">
              <div className="mb-4 flex items-center justify-between gap-2">
                <div className="flex items-center gap-2">
                  <Target className="h-4 w-4 text-primary" aria-hidden />
                  <h2 className="font-serif text-lg font-medium">Learning goal</h2>
                </div>
                {goal && (
                  <SecondaryButton
                    className="!px-3 !py-1.5 text-xs"
                    onClick={() => {
                      setGoalError(null);
                      setEditingGoal((v) => !v);
                    }}
                  >
                    {editingGoal ? (
                      <>
                        <X className="h-3.5 w-3.5" /> Close
                      </>
                    ) : (
                      <>
                        <Pencil className="h-3.5 w-3.5" /> Edit
                      </>
                    )}
                  </SecondaryButton>
                )}
              </div>

              {goalError && (
                <p className="mb-3 rounded-lg border border-destructive/30 bg-destructive/5 px-3 py-2 text-sm text-destructive">
                  {goalError}
                </p>
              )}

              {goal && !editingGoal ? (
                <div className="space-y-4">
                  <div>
                    <div className="flex flex-wrap items-center gap-2">
                      <h3 className="font-medium">{goal.title}</h3>
                      {goal.days_remaining !== null && goal.days_remaining !== undefined && (
                        <Badge tone={goal.days_remaining < 7 ? 'warning' : 'info'}>
                          {goal.days_remaining <= 0
                            ? 'Due now'
                            : `${goal.days_remaining} day${goal.days_remaining === 1 ? '' : 's'} left`}
                        </Badge>
                      )}
                    </div>
                    {goal.description && (
                      <p className="mt-1 text-sm text-muted-foreground">{goal.description}</p>
                    )}
                    {goalTargetDate && (
                      <p className="mt-2 flex items-center gap-1.5 text-xs text-muted-foreground">
                        <CalendarDays className="h-3.5 w-3.5" />
                        Target: {goalTargetDate}
                      </p>
                    )}
                  </div>
                  <div>
                    <div className="mb-1.5 flex items-center justify-between text-sm">
                      <span className="text-muted-foreground">Progress</span>
                      <span className="font-medium">
                        {Math.round(goal.progress_percentage)}%
                      </span>
                    </div>
                    <ProgressBar percentage={goal.progress_percentage} />
                  </div>
                </div>
              ) : goal && editingGoal ? (
                <GoalForm
                  initialTitle={goal.title}
                  initialDescription={goal.description ?? ''}
                  initialDate={goal.target_date ? goal.target_date.slice(0, 10) : ''}
                  saving={savingGoal}
                  submitLabel="Save changes"
                  onSubmit={saveGoal}
                  onCancel={() => setEditingGoal(false)}
                />
              ) : (
                <div>
                  <p className="mb-4 text-sm text-muted-foreground">
                    Set a goal to keep your learning on track. It will show up here with a
                    progress bar and countdown.
                  </p>
                  <GoalForm saving={savingGoal} submitLabel="Create goal" onSubmit={saveGoal} />
                </div>
              )}
            </Card>

            {/* Plan & usage */}
            <Card className="p-5 sm:p-6">
              <div className="mb-4 flex items-center justify-between gap-2">
                <div className="flex items-center gap-2">
                  <Sparkles className="h-4 w-4 text-primary" aria-hidden />
                  <h2 className="font-serif text-lg font-medium">Plan &amp; usage</h2>
                </div>
                <Badge tone={isPremium ? 'warning' : 'default'}>
                  {isPremium ? (
                    <span className="inline-flex items-center gap-1">
                      <Crown className="h-3 w-3" /> Premium
                    </span>
                  ) : (
                    'Free'
                  )}
                </Badge>
              </div>

              <div className="space-y-4">
                {isPremium ? (
                  <p className="rounded-lg bg-muted/50 px-3 py-2.5 text-sm text-muted-foreground">
                    You have unlimited quizzes and document uploads. Enjoy!
                  </p>
                ) : null}
                <UsageMeter
                  label="Quizzes today"
                  used={stats.usage.quizzes_today}
                  limit={stats.usage.quiz_daily_limit}
                />
                <UsageMeter
                  label="Documents"
                  used={stats.usage.documents_count}
                  limit={stats.usage.document_limit}
                />

                {!isPremium && (
                  <Link
                    href="/pricing"
                    className="inline-flex h-10 items-center justify-center gap-2 rounded-lg bg-primary px-4 text-sm font-semibold text-primary-foreground shadow-sm transition hover:bg-primary/90"
                  >
                    <Crown className="h-4 w-4" aria-hidden />
                    Upgrade to Premium
                  </Link>
                )}

                {memberSince && (
                  <p className="flex items-center gap-1.5 border-t pt-4 text-xs text-muted-foreground">
                    <CalendarDays className="h-3.5 w-3.5" />
                    Member since {memberSince}
                  </p>
                )}
              </div>
            </Card>
          </div>

          {/* Topics covered */}
          <Card className="p-5 sm:p-6">
            <div className="mb-4 flex items-center gap-2">
              <Tags className="h-4 w-4 text-primary" aria-hidden />
              <h2 className="font-serif text-lg font-medium">Topics covered</h2>
            </div>
            {stats.topics_covered.length > 0 ? (
              <div className="flex flex-wrap gap-2">
                {stats.topics_covered.map((topic) => (
                  <Badge key={topic} tone="info">
                    {topic}
                  </Badge>
                ))}
              </div>
            ) : (
              <p className="text-sm text-muted-foreground">
                No topics yet — upload documents and take quizzes to start covering ground.
              </p>
            )}
          </Card>
        </div>
      ) : (
        <EmptyState
          icon={Sparkles}
          title="No profile data yet"
          description="Start learning and your stats will appear here."
        />
      )}
    </AppShell>
  );
}
