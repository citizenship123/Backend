import { useState } from 'react';
import { Redirect, router } from 'expo-router';
import { api } from '@/lib/api';
import { Button, Card, ErrorText, Field, Page, Title } from '@/components/ui';
import { useApp, useCopy } from '@/lib/state';

export default function NewGroup() {
  const { session } = useApp();
  const t = useCopy();
  const [name, setName] = useState('');
  const [description, setDescription] = useState('');
  const [subject, setSubject] = useState('');
  const [visibility, setVisibility] = useState<'public' | 'private'>('public');
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState<string | null>(null);

  if (!session) return <Redirect href="/login" />;
  async function submit() {
    if (!name.trim()) return setError(t('required'));
    setBusy(true); setError(null);
    try {
      const group = await api.createGroup({ name: name.trim(), description: description.trim(), subject: subject.trim(), visibility });
      router.replace({ pathname: '/group/[id]', params: { id: String(group.id) } });
    } catch (reason) { setError(reason instanceof Error ? reason.message : 'Could not create group'); }
    finally { setBusy(false); }
  }

  return <Page>
    <Title>{t('createGroup')}</Title>
    <Card>
      <Field label={t('groupName')} value={name} onChangeText={setName} maxLength={120} />
      <Field label={t('subject')} value={subject} onChangeText={setSubject} maxLength={120} />
      <Field label={t('description')} value={description} onChangeText={setDescription} multiline maxLength={2000} />
      <Button title={visibility === 'public' ? t('public') : t('private')} onPress={() => setVisibility(visibility === 'public' ? 'private' : 'public')} secondary />
      <ErrorText message={error} />
      <Button title={busy ? t('loading') : t('createGroup')} onPress={() => void submit()} disabled={busy} />
    </Card>
  </Page>;
}
