'use client';

import { useCallback, useEffect, useMemo, useState } from 'react';
import { useParams, useRouter } from 'next/navigation';
import Link from 'next/link';
import {
  ArrowLeft,
  BookOpenCheck,
  CheckCircle2,
  Circle,
  Loader2,
  MessageSquareText,
  Send,
  Trophy,
  XCircle,
} from 'lucide-react';
import { api, Quiz, QuizQuestion } from '@/lib/api';
import { ThemeToggle } from '@/components/theme-toggle';
import { LanguageToggle } from '@/components/language-toggle';
import { useI18n } from '@/components/i18n-provider';
import { errorMessage } from '@/lib/utils';

type Feedback = {
  is_correct: boolean;
  correct_answer?: string | null;
  explanation?: string | null;
  ai_feedback?: string | null;
  points_earned: number;
  attempt_completed: boolean;
  source_citation?: { page?: number | null; text?: string | null } | null;
};

type SavedAnswer = {
  id: number;
  user_answer: string;
  is_correct: boolean;
  correct_answer: string;
  explanation?: string | null;
  ai_feedback?: string | null;
  points_earned: number;
  source_citation?: { page?: number | null; text?: string | null } | null;
};

export default function QuizRunPage() {
  const { t } = useI18n();
  const params = useParams<{ quizId: string }>();
  const router = useRouter();
  const quizId = Number(params.quizId);

  const [quiz, setQuiz] = useState<Quiz | null>(null);
  const [attemptId, setAttemptId] = useState<number | null>(null);
  const [currentIndex, setCurrentIndex] = useState(0);
  const [answers, setAnswers] = useState<Record<number, string>>({});
  const [feedback, setFeedback] = useState<Record<number, Feedback>>({});
  const [loading, setLoading] = useState(true);
  const [submitting, setSubmitting] = useState(false);
  const [showSummary, setShowSummary] = useState(false);
  const [error, setError] = useState('');

  const loadQuiz = useCallback(async () => {
    setLoading(true);
    setError('');
    try {
      const quizData = await api.getQuiz(quizId);
      setQuiz(quizData);
      const attempt = (await api.startQuizAttempt(quizId)) as { id: number };
      setAttemptId(attempt.id);
      const saved = (await api.getQuizAttempt(attempt.id)) as { questions: SavedAnswer[] };
      const previousAnswers = Object.fromEntries(
        saved.questions.map((question) => [question.id, question.user_answer])
      );
      setAnswers(previousAnswers);
      setFeedback(
        Object.fromEntries(
          saved.questions.map((question) => [
            question.id,
            { ...question, attempt_completed: false },
          ])
        )
      );
      const orderedQuestions = [...(quizData.questions || [])].sort(
        (a, b) => a.order_index - b.order_index
      );
      const nextIndex = orderedQuestions.findIndex((question) => !(question.id in previousAnswers));
      setCurrentIndex(nextIndex < 0 ? 0 : nextIndex);
    } catch (err) {
      setError(errorMessage(err, t('errors.quizLoadFailed')));
    } finally {
      setLoading(false);
    }
  }, [quizId, t]);

  useEffect(() => {
    void api.restoreSession().then((authenticated) => {
      if (!authenticated) router.push('/login');
      else void loadQuiz();
    });
  }, [router, loadQuiz]);

  const questions = useMemo(() => {
    return [...(quiz?.questions || [])].sort((a, b) => a.order_index - b.order_index);
  }, [quiz]);

  const currentQuestion = questions[currentIndex];
  const completedCount = Object.keys(feedback).length;
  const allAnswered = questions.length > 0 && completedCount === questions.length;
  const correctCount = Object.values(feedback).filter((f) => f.is_correct).length;
  const scorePercent = allAnswered ? Math.round((correctCount / questions.length) * 100) : 0;

  const answerValue = currentQuestion ? answers[currentQuestion.id] || '' : '';

  // Hand the quiz result to the AI Companion so it can review it with the learner.
  const reviewWithChat = () => {
    const title = quiz?.title ?? 'the quiz';
    const wrong = questions.filter((q) => feedback[q.id] && !feedback[q.id].is_correct);
    let msg: string;
    if (wrong.length === 0) {
      msg = `I just scored ${scorePercent}% on the quiz "${title}". Quiz me with harder follow-up questions on the same topics to push me further.`;
    } else {
      const lines = wrong
        .slice(0, 8)
        .map((q, i) => {
          const correct = feedback[q.id]?.correct_answer;
          return `${i + 1}. ${q.question_text}${correct ? ` (correct answer: ${correct})` : ''}`;
        })
        .join('\n');
      msg = `I just took the quiz "${title}" and scored ${scorePercent}% (${correctCount}/${questions.length}). Help me understand the questions I got wrong and explain the concepts:\n${lines}`;
    }
    router.push(`/chat?q=${encodeURIComponent(msg)}`);
  };

  const setAnswer = (questionId: number, value: string) => {
    setAnswers((prev) => ({ ...prev, [questionId]: value }));
  };

  const submitCurrentAnswer = async () => {
    if (!currentQuestion || !attemptId || !answerValue.trim() || feedback[currentQuestion.id])
      return;
    setSubmitting(true);
    setError('');
    try {
      const result = (await api.submitAnswer(
        attemptId,
        currentQuestion.id,
        answerValue.trim()
      )) as Feedback;
      setFeedback((prev) => {
        const next = { ...prev, [currentQuestion.id]: result };
        if (Object.keys(next).length === questions.length) {
          setShowSummary(true);
        }
        return next;
      });
    } catch (err) {
      setError(errorMessage(err, t('errors.answerSubmitFailed')));
    } finally {
      setSubmitting(false);
    }
  };

  const optionsFor = (question: QuizQuestion) => {
    const choices = [
      ['A', question.option_a],
      ['B', question.option_b],
      ['C', question.option_c],
      ['D', question.option_d],
    ].filter((entry): entry is [string, string] => Boolean(entry[1]));
    if (question.is_true_false) {
      return [
        ['true', t('quizRun.true')],
        ['false', t('quizRun.false')],
      ];
    }
    return choices;
  };
  const currentOptions = currentQuestion ? optionsFor(currentQuestion) : [];

  if (loading) {
    return (
      <div className="flex min-h-screen items-center justify-center bg-background text-muted-foreground">
        <Loader2 className="mr-2 h-5 w-5 animate-spin" aria-hidden="true" />
        Loading quiz
      </div>
    );
  }

  if (showSummary && allAnswered && quiz) {
    const passed = scorePercent >= (quiz.passing_score ?? 70);
    const wrongCount = questions.filter((q) => feedback[q.id] && !feedback[q.id].is_correct).length;
    return (
      <div className="min-h-screen bg-background text-foreground">
        <header className="border-b bg-card">
          <div className="mx-auto flex h-16 max-w-3xl items-center justify-between px-4">
            <Link
              href="/dashboard"
              className="inline-flex items-center gap-2 text-sm font-medium text-muted-foreground transition hover:text-foreground"
            >
              <ArrowLeft className="h-4 w-4" aria-hidden="true" />
              {t('quizRun.back')}
            </Link>
            <div className="flex items-center gap-1"><LanguageToggle /><ThemeToggle /></div>
          </div>
        </header>
        <main className="mx-auto max-w-3xl px-4 py-10">
          <div className="rounded-xl border bg-card p-8 text-center shadow-sm">
            <span
              className={`mx-auto flex h-16 w-16 items-center justify-center rounded-full ${
                passed
                  ? 'bg-teal-500/15 text-teal-700 dark:text-teal-300'
                  : 'bg-amber-500/15 text-amber-600 dark:text-amber-400'
              }`}
            >
              <Trophy className="h-8 w-8" aria-hidden="true" />
            </span>
            <h1 className="mt-4 font-serif text-2xl font-medium">
              {passed ? t('quizRun.wellDone') : t('quizRun.keepPracticing')}
            </h1>
            <p className="mt-1 text-muted-foreground">{quiz.title}</p>
            <p className="mt-6 font-serif text-5xl font-semibold tabular-nums">{scorePercent}%</p>
            <p className="mt-2 text-sm text-muted-foreground">
              {correctCount} of {questions.length} correct
            </p>

            <div className="mx-auto mt-8 grid max-w-md gap-2 text-left">
              {questions.map((q, i) => {
                const f = feedback[q.id];
                return (
                  <button
                    key={q.id}
                    onClick={() => {
                      setShowSummary(false);
                      setCurrentIndex(i);
                    }}
                    className="flex items-center gap-3 rounded-lg border px-4 py-2.5 text-sm transition hover:bg-accent hover:text-accent-foreground"
                  >
                    {f?.is_correct ? (
                      <CheckCircle2 className="h-4 w-4 shrink-0 text-teal-600 dark:text-teal-400" aria-hidden="true" />
                    ) : (
                      <XCircle className="h-4 w-4 shrink-0 text-destructive" aria-hidden="true" />
                    )}
                    <span className="truncate">{q.question_text}</span>
                  </button>
                );
              })}
            </div>

            <div className="mt-8 flex flex-wrap justify-center gap-2">
              {wrongCount > 0 ? (
                <Link
                  href={`/quizzes/generate?topic=${encodeURIComponent(quiz.title)}`}
                  className="inline-flex h-10 items-center gap-2 rounded-lg bg-primary px-4 text-sm font-semibold text-primary-foreground shadow-sm transition hover:bg-primary/90"
                >
                  <BookOpenCheck className="h-4 w-4" aria-hidden="true" />
                  Practice weak areas
                </Link>
              ) : (
                <Link
                  href="/quizzes/generate"
                  className="inline-flex h-10 items-center gap-2 rounded-lg bg-primary px-4 text-sm font-semibold text-primary-foreground shadow-sm transition hover:bg-primary/90"
                >
                  <BookOpenCheck className="h-4 w-4" aria-hidden="true" />
                  Try another quiz
                </Link>
              )}
              <button
                type="button"
                onClick={reviewWithChat}
                className="inline-flex h-10 items-center gap-2 rounded-lg border bg-card px-4 text-sm font-semibold shadow-sm transition hover:bg-accent hover:text-accent-foreground"
              >
                <MessageSquareText className="h-4 w-4" aria-hidden="true" />
                Review with chat
              </button>
              <Link
                href="/gaps"
                className="inline-flex h-10 items-center gap-2 rounded-lg border bg-card px-4 text-sm font-semibold shadow-sm transition hover:bg-accent hover:text-accent-foreground"
              >
                <Trophy className="h-4 w-4" aria-hidden="true" />
                View gaps report
              </Link>
            </div>
          </div>
        </main>
      </div>
    );
  }

  return (
    <div className="min-h-screen bg-background text-foreground">
      <header className="border-b bg-card">
        <div className="mx-auto flex h-16 max-w-6xl items-center justify-between px-4">
          <Link
            href="/dashboard"
            className="inline-flex items-center gap-2 text-sm font-medium text-muted-foreground transition hover:text-foreground"
          >
            <ArrowLeft className="h-4 w-4" aria-hidden="true" />
            Dashboard
          </Link>
          <div className="flex items-center gap-3">
            <span className="text-sm tabular-nums text-muted-foreground">
              {t('quizRun.answered', { done: completedCount, total: questions.length })}
            </span>
            <div className="flex items-center gap-1"><LanguageToggle /><ThemeToggle /></div>
          </div>
        </div>
      </header>

      <main className="mx-auto grid max-w-6xl gap-6 px-4 py-8 lg:grid-cols-[1fr_260px]">
        <section className="rounded-xl border bg-card p-5 shadow-sm sm:p-6">
          {error && (
            <div className="mb-4 rounded-lg border border-destructive/40 bg-destructive/10 px-4 py-3 text-sm text-destructive">
              {error}
            </div>
          )}

          {!quiz || !currentQuestion ? (
            <div className="py-16 text-center text-muted-foreground">
              No questions found for this quiz.
            </div>
          ) : (
            <div className="space-y-6">
              <div>
                <p className="text-sm font-medium uppercase tracking-wide text-muted-foreground">
                  Question {currentIndex + 1} of {questions.length}
                </p>
                <h1 className="mt-2 font-serif text-2xl font-medium">{quiz.title}</h1>
                <p className="mt-1 text-sm capitalize text-muted-foreground">
                  {quiz.difficulty} difficulty
                </p>
              </div>

              <div className="rounded-lg bg-muted/50 p-5">
                <p className="whitespace-pre-wrap text-lg leading-7">
                  {currentQuestion.question_text}
                </p>
              </div>

              {['mcq', 'true_false'].includes(currentQuestion.question_type) ? (
                <div className="space-y-3">
                  {currentOptions.length === 0 && (
                    <p role="alert" className="rounded-lg border border-destructive/40 bg-destructive/10 p-4 text-sm text-destructive">
                      {t('quizRun.missingChoices')}{' '}
                      <Link href="/quizzes/generate" className="font-semibold underline underline-offset-2">
                        {t('quizRun.createQuiz')}
                      </Link>
                    </p>
                  )}
                  {currentOptions.map(([key, label]) => (
                    <button
                      key={key}
                      type="button"
                      onClick={() => setAnswer(currentQuestion.id, key)}
                      disabled={Boolean(feedback[currentQuestion.id])}
                      className={`flex w-full items-center rounded-lg border p-4 text-left text-sm transition ${
                        answerValue === key
                          ? 'border-primary bg-primary/10'
                          : 'hover:bg-accent hover:text-accent-foreground'
                      }`}
                    >
                      <span
                        className={`mr-3 flex h-7 w-7 shrink-0 items-center justify-center rounded-full border text-xs font-semibold ${
                          answerValue === key ? 'border-primary bg-primary text-primary-foreground' : ''
                        }`}
                      >
                        {key === 'true' ? '✓' : key === 'false' ? '✕' : key}
                      </span>
                      {label}
                    </button>
                  ))}
                </div>
              ) : (
                <textarea
                  value={answerValue}
                  onChange={(event) => setAnswer(currentQuestion.id, event.target.value)}
                  disabled={Boolean(feedback[currentQuestion.id])}
                  rows={6}
                  className="w-full rounded-lg border bg-background p-4 text-sm outline-none transition focus:border-primary focus:ring-4 focus:ring-primary/10"
                  placeholder={t('quizRun.answerPlaceholder')}
                />
              )}

              {feedback[currentQuestion.id] && (
                <div
                  className={`rounded-lg border p-4 ${
                    feedback[currentQuestion.id].is_correct
                      ? 'border-teal-500/40 bg-teal-500/10'
                      : 'border-destructive/40 bg-destructive/10'
                  }`}
                >
                  <div className="flex items-center font-medium">
                    {feedback[currentQuestion.id].is_correct ? (
                      <CheckCircle2 className="mr-2 h-5 w-5 text-teal-700 dark:text-teal-300" aria-hidden="true" />
                    ) : (
                      <XCircle className="mr-2 h-5 w-5 text-destructive" aria-hidden="true" />
                    )}
                    {feedback[currentQuestion.id].is_correct ? t('quizRun.correct') : t('quizRun.notQuite')}
                  </div>
                  {!feedback[currentQuestion.id].is_correct && (
                    <p className="mt-2 text-sm">
                      {t('quizRun.correctAnswer', { answer: feedback[currentQuestion.id].correct_answer || '' })}
                    </p>
                  )}
                  {(feedback[currentQuestion.id].ai_feedback ||
                    feedback[currentQuestion.id].explanation) && (
                    <p className="mt-2 text-sm leading-6">
                      {feedback[currentQuestion.id].ai_feedback ||
                        feedback[currentQuestion.id].explanation}
                    </p>
                  )}
                  {feedback[currentQuestion.id].source_citation?.text && (
                    <p className="mt-3 border-t pt-3 text-xs leading-5 text-muted-foreground">
                      Source{feedback[currentQuestion.id].source_citation?.page ? `, page ${feedback[currentQuestion.id].source_citation?.page}` : ''}:{' '}
                      {feedback[currentQuestion.id].source_citation?.text}
                    </p>
                  )}
                </div>
              )}

              <div className="flex flex-wrap items-center justify-between gap-3">
                <button
                  type="button"
                  onClick={() => setCurrentIndex((value) => Math.max(0, value - 1))}
                  disabled={currentIndex === 0}
                  className="inline-flex h-10 items-center rounded-lg border bg-card px-4 text-sm font-medium shadow-sm transition hover:bg-accent hover:text-accent-foreground disabled:opacity-40"
                >
                  Previous
                </button>
                <div className="flex gap-3">
                  {feedback[currentQuestion.id] && allAnswered ? (
                    <button
                      type="button"
                      onClick={() => setShowSummary(true)}
                      className="inline-flex h-10 items-center justify-center gap-2 rounded-lg bg-primary px-4 text-sm font-semibold text-primary-foreground shadow-sm transition hover:bg-primary/90"
                    >
                      <Trophy className="h-4 w-4" aria-hidden="true" />
                      See results
                    </button>
                  ) : (
                    <button
                      type="button"
                      onClick={submitCurrentAnswer}
                      disabled={
                        submitting || !answerValue.trim() || Boolean(feedback[currentQuestion.id])
                      }
                      className="inline-flex h-10 items-center justify-center gap-2 rounded-lg bg-primary px-4 text-sm font-semibold text-primary-foreground shadow-sm transition hover:bg-primary/90 disabled:opacity-60"
                    >
                      {submitting ? (
                        <Loader2 className="h-4 w-4 animate-spin" aria-hidden="true" />
                      ) : (
                        <Send className="h-4 w-4" aria-hidden="true" />
                      )}
                      {t('quizRun.submit')}
                    </button>
                  )}
                  <button
                    type="button"
                    onClick={() =>
                      setCurrentIndex((value) => Math.min(questions.length - 1, value + 1))
                    }
                    disabled={currentIndex === questions.length - 1}
                    className="inline-flex h-10 items-center rounded-lg border bg-card px-4 text-sm font-medium shadow-sm transition hover:bg-accent hover:text-accent-foreground disabled:opacity-40"
                  >
                    {t('quizRun.next')}
                  </button>
                </div>
              </div>
            </div>
          )}
        </section>

        <aside className="h-fit rounded-xl border bg-card p-4 shadow-sm">
          <h2 className="text-lg font-semibold">{t('quizRun.questions')}</h2>
          <div className="mt-4 grid grid-cols-6 gap-2 sm:grid-cols-8 lg:grid-cols-4">
            {questions.map((question, index) => (
              <button
                key={question.id}
                type="button"
                onClick={() => setCurrentIndex(index)}
                aria-label={`Go to question ${index + 1}`}
                className={`flex h-10 items-center justify-center rounded-lg border text-sm transition ${
                  currentIndex === index
                    ? 'border-primary bg-primary text-primary-foreground'
                    : feedback[question.id]
                    ? feedback[question.id].is_correct
                      ? 'border-teal-500/40 bg-teal-500/10 text-teal-700 dark:text-teal-300'
                      : 'border-destructive/40 bg-destructive/10 text-destructive'
                    : 'text-muted-foreground hover:bg-accent hover:text-accent-foreground'
                }`}
              >
                {feedback[question.id] ? (
                  feedback[question.id].is_correct ? (
                    <CheckCircle2 className="h-4 w-4" aria-hidden="true" />
                  ) : (
                    <XCircle className="h-4 w-4" aria-hidden="true" />
                  )
                ) : (
                  <Circle className="h-4 w-4" aria-hidden="true" />
                )}
              </button>
            ))}
          </div>
          {allAnswered && (
            <button
              onClick={() => setShowSummary(true)}
              className="mt-5 inline-flex h-10 w-full items-center justify-center gap-2 rounded-lg bg-primary text-sm font-semibold text-primary-foreground shadow-sm transition hover:bg-primary/90"
            >
              <Trophy className="h-4 w-4" aria-hidden="true" />
              See results
            </button>
          )}
        </aside>
      </main>
    </div>
  );
}
