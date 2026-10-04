import { useEffect, useState } from 'react';
import { Redirect, useLocalSearchParams } from 'expo-router';
import { Text } from 'react-native';
import { api, type PlanDay } from '@/lib/api';
import { Body, Button, Busy, Card, colors, ErrorText, Page, Title } from '@/components/ui';
import { useApp, useCopy } from '@/lib/state';

export default function PlanDetail() {
  const { id } = useLocalSearchParams<{ id: string }>();
  const { session } = useApp();
  const t = useCopy();
  const planId = Number(id);
  const [days, setDays] = useState<PlanDay[]>([]);
  const [loading, setLoading] = useState(true);
  const [busy, setBusy] = useState<number | null>(null);
  const [error, setError] = useState<string | null>(null);
  async function load() {
    setLoading(true); setError(null);
    try { setDays(await api.planDays(planId)); }
    catch (reason) { setError(reason instanceof Error ? reason.message : 'Could not load plan'); }
    finally { setLoading(false); }
  }
  useEffect(() => {
    if (planId > 0) api.planDays(planId).then(setDays)
      .catch((reason) => setError(reason instanceof Error ? reason.message : 'Could not load plan'))
      .finally(() => setLoading(false));
  }, [planId]);
  if (!session) return <Redirect href="/login" />;
  async function complete(day: number) {
    setBusy(day); setError(null);
    try { const result = await api.completeDay(planId, day); setDays((current) => current.map((item) => item.day_number === day ? result : item)); }
    catch (reason) { setError(reason instanceof Error ? reason.message : 'Could not complete day'); }
    finally { setBusy(null); }
  }
  return <Page>
    <Title>{t('plans')}</Title>
    <ErrorText message={error} />
    {loading ? <Busy label={t('loading')} /> : days.map((day) => <Card key={day.day_number}>
      <Text style={{ color: colors.purple, fontWeight: '700' }}>{day.day_number} · {day.title}</Text>
      {day.description ? <Body>{day.description}</Body> : null}
      <Body>{day.estimated_minutes} min</Body>
      {day.is_completed ? <Body>✓ {t('complete')}</Body> : <Button title={busy === day.day_number ? t('loading') : t('complete')} onPress={() => void complete(day.day_number)} disabled={busy !== null} secondary />}
    </Card>)}
    <Button title={t('retry')} onPress={() => void load()} secondary />
  </Page>;
}
