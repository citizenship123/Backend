'use client';

import { useState, useEffect } from 'react';
import { useRouter } from 'next/navigation';
import Link from 'next/link';
import { api } from '@/lib/api';
import { AppShell } from '@/components/app-shell';
import { Card, PrimaryButton } from '@/components/ui';
import { CalendarDays, FileText, Loader2, UploadCloud } from 'lucide-react';

interface DocumentSummary {
  id: number;
  title: string | null;
  original_filename: string;
  status: string;
}

export default function GenerateLearningPlanPage() {
  const router = useRouter();
  const [documents, setDocuments] = useState<DocumentSummary[]>([]);
  const [selectedDocIds, setSelectedDocIds] = useState<number[]>([]);
  const [totalDays, setTotalDays] = useState(30);
  const [hoursPerDay, setHoursPerDay] = useState(2);
  const [title, setTitle] = useState('');
  const [description, setDescription] = useState('');
  const [focusAreas, setFocusAreas] = useState('');
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState('');

  useEffect(() => {
    // Prefilled from the first-run guide / sign-up goal ("Create a plan").
    const focusParam = new URLSearchParams(window.location.search).get('focus');
    if (focusParam) setFocusAreas(focusParam);

    api
      .listDocuments({ limit: 100 })
      .then((docs: any) => {
        const completed = (docs as DocumentSummary[]).filter((d) => d.status === 'completed');
        setDocuments(completed);
        if (completed.length === 1) setSelectedDocIds([completed[0].id]);
      })
      .catch(() => {});
  }, []);

  const toggleDoc = (id: number) => {
    setSelectedDocIds((prev) =>
      prev.includes(id) ? prev.filter((i) => i !== id) : [...prev, id]
    );
  };

  const handleGenerate = async () => {
    setError('');
    if (!title.trim() && !focusAreas.trim() && selectedDocIds.length === 0) {
      setError('Add a learning topic, focus area, or source document first.');
      return;
    }
    setLoading(true);
    try {
      const plan = (await api.generateLearningPlan({
        total_days: totalDays,
        hours_per_day: hoursPerDay,
        title: title || undefined,
        description: description || undefined,
        document_ids: selectedDocIds.length > 0 ? selectedDocIds : undefined,
        focus_areas: focusAreas
          ? focusAreas.split(',').map((s) => s.trim()).filter(Boolean)
          : undefined,
      })) as { id?: number } | undefined;
      // Land on the new plan itself (the dashboard no longer has plan tabs).
      router.push(plan?.id ? `/learning-plans/${plan.id}` : '/learning-plans');
    } catch (err) {
      setError(err instanceof Error ? err.message : 'Failed to generate the plan. Try again.');
      setLoading(false);
    }
  };

  return (
    <AppShell title="Create a learning plan">
      <div className="mx-auto max-w-3xl">
        <div className="mb-6 flex items-center gap-3">
          <span className="flex h-10 w-10 shrink-0 items-center justify-center rounded-lg bg-primary/10 text-primary">
            <CalendarDays className="h-5 w-5" aria-hidden="true" />
          </span>
          <p className="text-sm text-muted-foreground">
            A day-by-day schedule built around your materials, goals, and available time.
          </p>
        </div>

        <Card className="space-y-6 p-5">
          {error && (
            <div className="rounded-lg border border-destructive/40 bg-destructive/10 px-4 py-3 text-sm text-destructive">
              {error}
            </div>
          )}

          <div>
            <label className="mb-2 block text-sm font-medium">
              What are you studying for?
            </label>
            <input
              type="text"
              value={title}
              onChange={(e) => setTitle(e.target.value)}
              placeholder="e.g. Biology final exam"
              className="h-11 w-full rounded-lg border bg-background px-3 text-sm outline-none transition focus:border-primary focus:ring-4 focus:ring-primary/10"
            />
          </div>

          <div>
            <label className="mb-2 block text-sm font-medium">
              Tell the planner more{' '}
              <span className="font-normal text-muted-foreground">(optional)</span>
            </label>
            <textarea
              value={description}
              onChange={(e) => setDescription(e.target.value)}
              placeholder="e.g. I struggle with the formulas, and my exam is at the end of the month."
              rows={3}
              className="w-full rounded-lg border bg-background px-3 py-2 text-sm outline-none transition focus:border-primary focus:ring-4 focus:ring-primary/10"
            />
          </div>

          <div className="grid gap-6 sm:grid-cols-2">
            <div>
              <label className="mb-2 block text-sm font-medium">
                Plan length: <span className="text-primary">{totalDays} days</span>
              </label>
              <input
                type="range"
                min={7}
                max={90}
                value={totalDays}
                onChange={(e) => setTotalDays(Number(e.target.value))}
                className="w-full accent-primary"
              />
            </div>
            <div>
              <label className="mb-2 block text-sm font-medium">
                Study time: <span className="text-primary">{hoursPerDay}h / day</span>
              </label>
              <input
                type="range"
                min={1}
                max={8}
                step={0.5}
                value={hoursPerDay}
                onChange={(e) => setHoursPerDay(Number(e.target.value))}
                className="w-full accent-primary"
              />
            </div>
          </div>

          <div>
            <label className="mb-2 block text-sm font-medium">
              Base it on your documents{' '}
              <span className="font-normal text-muted-foreground">(recommended)</span>
            </label>
            {documents.length === 0 ? (
              <div className="flex items-center justify-between gap-3 rounded-lg border border-dashed px-4 py-4">
                <p className="text-sm text-muted-foreground">
                  No documents yet — the plan will be a general template.
                </p>
                <Link
                  href="/documents/upload"
                  className="inline-flex h-10 shrink-0 items-center gap-2 rounded-lg border bg-card px-4 text-sm font-medium shadow-sm transition hover:bg-accent"
                >
                  <UploadCloud className="h-4 w-4" aria-hidden="true" />
                  Upload
                </Link>
              </div>
            ) : (
              <div className="max-h-48 space-y-1 overflow-y-auto rounded-lg border p-2">
                {documents.map((doc) => (
                  <label
                    key={doc.id}
                    className={`flex cursor-pointer items-center gap-3 rounded-lg px-3 py-2 text-sm transition ${
                      selectedDocIds.includes(doc.id)
                        ? 'bg-primary/10 font-medium text-primary'
                        : 'hover:bg-muted hover:text-foreground'
                    }`}
                  >
                    <input
                      type="checkbox"
                      checked={selectedDocIds.includes(doc.id)}
                      onChange={() => toggleDoc(doc.id)}
                      className="h-4 w-4 rounded accent-primary"
                    />
                    <FileText className="h-4 w-4 shrink-0 text-muted-foreground" aria-hidden="true" />
                    <span className="truncate">{doc.title || doc.original_filename}</span>
                  </label>
                ))}
              </div>
            )}
          </div>

          <div>
            <label className="mb-2 block text-sm font-medium">
              Focus areas <span className="font-normal text-muted-foreground">(optional, comma-separated)</span>
            </label>
            <input
              type="text"
              value={focusAreas}
              onChange={(e) => setFocusAreas(e.target.value)}
              placeholder="e.g. photosynthesis, cell division, revision"
              className="h-11 w-full rounded-lg border bg-background px-3 text-sm outline-none transition focus:border-primary focus:ring-4 focus:ring-primary/10"
            />
          </div>

          <PrimaryButton onClick={handleGenerate} disabled={loading} className="h-11 w-full">
            {loading ? (
              <>
                <Loader2 className="h-4 w-4 animate-spin" aria-hidden="true" />
                Building your plan — this can take up to half a minute…
              </>
            ) : (
              <>
                <CalendarDays className="h-4 w-4" aria-hidden="true" />
                Generate learning plan
              </>
            )}
          </PrimaryButton>
        </Card>
      </div>
    </AppShell>
  );
}
