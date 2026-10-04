import { useEffect, useState } from 'react';
import { router } from 'expo-router';
import { api, type Workspace } from '@/lib/api';
import { Button, Busy, ErrorText, Field, Page, Title, Body } from '@/components/ui';
import { GroupCard } from '@/components/group-card';
import { useCopy } from '@/lib/state';

export default function Groups() {
  const t = useCopy();
  const [groups, setGroups] = useState<Workspace[]>([]);
  const [code, setCode] = useState('');
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);

  async function load() {
    setLoading(true); setError(null);
    try { setGroups(await api.groups()); }
    catch (reason) { setError(reason instanceof Error ? reason.message : 'Could not load groups'); }
    finally { setLoading(false); }
  }
  useEffect(() => {
    api.groups().then(setGroups)
      .catch((reason) => setError(reason instanceof Error ? reason.message : 'Could not load groups'))
      .finally(() => setLoading(false));
  }, []);

  async function join() {
    if (code.trim().length < 4) return setError(t('required'));
    setError(null);
    try {
      const group = await api.joinCode(code.trim());
      setCode('');
      await load();
      router.push({ pathname: '/group/[id]', params: { id: String(group.id) } });
    } catch (reason) { setError(reason instanceof Error ? reason.message : 'Could not join group'); }
  }

  return <Page>
    <Title>{t('myGroups')}</Title>
    <Button title={t('createGroup')} onPress={() => router.push('/group/new')} />
    <Field label={t('joinCode')} value={code} onChangeText={setCode} autoCapitalize="characters" />
    <Button title={t('join')} onPress={() => void join()} secondary />
    <ErrorText message={error} />
    {groups.map((group) => <GroupCard key={group.id} group={group} action={t('open')} onPress={() => router.push({ pathname: '/group/[id]', params: { id: String(group.id) } })} />)}
    {loading ? <Busy label={t('loading')} /> : groups.length === 0 ? <Body>{t('noGroups')}</Body> : null}
    <Button title={t('retry')} onPress={() => void load()} secondary />
  </Page>;
}
