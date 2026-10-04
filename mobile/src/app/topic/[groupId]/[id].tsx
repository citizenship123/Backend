import { useEffect, useState } from 'react';
import { Redirect, useLocalSearchParams } from 'expo-router';
import { Text } from 'react-native';
import { api, type Post } from '@/lib/api';
import { Body, Button, Busy, Card, colors, ErrorText, Field, Page, Title } from '@/components/ui';
import { useApp, useCopy } from '@/lib/state';

export default function Topic() {
  const { groupId, id, title } = useLocalSearchParams<{ groupId: string; id: string; title?: string }>();
  const { session } = useApp();
  const t = useCopy();
  const group = Number(groupId);
  const topic = Number(id);
  const [posts, setPosts] = useState<Post[]>([]);
  const [body, setBody] = useState('');
  const [busy, setBusy] = useState(false);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);
  const [before, setBefore] = useState<number | undefined>();
  const [hasMore, setHasMore] = useState(false);

  async function load(older = false) {
    if (!Number.isInteger(group) || !Number.isInteger(topic) || group <= 0 || topic <= 0) return setError('Invalid discussion');
    setLoading(true); setError(null);
    try {
      const result = await api.posts(group, topic, older ? before : undefined);
      setPosts((current) => older ? [...current, ...result] : result);
      setBefore(result.at(-1)?.id); setHasMore(result.length === 20);
    } catch (reason) { setError(reason instanceof Error ? reason.message : 'Could not load discussion'); }
    finally { setLoading(false); }
  }
  useEffect(() => {
    if (!Number.isInteger(group) || !Number.isInteger(topic) || group <= 0 || topic <= 0) return;
    api.posts(group, topic).then((result) => {
      setPosts(result); setBefore(result.at(-1)?.id); setHasMore(result.length === 20);
    }).catch((reason) => setError(reason instanceof Error ? reason.message : 'Could not load discussion'))
      .finally(() => setLoading(false));
  }, [group, topic]);

  async function reply() {
    if (!body.trim()) return setError(t('required'));
    setBusy(true); setError(null);
    try { await api.post(group, body.trim(), topic); setBody(''); await load(); }
    catch (reason) { setError(reason instanceof Error ? reason.message : 'Could not send reply'); }
    finally { setBusy(false); }
  }

  if (!session) return <Redirect href="/login" />;
  return <Page>
    <Title>{title || t('topics')}</Title>
    <Body>#ilmai · AI</Body>
    <ErrorText message={error} />
    {posts.map((post) => <Card key={post.id}>
      <Text style={{ color: colors.purple, fontWeight: '700' }}>{post.author_name}</Text>
      <Text style={{ color: colors.ink, lineHeight: 23 }}>{post.body}</Text>
      <Text style={{ color: colors.muted, fontSize: 12 }}>{new Date(post.created_at).toLocaleString()}</Text>
    </Card>)}
    {loading ? <Busy label={t('loading')} /> : posts.length === 0 ? <Body>{t('noMessages')}</Body> : null}
    {hasMore && !loading ? <Button title={t('open')} onPress={() => void load(true)} secondary /> : null}
    <Card>
      <Field label={t('reply')} value={body} onChangeText={setBody} multiline maxLength={4000} />
      <Button title={busy ? t('loading') : t('send')} onPress={() => void reply()} disabled={busy} />
    </Card>
    <Button title={t('retry')} onPress={() => void load()} secondary />
  </Page>;
}
