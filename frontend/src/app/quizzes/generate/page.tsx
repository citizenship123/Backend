'use client';

import { useState, useEffect } from 'react';
import { useRouter } from 'next/navigation';
import Link from 'next/link';
import { api, Quiz } from '@/lib/api';
import { AppShell } from '@/components/app-shell';
import { useI18n } from '@/components/i18n-provider';
import { Card, PrimaryButton } from '@/components/ui';
import { BookOpenCheck, FileText, Loader2, UploadCloud } from 'lucide-react';

interface DocumentSummary {
  id: number;
  title: string | null;
  original_filename: string;
  status: string;
}

const DIFFICULTIES = [
  { value: 'easy', labelKey: 'quiz.easy', hintKey: 'quiz.easyHint' },
  { value: 'medium', labelKey: 'quiz.medium', hintKey: 'quiz.mediumHint' },
  { value: 'hard', labelKey: 'quiz.hard', hintKey: 'quiz.hardHint' },
];

const QUESTION_TYPES = [
  { value: 'mcq', labelKey: 'quiz.mcq' },
  { value: 'short_answer', labelKey: 'quiz.short' },
  { value: 'true_false', labelKey: 'quiz.trueFalse' },
  { value: 'fill_blank', labelKey: 'quiz.blank' },
];

export default function GenerateQuizPage() {
  const { t, language: interfaceLanguage } = useI18n();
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

  useEffect(() => setLanguage(interfaceLanguage), [interfaceLanguage]);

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
      .catch(() => setError(t('docs.loadFailed')))
      .finally(() => setDocumentsLoaded(true));
  }, [t]);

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
      setError(t('quiz.selectDoc'));
      return;
    }
    if (questionTypes.length === 0) {
      setError(t('quiz.selectType'));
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
      setError(err instanceof Error ? err.message : t('quiz.failed'));
      setLoading(false);
    }
  };

  return (
    <AppShell title={t('dashboard.generateQuiz')}>
      <div className="mx-auto max-w-3xl">
        <div className="mb-6 flex items-center gap-3">
          <span className="flex h-10 w-10 shrink-0 items-center justify-center rounded-lg bg-primary/10 text-primary">
            <BookOpenCheck className="h-5 w-5" aria-hidden="true" />
          </span>
          <p className="text-sm text-muted-foreground">
            {t('quiz.intro')}
          </p>
        </div>

        <Card className="space-y-6 p-5">
          {error && (
            <div className="rounded-lg border border-destructive/40 bg-destructive/10 px-4 py-3 text-sm text-destructive">
              {error}
            </div>
          )}

          <div>
            <label className="mb-2 block text-sm font-medium">{t('quiz.documents')}</label>
            {!documentsLoaded ? (
              <div className="flex items-center gap-2 rounded-lg border px-4 py-6 text-sm text-muted-foreground">
                <Loader2 className="h-4 w-4 animate-spin" aria-hidden="true" />
                {t('quiz.loadingDocs')}
              </div>
            ) : documents.length === 0 && processingCount > 0 ? (
              <div className="flex flex-col items-center gap-3 rounded-lg border border-dashed px-4 py-8 text-center">
                <Loader2 className="h-8 w-8 animate-spin text-primary" aria-hidden="true" />
                <p className="text-sm text-muted-foreground">
                  {t('quiz.processing')}
                </p>
              </div>
            ) : documents.length === 0 ? (
              <div className="flex flex-col items-center gap-3 rounded-lg border border-dashed px-4 py-8 text-center">
                <FileText className="h-8 w-8 text-muted-foreground" aria-hidden="true" />
                <p className="text-sm text-muted-foreground">
                  {t('quiz.noDocs')}
                </p>
                <Link
                  href="/documents/upload"
                  className="inline-flex h-10 items-center gap-2 rounded-lg bg-primary px-4 text-sm font-semibold text-primary-foreground shadow-sm transition hover:bg-primary/90"
                >
                  <UploadCloud className="h-4 w-4" aria-hidden="true" />
                  {t('dashboard.uploadDocument')}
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
              {t('quiz.count')}: <span className="text-primary">{numQuestions}</span>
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
            <label className="mb-2 block text-sm font-medium">{t('quiz.difficulty')}</label>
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
                  <span className="block text-sm font-semibold">{t(d.labelKey)}</span>
                  <span className="block text-xs text-muted-foreground">{t(d.hintKey)}</span>
                </button>
              ))}
            </div>
          </div>

          <div>
            <label className="mb-2 block text-sm font-medium">{t('quiz.types')}</label>
            <div className="flex flex-wrap gap-2">
              {QUESTION_TYPES.map((questionType) => (
                <button
                  key={questionType.value}
                  onClick={() => toggleQuestionType(questionType.value)}
                  className={`rounded-full border px-4 py-1.5 text-sm outline-none transition focus:border-primary focus:ring-4 focus:ring-primary/10 ${
                    questionTypes.includes(questionType.value)
                      ? 'border-primary bg-primary text-primary-foreground'
                      : 'hover:bg-accent'
                  }`}
                >
                  {t(questionType.labelKey)}
                </button>
              ))}
            </div>
          </div>

          <div className="grid gap-4 sm:grid-cols-2">
            <div>
              <label className="mb-2 block text-sm font-medium">{t('quiz.language')}</label>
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
                {t('quiz.topic')} <span className="font-normal text-muted-foreground">{t('auth.optional')}</span>
              </label>
              <input
                type="text"
                value={topic}
                onChange={(e) => setTopic(e.target.value)}
                placeholder={t('quiz.topicPlaceholder')}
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
                {t('quiz.generating')}
              </>
            ) : (
              <>
                <BookOpenCheck className="h-4 w-4" aria-hidden="true" />
                {t('dashboard.generateQuiz')}
              </>
            )}
          </PrimaryButton>
        </Card>
      </div>
    </AppShell>
  );
}
