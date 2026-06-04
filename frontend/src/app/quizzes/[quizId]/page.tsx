'use client';

import { useEffect, useMemo, useState } from 'react';
import { useParams, useRouter } from 'next/navigation';
import Link from 'next/link';
import { CheckCircle2, ChevronLeft, Circle, Loader2, Send, XCircle } from 'lucide-react';
import { api, Quiz, QuizQuestion } from '@/lib/api';

type Feedback = {
  is_correct: boolean;
  correct_answer?: string | null;
  explanation?: string | null;
  ai_feedback?: string | null;
  points_earned: number;
  attempt_completed: boolean;
};

export default function QuizRunPage() {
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
  const [error, setError] = useState('');

  useEffect(() => {
    const token = localStorage.getItem('access_token');
    if (!token) {
      router.push('/login');
      return;
    }
    void loadQuiz();
  }, [router, quizId]);

  const questions = useMemo(() => {
    return [...(quiz?.questions || [])].sort((a, b) => a.order_index - b.order_index);
  }, [quiz]);

  const currentQuestion = questions[currentIndex];
  const completedCount = Object.keys(feedback).length;

  const loadQuiz = async () => {
    setLoading(true);
    setError('');
    try {
      const quizData = await api.getQuiz(quizId);
      setQuiz(quizData);
      const attempt = await api.startQuizAttempt(quizId) as { id: number };
      setAttemptId(attempt.id);
    } catch (err) {
      setError(err instanceof Error ? err.message : 'Failed to load quiz');
    } finally {
      setLoading(false);
    }
  };

  const answerValue = currentQuestion ? answers[currentQuestion.id] || '' : '';

  const setAnswer = (questionId: number, value: string) => {
    setAnswers((prev) => ({ ...prev, [questionId]: value }));
  };

  const submitCurrentAnswer = async () => {
    if (!currentQuestion || !attemptId || !answerValue.trim() || feedback[currentQuestion.id]) return;
    setSubmitting(true);
    setError('');
    try {
      const result = await api.submitAnswer(attemptId, currentQuestion.id, answerValue.trim()) as Feedback;
      setFeedback((prev) => ({ ...prev, [currentQuestion.id]: result }));
    } catch (err) {
      setError(err instanceof Error ? err.message : 'Failed to submit answer');
    } finally {
      setSubmitting(false);
    }
  };

  const optionsFor = (question: QuizQuestion) => {
    return [
      ['A', question.option_a],
      ['B', question.option_b],
      ['C', question.option_c],
      ['D', question.option_d],
    ].filter((entry): entry is [string, string] => Boolean(entry[1]));
  };

  if (loading) {
    return (
      <div className="flex min-h-screen items-center justify-center bg-gray-50 text-gray-700">
        <Loader2 className="mr-2 h-5 w-5 animate-spin" />
        Loading quiz
      </div>
    );
  }

  return (
    <div className="min-h-screen bg-gray-50 dark:bg-gray-900">
      <header className="border-b bg-white dark:border-gray-800 dark:bg-gray-950">
        <div className="mx-auto flex h-16 max-w-6xl items-center justify-between px-4">
          <Link href="/dashboard" className="inline-flex items-center text-sm font-medium text-gray-600 hover:text-gray-950 dark:text-gray-300 dark:hover:text-white">
            <ChevronLeft className="mr-1 h-4 w-4" />
            Dashboard
          </Link>
          <div className="text-sm text-gray-500 dark:text-gray-400">
            {completedCount}/{questions.length} answered
          </div>
        </div>
      </header>

      <main className="mx-auto grid max-w-6xl gap-6 px-4 py-8 lg:grid-cols-[1fr_280px]">
        <section className="rounded-lg border bg-white p-6 shadow-sm dark:border-gray-800 dark:bg-gray-950">
          {error && (
            <div className="mb-4 rounded-md bg-red-50 p-3 text-sm text-red-700 dark:bg-red-950/40 dark:text-red-300">
              {error}
            </div>
          )}

          {!quiz || !currentQuestion ? (
            <div className="py-16 text-center text-gray-500">No questions found for this quiz.</div>
          ) : (
            <div className="space-y-6">
              <div>
                <p className="text-sm font-medium uppercase tracking-wide text-gray-500">
                  Question {currentIndex + 1} of {questions.length}
                </p>
                <h1 className="mt-2 text-2xl font-semibold text-gray-950 dark:text-white">{quiz.title}</h1>
                <p className="mt-1 text-sm capitalize text-gray-500">{quiz.difficulty} difficulty</p>
              </div>

              <div className="rounded-lg bg-gray-50 p-5 dark:bg-gray-900">
                <p className="whitespace-pre-wrap text-lg leading-7 text-gray-950 dark:text-gray-100">
                  {currentQuestion.question_text}
                </p>
              </div>

              {['mcq', 'true_false'].includes(currentQuestion.question_type) ? (
                <div className="space-y-3">
                  {optionsFor(currentQuestion).map(([key, label]) => (
                    <button
                      key={key}
                      type="button"
                      onClick={() => setAnswer(currentQuestion.id, key)}
                      disabled={Boolean(feedback[currentQuestion.id])}
                      className={`flex w-full items-center rounded-lg border p-4 text-left text-sm transition ${
                        answerValue === key
                          ? 'border-blue-600 bg-blue-50 text-blue-950 dark:bg-blue-950/40 dark:text-blue-100'
                          : 'border-gray-200 bg-white hover:bg-gray-50 dark:border-gray-800 dark:bg-gray-950 dark:hover:bg-gray-900'
                      }`}
                    >
                      <span className="mr-3 flex h-7 w-7 shrink-0 items-center justify-center rounded-full border text-xs font-semibold">
                        {key}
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
                  className="w-full rounded-lg border border-gray-300 bg-white p-4 text-sm outline-none focus:border-blue-600 dark:border-gray-700 dark:bg-gray-950 dark:text-white"
                  placeholder="Write your answer..."
                />
              )}

              {feedback[currentQuestion.id] && (
                <div className={`rounded-lg border p-4 ${
                  feedback[currentQuestion.id].is_correct
                    ? 'border-green-200 bg-green-50 text-green-900 dark:border-green-900 dark:bg-green-950/30 dark:text-green-100'
                    : 'border-red-200 bg-red-50 text-red-900 dark:border-red-900 dark:bg-red-950/30 dark:text-red-100'
                }`}>
                  <div className="flex items-center font-medium">
                    {feedback[currentQuestion.id].is_correct ? (
                      <CheckCircle2 className="mr-2 h-5 w-5" />
                    ) : (
                      <XCircle className="mr-2 h-5 w-5" />
                    )}
                    {feedback[currentQuestion.id].is_correct ? 'Correct' : 'Review this answer'}
                  </div>
                  <p className="mt-2 text-sm">
                    Correct answer: {feedback[currentQuestion.id].correct_answer}
                  </p>
                  {(feedback[currentQuestion.id].ai_feedback || feedback[currentQuestion.id].explanation) && (
                    <p className="mt-2 text-sm leading-6">
                      {feedback[currentQuestion.id].ai_feedback || feedback[currentQuestion.id].explanation}
                    </p>
                  )}
                  {currentQuestion.source_text && (
                    <p className="mt-3 border-t border-current/20 pt-3 text-xs leading-5 opacity-80">
                      Source{currentQuestion.source_page ? `, page ${currentQuestion.source_page}` : ''}: {currentQuestion.source_text}
                    </p>
                  )}
                </div>
              )}

              <div className="flex flex-wrap items-center justify-between gap-3">
                <button
                  type="button"
                  onClick={() => setCurrentIndex((value) => Math.max(0, value - 1))}
                  disabled={currentIndex === 0}
                  className="rounded-md border border-gray-300 px-4 py-2 text-sm disabled:opacity-40 dark:border-gray-700"
                >
                  Previous
                </button>
                <div className="flex gap-3">
                  <button
                    type="button"
                    onClick={submitCurrentAnswer}
                    disabled={submitting || !answerValue.trim() || Boolean(feedback[currentQuestion.id])}
                    className="inline-flex items-center rounded-md bg-blue-600 px-4 py-2 text-sm font-medium text-white disabled:opacity-40"
                  >
                    {submitting ? <Loader2 className="mr-2 h-4 w-4 animate-spin" /> : <Send className="mr-2 h-4 w-4" />}
                    Submit
                  </button>
                  <button
                    type="button"
                    onClick={() => setCurrentIndex((value) => Math.min(questions.length - 1, value + 1))}
                    disabled={currentIndex === questions.length - 1}
                    className="rounded-md bg-gray-950 px-4 py-2 text-sm font-medium text-white disabled:opacity-40 dark:bg-white dark:text-gray-950"
                  >
                    Next
                  </button>
                </div>
              </div>
            </div>
          )}
        </section>

        <aside className="rounded-lg border bg-white p-4 shadow-sm dark:border-gray-800 dark:bg-gray-950">
          <h2 className="text-sm font-semibold text-gray-950 dark:text-white">Questions</h2>
          <div className="mt-4 grid grid-cols-5 gap-2 lg:grid-cols-4">
            {questions.map((question, index) => (
              <button
                key={question.id}
                type="button"
                onClick={() => setCurrentIndex(index)}
                className={`flex h-10 items-center justify-center rounded-md border text-sm ${
                  currentIndex === index
                    ? 'border-blue-600 bg-blue-600 text-white'
                    : feedback[question.id]
                    ? 'border-green-200 bg-green-50 text-green-700 dark:border-green-900 dark:bg-green-950/30'
                    : 'border-gray-200 bg-white text-gray-600 dark:border-gray-800 dark:bg-gray-950 dark:text-gray-300'
                }`}
              >
                {feedback[question.id] ? <CheckCircle2 className="h-4 w-4" /> : <Circle className="h-4 w-4" />}
              </button>
            ))}
          </div>
          {questions.length > 0 && completedCount === questions.length && (
            <div className="mt-5 rounded-md bg-gray-100 p-3 text-sm text-gray-700 dark:bg-gray-900 dark:text-gray-300">
              Quiz complete. Your answers have been saved for gap detection and future learning plans.
            </div>
          )}
        </aside>
      </main>
    </div>
  );
}
