import { useState } from 'react';
import { Redirect, router } from 'expo-router';
import { api } from '@/lib/api';
import { DocumentChoices } from '@/components/document-choices';
import { Button, ErrorText, Page, Title } from '@/components/ui';
import { useApp, useCopy } from '@/lib/state';

export default function NewPlan() {
  const { session } = useApp();
  const t = useCopy();
  const [selected, setSelected] = useState<number[]>([]);
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState<string | null>(null);
  if (!session) return <Redirect href="/login" />;
  async function generate() {
    if (!selected.length) return setError(t('selectDocuments'));
    setBusy(true); setError(null);
    try { const { plan } = await api.generatePlan(selected); router.replace({ pathname: '/plan/[id]', params: { id: String(plan.id) } }); }
    catch (reason) { setError(reason instanceof Error ? reason.message : 'Could not generate plan'); }
    finally { setBusy(false); }
  }
  return <Page><Title>{t('plans')} · 7</Title><DocumentChoices selected={selected} onChange={setSelected} /><ErrorText message={error} /><Button title={busy ? t('loading') : t('generate')} onPress={() => void generate()} disabled={busy} /></Page>;
}
