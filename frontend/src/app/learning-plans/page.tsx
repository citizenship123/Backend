'use client';

import { useEffect, useState } from 'react';
import Link from 'next/link';
import {
  AlertTriangle,
  ArrowRight,
  CalendarDays,
  Plus,
  Sparkles,
} from 'lucide-react';
import { AppShell } from '@/components/app-shell';
import { Badge, Card, EmptyState, PrimaryButton, Skeleton } from '@/components/ui';
import { api } from '@/lib/api';

function formatDate(value?: string | null) {
  if (!value) return null;
  const d = new Date(value);
  if (Number.isNaN(d.getTime())) return null;
  return d.toLocaleDateString(undefined, { year: 'numeric', month: 'short', day: 'numeric' });
}

export default function LearningPlansPage() {
  const [plans, setPlans] = useState<any[]>([]);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);

  useEffect(() => {
    let cancelled = false;
    (async () => {
      try {
        const data = (await api.getLearningPlans(false)) as any[];
        if (!cancelled) setPlans(Array.isArray(data) ? data : []);
      } catch (e) {
        if (!cancelled) {
          setError(e instanceof Error ? e.message : 'Failed to load learning plans.');
        }
      } finally {
        if (!cancelled) setLoading(false);
      }
    })();
    return () => {
      cancelled = true;
    };
  }, []);

  const newPlanAction = (
    <Link href="/learning-plans/generate">
      <PrimaryButton>
        <Plus className="h-4 w-4" aria-hidden="true" />
        New plan
      </PrimaryButton>
    </Link>
  );

  return (
    <AppShell title="Learning Plans" actions={newPlanAction}>
      <div className="mx-auto max-w-4xl">
        {loading ? (
          <div className="space-y-4">
            <Skeleton className="h-32" />
            <Skeleton className="h-32" />
            <Skeleton className="h-32" />
          </div>
        ) : error ? (
          <Card className="flex items-start gap-3 border-destructive/30 bg-destructive/5 p-5">
            <AlertTriangle className="mt-0.5 h-5 w-5 shrink-0 text-destructive" aria-hidden="true" />
            <div>
              <p className="text-sm font-medium text-destructive">
                Could not load your learning plans
              </p>
              <p className="mt-1 text-sm text-muted-foreground">{error}</p>
            </div>
          </Card>
        ) : plans.length === 0 ? (
          <EmptyState
            icon={CalendarDays}
            title="No learning plans yet"
            description="Generate a day-by-day study plan from your documents and goals, then track your progress one day at a time."
            action={
              <Link href="/learning-plans/generate">
                <PrimaryButton>
                  <Sparkles className="h-4 w-4" aria-hidden="true" />
                  Generate your first plan
                </PrimaryButton>
              </Link>
            }
          />
        ) : (
          <div className="space-y-4">
            {plans.map((plan) => {
              const pct = Math.min(100, Math.max(0, Math.round(plan?.completion_percentage ?? 0)));
              const started = formatDate(plan?.start_date);
              return (
                <Link key={plan?.id} href={`/learning-plans/${plan?.id}`} className="block">
                  <Card className="p-5 transition hover:border-primary/40 hover:shadow-md">
                    <div className="flex items-start justify-between gap-3">
                      <div className="min-w-0">
                        <h2 className="flex flex-wrap items-center gap-2 font-serif text-lg font-medium">
                          <span className="truncate">{plan?.title || 'Untitled plan'}</span>
                          {plan?.is_active ? (
                            <Badge tone="success">Active</Badge>
                          ) : (
                            <Badge>Inactive</Badge>
                          )}
                        </h2>
                        {plan?.description && (
                          <p className="mt-1 line-clamp-2 text-sm text-muted-foreground">
                            {plan.description}
                          </p>
                        )}
                      </div>
                      <ArrowRight className="mt-1 h-4 w-4 shrink-0 text-muted-foreground" aria-hidden="true" />
                    </div>

                    <div className="mt-4">
                      <div className="mb-1.5 flex items-center justify-between text-xs text-muted-foreground">
                        <span className="tabular-nums">
                          Day {plan?.current_day ?? 1} of {plan?.total_days ?? '?'}
                        </span>
                        <span className="font-medium tabular-nums text-foreground">{pct}%</span>
                      </div>
                      <div className="h-2 rounded-full bg-muted">
                        <div
                          className="h-2 rounded-full bg-primary transition-all"
                          style={{ width: `${pct}%` }}
                        />
                      </div>
                    </div>

                    {started && (
                      <p className="mt-3 flex items-center gap-1.5 text-xs text-muted-foreground">
                        <CalendarDays className="h-3.5 w-3.5" aria-hidden="true" />
                        Started {started}
                      </p>
                    )}
                  </Card>
                </Link>
              );
            })}
          </div>
        )}
      </div>
    </AppShell>
  );
}
