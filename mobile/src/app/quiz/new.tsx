import { useState } from 'react';
import { Redirect, router } from 'expo-router';
import { api } from '@/lib/api';
import { DocumentChoices } from '@/components/document-choices';
import { Button, ErrorText, Page, Title } from '@/components/ui';
import { useApp, useCopy } from '@/lib/state';

export default function NewQuiz() {
  const { session, language } = useApp();
  const t = useCopy();
  const [selected, setSelected] = useState<number[]>([]);
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState<string | null>(null);
  if (!session) return <Redirect href="/login" />;
  async function generate() {
    if (!selected.length) return setError(t('selectDocuments'));
    setBusy(true); setError(null);
    try { const quiz = await api.generateQuiz(selected, language); router.replace({ pathname: '/quiz/[id]', params: { id: String(quiz.id) } }); }
    catch (reason) { setError(reason instanceof Error ? reason.message : 'Could not generate quiz'); }
    finally { setBusy(false); }
  }
  return <Page><Title>{t('quizzes')}</Title><DocumentChoices selected={selected} onChange={setSelected} /><ErrorText message={error} /><Button title={busy ? t('loading') : t('generate')} onPress={() => void generate()} disabled={busy} /></Page>;
}
