import { useEffect, useState } from 'react';
import { Redirect, router } from 'expo-router';
import { Text } from 'react-native';
import { api, type Gap, type Plan, type Quiz } from '@/lib/api';
import { Body, Button, Busy, Card, colors, ErrorText, Page, Title } from '@/components/ui';
import { useApp, useCopy } from '@/lib/state';

export default function Study() {
  const { session } = useApp();
  const t = useCopy();
  const [quizzes, setQuizzes] = useState<Quiz[]>([]);
  const [plans, setPlans] = useState<Plan[]>([]);
  const [gaps, setGaps] = useState<Gap[]>([]);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);

  async function load() {
    setLoading(true); setError(null);
    const results = await Promise.allSettled([api.quizzes(), api.plans(), api.gaps()]);
    if (results[0].status === 'fulfilled') setQuizzes(results[0].value);
    if (results[1].status === 'fulfilled') setPlans(results[1].value);
    if (results[2].status === 'fulfilled') setGaps(results[2].value);
    if (results.some((result) => result.status === 'rejected')) setError('Some study data could not be loaded.');
    setLoading(false);
  }
  useEffect(() => {
    Promise.allSettled([api.quizzes(), api.plans(), api.gaps()]).then((results) => {
      if (results[0].status === 'fulfilled') setQuizzes(results[0].value);
      if (results[1].status === 'fulfilled') setPlans(results[1].value);
      if (results[2].status === 'fulfilled') setGaps(results[2].value);
      if (results.some((result) => result.status === 'rejected')) setError('Some study data could not be loaded.');
    }).finally(() => setLoading(false));
  }, []);
  if (!session) return <Redirect href="/login" />;

  return <Page>
    <Title>{t('study')}</Title>
    <Button title={`+ ${t('quizzes')}`} onPress={() => router.push('/quiz/new')} />
    <Button title={`+ ${t('plans')}`} onPress={() => router.push('/plan/new')} secondary />
    <ErrorText message={error} />
    {loading ? <Busy label={t('loading')} /> : null}
    <Text style={{ color: colors.ink, fontSize: 20, fontWeight: '700' }}>{t('quizzes')}</Text>
    {quizzes.length ? quizzes.map((quiz) => <Card key={quiz.id}><Text style={{ color: colors.ink, fontWeight: '700' }}>{quiz.title}</Text><Body>{quiz.topic || quiz.difficulty} · {quiz.total_questions}</Body><Button title={t('open')} onPress={() => router.push({ pathname: '/quiz/[id]', params: { id: String(quiz.id) } })} secondary /></Card>) : <Body>—</Body>}
    <Text style={{ color: colors.ink, fontSize: 20, fontWeight: '700' }}>{t('plans')}</Text>
    {plans.length ? plans.map((plan) => <Card key={plan.id}><Text style={{ color: colors.ink, fontWeight: '700' }}>{plan.title}</Text><Body>{Math.round(plan.completion_percentage)}%</Body><Button title={t('open')} onPress={() => router.push({ pathname: '/plan/[id]', params: { id: String(plan.id) } })} secondary /></Card>) : <Body>—</Body>}
    <Text style={{ color: colors.ink, fontSize: 20, fontWeight: '700' }}>{t('gaps')}</Text>
    {gaps.length ? gaps.map((gap) => <Card key={gap.id}><Text style={{ color: colors.ink, fontWeight: '700' }}>{gap.topic}</Text><Body>{gap.severity}</Body></Card>) : <Body>—</Body>}
    <Button title={t('retry')} onPress={() => void load()} secondary />
  </Page>;
}
