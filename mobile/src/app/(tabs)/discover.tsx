import { useEffect, useState } from 'react';
import { router } from 'expo-router';
import { api, type Workspace } from '@/lib/api';
import { Button, Busy, ErrorText, Field, Page, Title, Body } from '@/components/ui';
import { GroupCard } from '@/components/group-card';
import { useCopy } from '@/lib/state';

export default function Discover() {
  const t = useCopy();
  const [input, setInput] = useState('');
  const [search, setSearch] = useState('');
  const [groups, setGroups] = useState<Workspace[]>([]);
  const [offset, setOffset] = useState(0);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);
  const [hasMore, setHasMore] = useState(false);

  async function load(query = search, nextOffset = 0) {
    setLoading(true); setError(null);
    try {
      const result = await api.discover(query, nextOffset);
      setGroups(nextOffset ? (current) => [...current, ...result] : result);
      setOffset(nextOffset); setHasMore(result.length === 30);
    } catch (reason) { setError(reason instanceof Error ? reason.message : 'Could not load groups'); }
    finally { setLoading(false); }
  }

  useEffect(() => {
    api.discover('', 0).then((result) => { setGroups(result); setHasMore(result.length === 30); })
      .catch((reason) => setError(reason instanceof Error ? reason.message : 'Could not load groups'))
      .finally(() => setLoading(false));
  }, []);

  async function open(group: Workspace) {
    if (!group.my_role) {
      setError(null);
      try { await api.joinPublic(group.id); }
      catch (reason) { setError(reason instanceof Error ? reason.message : 'Could not join group'); return; }
    }
    router.push({ pathname: '/group/[id]', params: { id: String(group.id) } });
  }

  return <Page>
    <Title>{t('discover')}</Title>
    <Body>Ilm AI · {t('groups')}</Body>
    <Field label={t('search')} value={input} onChangeText={setInput} returnKeyType="search" onSubmitEditing={() => { setSearch(input.trim()); void load(input.trim(), 0); }} />
    <Button title={t('searchAction')} onPress={() => { setSearch(input.trim()); void load(input.trim(), 0); }} secondary />
    <ErrorText message={error} />
    {groups.map((group) => <GroupCard key={group.id} group={group} action={group.my_role ? t('open') : t('join')} onPress={() => void open(group)} />)}
    {loading ? <Busy label={t('loading')} /> : groups.length === 0 ? <Body>{t('noGroups')}</Body> : hasMore ? <Button title={t('open')} onPress={() => void load(search, offset + 30)} secondary /> : null}
    {error ? <Button title={t('retry')} onPress={() => void load(search, 0)} secondary /> : null}
  </Page>;
}
