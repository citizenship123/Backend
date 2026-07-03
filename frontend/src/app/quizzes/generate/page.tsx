'use client';

import { useState, useEffect } from 'react';
import { useRouter } from 'next/navigation';
import Link from 'next/link';
import { api, Quiz } from '@/lib/api';
import { AppShell } from '@/components/app-shell';
import { Card, PrimaryButton } from '@/components/ui';
import { BookOpenCheck, FileText, Loader2, UploadCloud } from 'lucide-react';

interface DocumentSummary {
  id: number;
  title: string | null;
  original_filename: string;
  status: string;
}

const DIFFICULTIES = [
  { value: 'easy', label: 'Easy', hint: 'Recall the basics' },
  { value: 'medium', label: 'Medium', hint: 'Apply what you learned' },
  { value: 'hard', label: 'Hard', hint: 'Deep understanding' },
];

const QUESTION_TYPES = [
  { value: 'mcq', label: 'Multiple choice' },
  { value: 'short_answer', label: 'Short answer' },
  { value: 'true_false', label: 'True / False' },
  { value: 'fill_blank', label: 'Fill in the blank' },
];

export default function GenerateQuizPage() {
  const router = useRouter();
  const [documents, setDocuments] = useState<DocumentSummary[]>([]);
  const [documentsLoaded, setDocumentsLoaded] = useState(false);
  const [selectedDocIds, setSelectedDocIds] = useState<number[]>([]);
  const [numQuestions, setNumQuestions] = useState(5);
  const [difficulty, setDifficulty] = useState('medium');
  const [language, setLanguage] = useState('en');
  const [questionTypes, setQuestionTypes] = useState<string[]>(['mcq', 'short_answer']);
  const [topic, setTopic] = useState('');
  const [processingCount, setProcessingCount] = useState(0);
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState('');

  useEffect(() => {
    // Deep-linked from a gap or the chat ("Practice this topic") — prefill the
    // topic so the user can generate in one tap.
    const topicParam = new URLSearchParams(window.location.search).get('topic');
    if (topicParam) setTopic(topicParam);

    api
      .listDocuments({ limit: 100 })
      .then((docs: any) => {
        const all = docs as DocumentSummary[];
        const completed = all.filter((d) => d.status === 'completed');
        setDocuments(completed);
        setProcessingCount(
          all.filter((d) => d.status === 'pending' || d.status === 'processing').length
        );
        if (topicParam && completed.length > 0) {
          // Topic-driven practice spans all the learner's material.
          setSelectedDocIds(completed.map((d) => d.id));
        } else if (completed.length === 1) {
          // Preselect when there is exactly one document — the common case.
          setSelectedDocIds([completed[0].id]);
        }
      })
      .catch(() => setError('Could not load your documents. Refresh to try again.'))
      .finally(() => setDocumentsLoaded(true));
  }, []);

  // While a document is still processing, poll so it becomes selectable the
  // moment it's ready — no manual refresh needed.
  useEffect(() => {
    if (processingCount === 0) return;
    const timer = setTimeout(() => {
      api
        .listDocuments({ limit: 100 })
        .then((docs: any) => {
          const all = docs as DocumentSummary[];
          setDocuments(all.filter((d) => d.status === 'completed'));
          setProcessingCount(
            all.filter((d) => d.status === 'pending' || d.status === 'processing').length
          );
        })
        .catch(() => {});
    }, 4000);
    return () => clearTimeout(timer);
  }, [processingCount]);

  const toggleDoc = (id: number) => {
    setError('');
    setSelectedDocIds((prev) =>
      prev.includes(id) ? prev.filter((i) => i !== id) : [...prev, id]
    );
  };

  const toggleQuestionType = (type: string) => {
    setError('');
    setQuestionTypes((prev) =>
      prev.includes(type) ? prev.filter((t) => t !== type) : [...prev, type]
    );
  };

  const handleGenerate = async () => {
    if (selectedDocIds.length === 0) {
      setError('Pick at least one document to quiz yourself on.');
      return;
    }
    if (questionTypes.length === 0) {
      setError('Pick at least one question type.');
      return;
    }

    setLoading(true);
    setError('');
    try {
      const quiz = (await api.generateQuiz({
        document_ids: selectedDocIds,
        num_questions: numQuestions,
        difficulty,
        question_types: questionTypes,
        topic: topic || undefined,
        language,
      })) as Quiz;
      router.push(`/quizzes/${quiz.id}`);
    } catch (err) {
      setError(err instanceof Error ? err.message : 'Failed to generate the quiz. Try again.');
      setLoading(false);
    }
  };

  return (
    <AppShell title="Generate a quiz">
      <div className="mx-auto max-w-3xl">
        <div className="mb-6 flex items-center gap-3">
          <span className="flex h-10 w-10 shrink-0 items-center justify-center rounded-lg bg-primary/10 text-primary">
            <BookOpenCheck className="h-5 w-5" aria-hidden="true" />
          </span>
          <p className="text-sm text-muted-foreground">
            The questions come straight from your uploaded materials.
          </p>
        </div>

        <Card className="space-y-6 p-5">
          {error && (
            <div className="rounded-lg border border-destructive/40 bg-destructive/10 px-4 py-3 text-sm text-destructive">
              {error}
            </div>
          )}

          <div>
            <label className="mb-2 block text-sm font-medium">Your documents</label>
            {!documentsLoaded ? (
              <div className="flex items-center gap-2 rounded-lg border px-4 py-6 text-sm text-muted-foreground">
                <Loader2 className="h-4 w-4 animate-spin" aria-hidden="true" />
                Loading documents…
              </div>
            ) : documents.length === 0 && processingCount > 0 ? (
              <div className="flex flex-col items-center gap-3 rounded-lg border border-dashed px-4 py-8 text-center">
                <Loader2 className="h-8 w-8 animate-spin text-primary" aria-hidden="true" />
                <p className="text-sm text-muted-foreground">
                  Your document{processingCount === 1 ? ' is' : 's are'} still being prepared.
                  This page will update on its own — quizzes unlock as soon as
                  {processingCount === 1 ? ' it is' : ' they are'} ready.
                </p>
              </div>
            ) : documents.length === 0 ? (
              <div className="flex flex-col items-center gap-3 rounded-lg border border-dashed px-4 py-8 text-center">
                <FileText className="h-8 w-8 text-muted-foreground" aria-hidden="true" />
                <p className="text-sm text-muted-foreground">
                  You have no processed documents yet. Upload your study material first —
                  quizzes are generated from it.
                </p>
                <Link
                  href="/documents/upload"
                  className="inline-flex h-10 items-center gap-2 rounded-lg bg-primary px-4 text-sm font-semibold text-primary-foreground shadow-sm transition hover:bg-primary/90"
                >
                  <UploadCloud className="h-4 w-4" aria-hidden="true" />
                  Upload a document
                </Link>
              </div>
            ) : (
              <div className="max-h-56 space-y-1 overflow-y-auto rounded-lg border p-2">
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
              Number of questions: <span className="text-primary">{numQuestions}</span>
            </label>
            <input
              type="range"
              min={1}
              max={20}
              value={numQuestions}
              onChange={(e) => setNumQuestions(Number(e.target.value))}
              className="w-full accent-primary"
            />
          </div>

          <div>
            <label className="mb-2 block text-sm font-medium">Difficulty</label>
            <div className="grid gap-2 sm:grid-cols-3">
              {DIFFICULTIES.map((d) => (
                <button
                  key={d.value}
                  onClick={() => setDifficulty(d.value)}
                  className={`rounded-lg border px-4 py-3 text-left outline-none transition focus:border-primary focus:ring-4 focus:ring-primary/10 ${
                    difficulty === d.value
                      ? 'border-primary bg-primary/10'
                      : 'hover:bg-accent'
                  }`}
                >
                  <span className="block text-sm font-semibold">{d.label}</span>
                  <span className="block text-xs text-muted-foreground">{d.hint}</span>
                </button>
              ))}
            </div>
          </div>

          <div>
            <label className="mb-2 block text-sm font-medium">Question types</label>
            <div className="flex flex-wrap gap-2">
              {QUESTION_TYPES.map((t) => (
                <button
                  key={t.value}
                  onClick={() => toggleQuestionType(t.value)}
                  className={`rounded-full border px-4 py-1.5 text-sm outline-none transition focus:border-primary focus:ring-4 focus:ring-primary/10 ${
                    questionTypes.includes(t.value)
                      ? 'border-primary bg-primary text-primary-foreground'
                      : 'hover:bg-accent'
                  }`}
                >
                  {t.label}
                </button>
              ))}
            </div>
          </div>

          <div className="grid gap-4 sm:grid-cols-2">
            <div>
              <label className="mb-2 block text-sm font-medium">Language</label>
              <select
                value={language}
                onChange={(e) => setLanguage(e.target.value)}
                className="h-11 w-full rounded-lg border bg-background px-3 text-sm outline-none transition focus:border-primary focus:ring-4 focus:ring-primary/10"
              >
                <option value="en">English</option>
                <option value="uz">O&apos;zbekcha</option>
                <option value="ru">Русский</option>
              </select>
            </div>
            <div>
              <label className="mb-2 block text-sm font-medium">
                Topic <span className="font-normal text-muted-foreground">(optional)</span>
              </label>
              <input
                type="text"
                value={topic}
                onChange={(e) => setTopic(e.target.value)}
                placeholder="e.g. Photosynthesis"
                className="h-11 w-full rounded-lg border bg-background px-3 text-sm outline-none transition focus:border-primary focus:ring-4 focus:ring-primary/10"
              />
            </div>
          </div>

          <PrimaryButton
            onClick={handleGenerate}
            disabled={loading || documents.length === 0}
            className="h-11 w-full"
          >
            {loading ? (
              <>
                <Loader2 className="h-4 w-4 animate-spin" aria-hidden="true" />
                Creating your quiz — this takes a few seconds…
              </>
            ) : (
              <>
                <BookOpenCheck className="h-4 w-4" aria-hidden="true" />
                Generate quiz
              </>
            )}
          </PrimaryButton>
        </Card>
      </div>
    </AppShell>
  );
}
