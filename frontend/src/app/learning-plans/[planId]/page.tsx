'use client';

import { useCallback, useEffect, useState } from 'react';
import Link from 'next/link';
import { useParams } from 'next/navigation';
import {
  AlertTriangle,
  ArrowLeft,
  BookOpen,
  CalendarCheck,
  CalendarDays,
  Check,
  Clock,
  Loader2,
  Timer,
  Trophy,
} from 'lucide-react';
import { AppShell } from '@/components/app-shell';
import { useI18n } from '@/components/i18n-provider';
import {
  Badge,
  Card,
  EmptyState,
  PrimaryButton,
  Skeleton,
  StatCard,
} from '@/components/ui';
import { api, type LearningPlanDay, type LearningPlanDetail } from '@/lib/api';
import { errorMessage } from '@/lib/utils';

/** Fields may arrive as JSON strings or arrays — normalize defensively. */
function parseJsonArray(value: unknown): unknown[] {
  if (Array.isArray(value)) return value;
  if (typeof value === 'string' && value.trim()) {
    try {
      const parsed = JSON.parse(value);
      return Array.isArray(parsed) ? parsed : [];
    } catch {
      return [];
    }
  }
  return [];
}

function describeSection(value: unknown): string {
  if (typeof value === 'string') return value;
  if (!value || typeof value !== 'object' || Array.isArray(value)) return String(value);
  const section = value as Record<string, unknown>;
  const title = [section.title, section.section, section.document_title]
    .find((part) => typeof part === 'string');
  const label = typeof title === 'string' ? title : JSON.stringify(section);
  return typeof section.pages === 'string' || typeof section.pages === 'number'
    ? `${label} — pages ${section.pages}` : label;
}

function formatDate(value?: string | null) {
  if (!value) return null;
  const d = new Date(value);
  if (Number.isNaN(d.getTime())) return null;
  return d.toLocaleDateString(undefined, { weekday: 'short', month: 'short', day: 'numeric' });
}

export default function LearningPlanDetailPage() {
  const { t } = useI18n();
  const params = useParams<{ planId: string }>();
  const planId = Number(params?.planId);

  const [plan, setPlan] = useState<LearningPlanDetail | null>(null);
  const [days, setDays] = useState<LearningPlanDay[]>([]);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);
  const [completingDay, setCompletingDay] = useState<number | null>(null);
  const [actionError, setActionError] = useState<string | null>(null);

  const load = useCallback(async () => {
    if (!Number.isFinite(planId)) {
      setError(t('errors.planInvalid'));
      setLoading(false);
      return;
    }
    try {
      const [planData, daysData] = await Promise.all([
        api.getLearningPlan(planId),
        api.getLearningPlanDays(planId),
      ]);
      setPlan(planData);
      setDays(daysData);
      setError(null);
    } catch (e) {
      setError(errorMessage(e, t('errors.planLoadFailed')));
    } finally {
      setLoading(false);
    }
  }, [planId, t]);

  useEffect(() => {
    void load();
  }, [load]);

  const completeDay = async (dayNumber: number) => {
    setActionError(null);
    setCompletingDay(dayNumber);
    // Optimistic update
    setDays((prev) =>
      prev.map((d) => (d?.day_number === dayNumber ? { ...d, is_completed: true } : d))
    );
    try {
      await api.completePlanDay(planId, dayNumber);
      await load();
    } catch (e) {
      // Roll back on failure
      setDays((prev) =>
        prev.map((d) => (d?.day_number === dayNumber ? { ...d, is_completed: false } : d))
      );
      setActionError(errorMessage(e, t('errors.dayCompleteFailed')));
    } finally {
      setCompletingDay(null);
    }
  };

  const completedCount = days.filter((d) => d?.is_completed).length;
  const currentDayNumber = days.find((d) => !d?.is_completed)?.day_number ?? null;
  const pct = Math.min(
    100,
    Math.max(
      0,
      Math.round(
        plan?.completion_percentage ??
          (days.length > 0 ? (completedCount / days.length) * 100 : 0)
      )
    )
  );

  const backLink = (
    <Link
      href="/learning-plans"
      className="mb-4 inline-flex items-center gap-1.5 text-sm font-medium text-muted-foreground transition-colors hover:text-foreground"
    >
      <ArrowLeft className="h-4 w-4" aria-hidden="true" />
      All learning plans
    </Link>
  );

  if (loading) {
    return (
      <AppShell title={t('nav.learningPlan')}>
        <div className="mx-auto max-w-3xl">
          {backLink}
          <Skeleton className="h-48" />
          <div className="mt-6 space-y-4">
            <Skeleton className="h-28" />
            <Skeleton className="h-28" />
            <Skeleton className="h-28" />
          </div>
        </div>
      </AppShell>
    );
  }

  if (error || !plan) {
    return (
      <AppShell title={t('nav.learningPlan')}>
        <div className="mx-auto max-w-3xl">
          {backLink}
          <EmptyState
            icon={AlertTriangle}
            title="Could not load this plan"
            description={error || 'The plan may have been removed or is unavailable.'}
            action={
              <Link href="/learning-plans">
                <PrimaryButton>
                  <ArrowLeft className="h-4 w-4" aria-hidden="true" />
                  Back to learning plans
                </PrimaryButton>
              </Link>
            }
          />
        </div>
      </AppShell>
    );
  }

  return (
    <AppShell title={t('nav.learningPlan')}>
      <div className="mx-auto max-w-3xl">
        {backLink}

        {/* Header */}
        <Card className="p-6">
          <div className="flex flex-wrap items-start justify-between gap-3">
            <div className="min-w-0">
              <h2 className="text-lg font-semibold tracking-tight">
                {plan?.title || 'Untitled plan'}
              </h2>
              {plan?.description && (
                <p className="mt-1 text-sm text-muted-foreground">{plan.description}</p>
              )}
            </div>
            <div className="flex gap-2">
              {plan?.ai_model && <Badge tone="info">AI personalized</Badge>}
              {plan?.is_active ? <Badge tone="success">Active</Badge> : <Badge>Inactive</Badge>}
            </div>
          </div>
          <div className="mt-5">
            <div className="mb-1.5 flex items-center justify-between text-xs text-muted-foreground">
              <span>Overall progress</span>
              <span className="font-medium text-foreground">{pct}%</span>
            </div>
            <div className="h-2.5 rounded-full bg-muted">
              <div
                className="h-2.5 rounded-full bg-primary transition-all"
                style={{ width: `${pct}%` }}
              />
            </div>
          </div>
        </Card>

        {/* Stats */}
        <div className="mt-4 grid gap-4 sm:grid-cols-3">
          <StatCard
            icon={CalendarDays}
            label="Total days"
            value={plan?.total_days ?? days.length}
          />
          <StatCard
            icon={CalendarCheck}
            label="Completed days"
            value={completedCount}
            accent="text-teal-600 bg-teal-500/10 dark:text-teal-400"
          />
          {plan?.hours_per_day != null && (
            <StatCard icon={Clock} label="Est. hours / day" value={plan.hours_per_day} />
          )}
        </div>

        {pct === 100 && (
          <Card className="mt-6 border-amber-400/40 bg-amber-400/10 p-6 text-center">
            <Trophy className="mx-auto h-10 w-10 text-amber-500" aria-hidden="true" />
            <h2 className="mt-3 text-xl font-semibold">Plan complete! 🎉</h2>
            <p className="mt-1 text-sm text-muted-foreground">
              You showed up for every day. Take a moment to enjoy the win.
            </p>
          </Card>
        )}

        {actionError && (
          <div className="mt-4 flex items-start gap-3 rounded-xl border border-red-500/30 bg-red-500/10 p-4">
            <AlertTriangle className="mt-0.5 h-5 w-5 shrink-0 text-red-600 dark:text-red-400" />
            <p className="text-sm text-red-600 dark:text-red-400">{actionError}</p>
          </div>
        )}

        {/* Timeline */}
        {days.length === 0 ? (
          <div className="mt-6">
            <EmptyState
              icon={CalendarDays}
              title="No days scheduled"
              description="This plan does not have a daily schedule yet."
            />
          </div>
        ) : (
          <ol className="relative mt-6 space-y-4 before:absolute before:bottom-6 before:left-[19px] before:top-6 before:w-px before:bg-border sm:before:left-[23px]">
            {days.map((day) => {
              const dayNumber = day?.day_number;
              const isCompleted = !!day?.is_completed;
              const isCurrent = currentDayNumber != null && dayNumber === currentDayNumber;
              const isLocked = !isCompleted && !isCurrent;
              const activities = day.activities ?? [];
              const sectionValue = day.document_sections && typeof day.document_sections === 'object' &&
                !Array.isArray(day.document_sections) && 'sections' in day.document_sections
                ? day.document_sections.sections : day.document_sections;
              const sections = parseJsonArray(sectionValue);
              const scheduled = formatDate(day?.scheduled_date);
              const busy = completingDay === dayNumber;

              return (
                <li key={day?.id ?? dayNumber} className="relative flex gap-3 sm:gap-4">
                  <span
                    className={`relative z-10 mt-4 flex h-10 w-10 shrink-0 items-center justify-center rounded-full text-sm font-semibold sm:h-12 sm:w-12 ${
                      isCompleted
                        ? 'bg-primary text-primary-foreground'
                        : isCurrent
                        ? 'bg-card text-primary ring-2 ring-primary'
                        : 'bg-muted text-muted-foreground'
                    }`}
                  >
                    {isCompleted ? <Check className="h-5 w-5" /> : dayNumber}
                  </span>

                  <Card
                    className={`min-w-0 flex-1 p-4 sm:p-5 ${
                      isCurrent ? 'border-primary/40' : ''
                    }`}
                  >
                    <div className="flex flex-wrap items-start justify-between gap-2">
                      <div className="min-w-0">
                        <p className="text-xs font-medium uppercase tracking-wide text-muted-foreground">
                          Day {dayNumber}
                          {isCurrent && (
                            <span className="ml-2 normal-case">
                              <Badge tone="info">Up next</Badge>
                            </span>
                          )}
                        </p>
                        <h3
                          className={`mt-1 text-sm font-semibold sm:text-base ${
                            isCompleted ? 'text-muted-foreground' : ''
                          }`}
                        >
                          {day?.title || `Day ${dayNumber}`}
                        </h3>
                      </div>
                      {isCompleted && <Badge tone="success">Completed</Badge>}
                    </div>

                    <div className="mt-2 flex flex-wrap items-center gap-x-4 gap-y-1 text-xs text-muted-foreground">
                      {scheduled && (
                        <span className="inline-flex items-center gap-1">
                          <CalendarDays className="h-3.5 w-3.5" />
                          {scheduled}
                        </span>
                      )}
                      {day?.estimated_minutes != null && (
                        <span className="inline-flex items-center gap-1">
                          <Timer className="h-3.5 w-3.5" />
                          {day.estimated_minutes} min
                        </span>
                      )}
                    </div>

                    {activities.length > 0 && (
                      <ul className="mt-3 space-y-2">
                        {activities.map((activity, i) => (
                          <li key={i} className="flex items-start gap-2 text-sm">
                            {activity?.type && (
                              <Badge tone="default">
                                <span className="capitalize">
                                  {String(activity.type).replace(/_/g, ' ')}
                                </span>
                              </Badge>
                            )}
                            <span className="min-w-0 flex-1 text-muted-foreground">
                              {activity.description}
                              {activity?.duration ? ` (${activity.duration} min)` : ''}
                            </span>
                          </li>
                        ))}
                      </ul>
                    )}

                    {sections.length > 0 && (
                      <div className="mt-3 rounded-lg bg-muted/50 p-3">
                        <p className="mb-1.5 flex items-center gap-1.5 text-xs font-medium text-muted-foreground">
                          <BookOpen className="h-3.5 w-3.5" />
                          Reading
                        </p>
                        <ul className="space-y-1 text-xs text-muted-foreground">
                          {sections.map((section, i) => (
                            <li key={i} className="truncate">{describeSection(section)}</li>
                          ))}
                        </ul>
                      </div>
                    )}

                    {!isCompleted && (
                      <div className="mt-4">
                        <PrimaryButton
                          onClick={() => completeDay(dayNumber)}
                          disabled={completingDay !== null || isLocked}
                        >
                          {busy ? (
                            <>
                              <Loader2 className="h-4 w-4 animate-spin" />
                              Saving…
                            </>
                          ) : (
                            <>
                              <Check className="h-4 w-4" />
                              {isLocked ? `Complete day ${currentDayNumber} first` : 'Mark complete'}
                            </>
                          )}
                        </PrimaryButton>
                      </div>
                    )}
                  </Card>
                </li>
              );
            })}
          </ol>
        )}
      </div>
    </AppShell>
  );
}
