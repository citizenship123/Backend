'use client';

import { useCallback, useEffect, useMemo, useState } from 'react';
import Link from 'next/link';
import {
  AlertTriangle,
  BookOpen,
  BookOpenCheck,
  Brain,
  CalendarCheck2,
  CheckCircle2,
  MessageSquareText,
  Quote,
  Sparkles,
  Target,
} from 'lucide-react';
import { AppShell } from '@/components/app-shell';
import { useI18n } from '@/components/i18n-provider';
import { Badge, Card, SecondaryButton, Skeleton, StatCard } from '@/components/ui';
import { api } from '@/lib/api';
import { errorMessage } from '@/lib/utils';

type Severity = 'low' | 'medium' | 'high' | 'critical';

interface KnowledgeGap {
  id: number;
  topic: string;
  description?: string | null;
  severity: Severity;
  evidence?: string | null;
  recommended_sections?: string | null;
  is_resolved: boolean;
  detected_at?: string | null;
  updated_at?: string | null;
}

interface ParsedEvidence {
  accuracy?: number;
  sessions?: number;
  missedQuestions: string[];
}

const SEVERITY_RANK: Record<Severity, number> = { critical: 0, high: 1, medium: 2, low: 3 };

const SEVERITY_TONE: Record<Severity, 'danger' | 'warning' | 'default'> = {
  critical: 'danger',
  high: 'danger',
  medium: 'warning',
  low: 'default',
};

function severityRank(severity: string): number {
  return SEVERITY_RANK[severity as Severity] ?? 4;
}

function parseJson(raw?: string | null): unknown {
  if (!raw) return null;
  try {
    return JSON.parse(raw);
  } catch {
    return null;
  }
}

function parseEvidence(raw?: string | null): ParsedEvidence | null {
  const data = parseJson(raw);
  if (!data || typeof data !== 'object' || Array.isArray(data)) return null;
  const obj = data as Record<string, unknown>;

  const result: ParsedEvidence = { missedQuestions: [] };

  const accuracy = obj.accuracy ?? obj.accuracy_percentage ?? obj.avg_accuracy;
  if (typeof accuracy === 'number' && Number.isFinite(accuracy)) {
    result.accuracy = accuracy <= 1 ? Math.round(accuracy * 100) : Math.round(accuracy);
  }

  const sessions = obj.sessions ?? obj.sessions_count ?? obj.session_count ?? obj.attempts;
  if (typeof sessions === 'number' && Number.isFinite(sessions)) {
    result.sessions = sessions;
  }

  const missed =
    obj.missed_questions ?? obj.missedQuestions ?? obj.questions_missed ?? obj.examples;
  if (Array.isArray(missed)) {
    result.missedQuestions = missed
      .map((q) => {
        if (typeof q === 'string') return q;
        if (q && typeof q === 'object') {
          const o = q as Record<string, unknown>;
          const text = o.question_text ?? o.question ?? o.text;
          if (typeof text === 'string') return text;
        }
        return null;
      })
      .filter((q): q is string => q !== null && q.trim().length > 0)
      .slice(0, 3);
  }

  if (
    result.accuracy === undefined &&
    result.sessions === undefined &&
    result.missedQuestions.length === 0
  ) {
    return null;
  }
  return result;
}

function parseSections(raw?: string | null): string[] {
  const data = parseJson(raw);
  if (!Array.isArray(data)) return [];
  return data
    .map((s) => {
      if (typeof s === 'number') return `Revisit page ${s}`;
      if (typeof s === 'string') return /^\d+$/.test(s.trim()) ? `Revisit page ${s.trim()}` : s;
      if (s && typeof s === 'object') {
        const o = s as Record<string, unknown>;
        if (typeof o.page === 'number' || typeof o.page === 'string') {
          return `Revisit page ${o.page}`;
        }
        if (typeof o.section === 'string') return o.section;
        if (typeof o.title === 'string') return o.title;
      }
      return null;
    })
    .filter((s): s is string => s !== null);
}

function formatDate(value?: string | null) {
  if (!value) return null;
  const date = new Date(value);
  if (Number.isNaN(date.getTime())) return null;
  return date.toLocaleDateString('en-US', { year: 'numeric', month: 'short', day: 'numeric' });
}

function GapCard({ gap }: { gap: KnowledgeGap }) {
  const { t } = useI18n();
  const evidence = parseEvidence(gap.evidence);
  const sections = parseSections(gap.recommended_sections);
  const detectedAt = formatDate(gap.detected_at);
  const resolvedAt = formatDate(gap.updated_at);

  return (
    <Card className="p-5">
      <div className="flex flex-wrap items-center gap-2">
        {gap.is_resolved ? (
          <Badge tone="success">
            <span className="inline-flex items-center gap-1">
              <CheckCircle2 className="h-3 w-3" aria-hidden /> {t('gaps.mastered')}
            </span>
          </Badge>
        ) : (
          <Badge tone={SEVERITY_TONE[gap.severity] ?? 'default'}>
            <span className="capitalize">{gap.severity}</span>
          </Badge>
        )}
        <h3 className="font-serif text-lg font-medium">{gap.topic}</h3>
      </div>

      {gap.description && (
        <p className="mt-2 text-sm text-muted-foreground">{gap.description}</p>
      )}

      {evidence && (
        <div className="mt-4 rounded-lg bg-muted/50 p-3">
          <p className="text-xs font-semibold uppercase tracking-wide text-muted-foreground">
            Evidence
          </p>
          <div className="mt-2 flex flex-wrap gap-x-5 gap-y-1 text-sm">
            {evidence.accuracy !== undefined && (
              <span>
                <span className="font-medium">{evidence.accuracy}%</span>{' '}
                <span className="text-muted-foreground">accuracy</span>
              </span>
            )}
            {evidence.sessions !== undefined && (
              <span>
                <span className="font-medium">{evidence.sessions}</span>{' '}
                <span className="text-muted-foreground">
                  session{evidence.sessions === 1 ? '' : 's'}
                </span>
              </span>
            )}
          </div>
          {evidence.missedQuestions.length > 0 && (
            <ul className="mt-2 space-y-1.5">
              {evidence.missedQuestions.map((q, i) => (
                <li
                  key={i}
                  className="flex items-start gap-2 border-l-2 border-border pl-2 text-sm italic text-muted-foreground"
                >
                  <Quote className="mt-1 h-3 w-3 shrink-0" aria-hidden />
                  <span>{q}</span>
                </li>
              ))}
            </ul>
          )}
        </div>
      )}

      {sections.length > 0 && (
        <div className="mt-4">
          <p className="mb-2 text-xs font-semibold uppercase tracking-wide text-muted-foreground">
            Recommended review
          </p>
          <div className="flex flex-wrap gap-2">
            {sections.map((section, i) => (
              <span
                key={i}
                className="inline-flex items-center gap-1.5 rounded-full bg-primary/10 px-2.5 py-1 text-xs font-medium text-primary"
              >
                <BookOpen className="h-3 w-3" aria-hidden />
                {section}
              </span>
            ))}
          </div>
        </div>
      )}

      {!gap.is_resolved && (
        <div className="mt-4 flex flex-wrap gap-2 border-t pt-4">
          <Link
            href={`/quizzes/generate?topic=${encodeURIComponent(gap.topic)}`}
            className="inline-flex h-9 items-center gap-1.5 rounded-lg bg-primary px-3 text-sm font-semibold text-primary-foreground shadow-sm transition hover:bg-primary/90"
          >
            <BookOpenCheck className="h-4 w-4" aria-hidden />
            Practice this
          </Link>
          <Link
            href={`/chat?q=${encodeURIComponent(
              `I'm weak on "${gap.topic}". Explain the key ideas simply, then check my understanding with a couple of questions.`
            )}`}
            className="inline-flex h-9 items-center gap-1.5 rounded-lg border bg-card px-3 text-sm font-semibold text-foreground shadow-sm transition hover:bg-accent"
          >
            <MessageSquareText className="h-4 w-4" aria-hidden />
            Explain in chat
          </Link>
        </div>
      )}

      <p className="mt-4 flex items-center gap-1.5 text-xs text-muted-foreground">
        <CalendarCheck2 className="h-3.5 w-3.5" aria-hidden />
        {gap.is_resolved && resolvedAt
          ? `Resolved ${resolvedAt}`
          : detectedAt
          ? `Detected ${detectedAt}`
          : 'Recently detected'}
      </p>
    </Card>
  );
}

export default function GapsPage() {
  const { t } = useI18n();
  const [gaps, setGaps] = useState<KnowledgeGap[]>([]);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);
  const [view, setView] = useState<'open' | 'resolved'>('open');

  const fetchGaps = useCallback(async () => {
    setLoading(true);
    try {
      const data = (await api.getKnowledgeGaps(false)) as KnowledgeGap[];
      setGaps(Array.isArray(data) ? data : []);
      setError(null);
    } catch (err) {
      setError(errorMessage(err, t('errors.gapsLoadFailed')));
    } finally {
      setLoading(false);
    }
  }, [t]);

  useEffect(() => {
    void fetchGaps();
  }, [fetchGaps]);

  const openGaps = useMemo(
    () =>
      gaps
        .filter((g) => !g.is_resolved)
        .sort((a, b) => severityRank(a.severity) - severityRank(b.severity)),
    [gaps]
  );
  const resolvedGaps = useMemo(
    () =>
      gaps
        .filter((g) => g.is_resolved)
        .sort((a, b) => severityRank(a.severity) - severityRank(b.severity)),
    [gaps]
  );
  const mostSevere = openGaps[0];
  const visibleGaps = view === 'open' ? openGaps : resolvedGaps;

  return (
    <AppShell title={t('nav.gaps')}>
      <div className="space-y-6">
        <p className="text-sm text-muted-foreground">
          This report updates after every quiz session — I analyze your answers to find weak
          spots and tell you exactly what to review.
        </p>

        {loading ? (
          <div className="space-y-6">
            <div className="grid grid-cols-1 gap-4 sm:grid-cols-3">
              {Array.from({ length: 3 }).map((_, i) => (
                <Skeleton key={i} className="h-28" />
              ))}
            </div>
            <Skeleton className="h-10 w-64" />
            <div className="space-y-4">
              {Array.from({ length: 3 }).map((_, i) => (
                <Skeleton key={i} className="h-40" />
              ))}
            </div>
          </div>
        ) : error ? (
          <Card className="border-destructive/30 bg-destructive/5 p-6">
            <div className="flex items-start gap-3">
              <AlertTriangle className="mt-0.5 h-5 w-5 shrink-0 text-destructive" aria-hidden />
              <div>
                <p className="font-medium text-destructive">
                  Could not load your gaps report
                </p>
                <p className="mt-1 text-sm text-muted-foreground">{error}</p>
                <SecondaryButton className="mt-4" onClick={() => void fetchGaps()}>
                  Try again
                </SecondaryButton>
              </div>
            </div>
          </Card>
        ) : gaps.length === 0 ? (
          <Card className="flex flex-col items-center justify-center px-6 py-16 text-center">
            <span className="mb-4 flex h-12 w-12 items-center justify-center rounded-full bg-teal-500/15">
              <Sparkles className="h-6 w-6 text-teal-700 dark:text-teal-300" aria-hidden />
            </span>
            <h3 className="text-lg font-semibold">{t('gaps.noGaps')}</h3>
            <p className="mt-1 max-w-sm text-sm text-muted-foreground">
              {t('gaps.noGapsHint')}
            </p>
            <Link
              href="/quizzes/generate"
              className="mt-5 inline-flex h-10 items-center justify-center gap-2 rounded-lg bg-primary px-4 text-sm font-semibold text-primary-foreground shadow-sm transition hover:bg-primary/90"
            >
              <BookOpenCheck className="h-4 w-4" aria-hidden />
              {t('dashboard.generateQuiz')}
            </Link>
          </Card>
        ) : (
          <>
            {/* Summary */}
            <div className="grid grid-cols-1 gap-4 sm:grid-cols-3">
              <StatCard
                icon={Brain}
                label={t('gaps.open')}
                value={openGaps.length}
                accent={
                  openGaps.length > 0
                    ? 'bg-red-500/15 text-red-600 dark:text-red-400'
                    : 'bg-teal-500/15 text-teal-700 dark:text-teal-300'
                }
              />
              <StatCard
                icon={CheckCircle2}
                label={t('gaps.resolved')}
                value={resolvedGaps.length}
                accent="bg-teal-500/15 text-teal-700 dark:text-teal-300"
              />
              <StatCard
                icon={Target}
                label={t('gaps.severe')}
                value={
                  mostSevere ? (
                    <span className="text-lg">{mostSevere.topic}</span>
                  ) : (
                    <span className="text-lg text-muted-foreground">{t('gaps.none')}</span>
                  )
                }
                hint={mostSevere ? mostSevere.severity : t('gaps.allClear')}
                accent="bg-amber-500/15 text-amber-600 dark:text-amber-400"
              />
            </div>

            {/* View toggle */}
            <div className="inline-flex rounded-lg border bg-card p-1">
              <button
                type="button"
                onClick={() => setView('open')}
                className={`rounded-md px-4 py-1.5 text-sm font-medium transition ${
                  view === 'open'
                    ? 'bg-primary text-primary-foreground shadow-sm'
                    : 'text-muted-foreground hover:text-foreground'
                }`}
              >
                {t('gaps.needsWork')} ({openGaps.length})
              </button>
              <button
                type="button"
                onClick={() => setView('resolved')}
                className={`rounded-md px-4 py-1.5 text-sm font-medium transition ${
                  view === 'resolved'
                    ? 'bg-primary text-primary-foreground shadow-sm'
                    : 'text-muted-foreground hover:text-foreground'
                }`}
              >
                {t('gaps.mastered')} ({resolvedGaps.length})
              </button>
            </div>

            {/* Gap cards */}
            {visibleGaps.length > 0 ? (
              <div className="space-y-4">
                {visibleGaps.map((gap) => (
                  <GapCard key={gap.id} gap={gap} />
                ))}
              </div>
            ) : view === 'open' ? (
              <Card className="flex flex-col items-center justify-center px-6 py-12 text-center">
                <span className="mb-3 flex h-11 w-11 items-center justify-center rounded-full bg-teal-500/15">
                  <CheckCircle2 className="h-5 w-5 text-teal-600 dark:text-teal-400" />
                </span>
                <p className="text-sm font-medium">{t('gaps.nothing')}</p>
                <p className="mt-1 text-sm text-muted-foreground">
                  Every detected gap has been mastered. Keep quizzing to stay sharp.
                </p>
              </Card>
            ) : (
              <Card className="flex flex-col items-center justify-center px-6 py-12 text-center">
                <span className="mb-3 flex h-11 w-11 items-center justify-center rounded-full bg-muted">
                  <Target className="h-5 w-5 text-muted-foreground" />
                </span>
                <p className="text-sm font-medium">{t('gaps.noMastered')}</p>
                <p className="mt-1 text-sm text-muted-foreground">
                  Resolve open gaps by improving your quiz scores on those topics.
                </p>
              </Card>
            )}
          </>
        )}
      </div>
    </AppShell>
  );
}
