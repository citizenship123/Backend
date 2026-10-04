import { useEffect, useState } from 'react';
import { Redirect, useLocalSearchParams } from 'expo-router';
import { Text } from 'react-native';
import { api, type QuizDetail } from '@/lib/api';
import { Body, Button, Busy, Card, colors, ErrorText, Field, Page, Title } from '@/components/ui';
import { useApp, useCopy } from '@/lib/state';

type Feedback = { is_correct: boolean; correct_answer: string | null; explanation: string | null };

export default function QuizRun() {
  const { id } = useLocalSearchParams<{ id: string }>();
  const { session } = useApp();
  const t = useCopy();
  const quizId = Number(id);
  const [quiz, setQuiz] = useState<QuizDetail | null>(null);
  const [attemptId, setAttemptId] = useState<number | null>(null);
  const [index, setIndex] = useState(0);
  const [answer, setAnswer] = useState('');
  const [feedback, setFeedback] = useState<Record<number, Feedback>>({});
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState<string | null>(null);
  useEffect(() => { if (quizId > 0) api.quiz(quizId).then(setQuiz).catch((reason) => setError(reason instanceof Error ? reason.message : 'Could not load quiz')); }, [quizId]);
  if (!session) return <Redirect href="/login" />;
  const questions = [...(quiz?.questions || [])].sort((a, b) => a.order_index - b.order_index);
  const question = questions[index];
  const result = question && feedback[question.id];
  async function start() {
    setBusy(true); setError(null);
    try { setAttemptId((await api.startQuiz(quizId)).id); setIndex(0); setFeedback({}); }
    catch (reason) { setError(reason instanceof Error ? reason.message : 'Could not start quiz'); }
    finally { setBusy(false); }
  }
  async function submit() {
    if (!question || !attemptId || !answer.trim() || result) return;
    setBusy(true); setError(null);
    try { const value = await api.answerQuiz(attemptId, question.id, answer.trim()); setFeedback((current) => ({ ...current, [question.id]: value })); }
    catch (reason) { setError(reason instanceof Error ? reason.message : 'Could not submit answer'); }
    finally { setBusy(false); }
  }
  const options = question?.is_true_false ? [['true', 'True'], ['false', 'False']] :
    ([['A', question?.option_a], ['B', question?.option_b], ['C', question?.option_c], ['D', question?.option_d]] as [string, string | null | undefined][]).filter((item): item is [string, string] => Boolean(item[1]));
  return <Page>
    <Title>{quiz?.title || t('quizzes')}</Title>
    <ErrorText message={error} />
    {!quiz ? <Busy label={t('loading')} /> : !attemptId ? <Card><Body>{questions.length} · {quiz.difficulty}</Body><Button title={t('start')} onPress={() => void start()} disabled={busy || !questions.length} /></Card> :
      Object.keys(feedback).length === questions.length ? <Card><Title>{Object.values(feedback).filter((item) => item.is_correct).length} / {questions.length}</Title><Button title={t('start')} onPress={() => void start()} disabled={busy} secondary /></Card> : question ? <Card>
        <Body>{index + 1} / {questions.length}</Body>
        <Text style={{ color: colors.ink, fontSize: 18, lineHeight: 26, fontWeight: '600' }}>{question.question_text}</Text>
        {options.length ? options.map(([value, label]) => <Button key={value} title={`${answer === value ? '● ' : '○ '}${label}`} onPress={() => setAnswer(value)} disabled={Boolean(result)} secondary />) :
          <Field label={t('reply')} value={answer} onChangeText={setAnswer} editable={!result} maxLength={500} />}
        {result ? <><Text style={{ color: result.is_correct ? '#087657' : colors.danger, fontWeight: '700' }}>{result.is_correct ? t('correct') : `${t('incorrect')}: ${result.correct_answer || ''}`}</Text>
          {result.explanation ? <Body>{result.explanation}</Body> : null}
          <Button title={t('next')} onPress={() => { setIndex(index + 1); setAnswer(''); }} /></> :
          <Button title={busy ? t('loading') : t('send')} onPress={() => void submit()} disabled={busy || !answer.trim()} />}
      </Card> : null}
  </Page>;
}
