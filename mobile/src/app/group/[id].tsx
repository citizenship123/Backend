import { useEffect, useState } from 'react';
import { Redirect, router, useLocalSearchParams } from 'expo-router';
import { Alert, Pressable, Text, View } from 'react-native';
import { api, type Document, type Post, type Workspace } from '@/lib/api';
import { Body, Button, Busy, Card, colors, ErrorText, Field, Page, Title } from '@/components/ui';
import { pickStudyFile } from '@/lib/pick-file';
import { useApp, useCopy } from '@/lib/state';

export default function GroupDetail() {
  const { id } = useLocalSearchParams<{ id: string }>();
  const { session } = useApp();
  const t = useCopy();
  const groupId = Number(id);
  const [group, setGroup] = useState<Workspace | null>(null);
  const [topics, setTopics] = useState<Post[]>([]);
  const [documents, setDocuments] = useState<Document[]>([]);
  const [body, setBody] = useState('');
  const [before, setBefore] = useState<number | undefined>();
  const [hasMore, setHasMore] = useState(false);
  const [busy, setBusy] = useState(false);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);
  const [name, setName] = useState('');
  const [subject, setSubject] = useState('');
  const [description, setDescription] = useState('');
  const [saved, setSaved] = useState(false);
  const canManage = group?.my_role === 'owner' || group?.my_role === 'admin';

  // Fill the settings form from the group, and again after it is saved.
  function showGroup(detail: Workspace) {
    setGroup(detail); setName(detail.name); setSubject(detail.subject ?? ''); setDescription(detail.description ?? '');
  }

  async function load(older = false) {
    if (!Number.isInteger(groupId) || groupId <= 0) return setError('Invalid group');
    setLoading(true); setError(null);
    try {
      const [detail, posts, docs] = await Promise.all([
        api.group(groupId), api.posts(groupId, undefined, older ? before : undefined), api.groupDocuments(groupId),
      ]);
      showGroup(detail); setDocuments(docs);
      setTopics((current) => older ? [...current, ...posts] : posts);
      setBefore(posts.at(-1)?.id); setHasMore(posts.length === 20);
    } catch (reason) { setError(reason instanceof Error ? reason.message : 'Could not load group'); }
    finally { setLoading(false); }
  }
  useEffect(() => {
    if (!Number.isInteger(groupId) || groupId <= 0) return;
    Promise.all([api.group(groupId), api.posts(groupId), api.groupDocuments(groupId)])
      .then(([detail, posts, docs]) => {
        showGroup(detail); setTopics(posts); setDocuments(docs);
        setBefore(posts.at(-1)?.id); setHasMore(posts.length === 20);
      })
      .catch((reason) => setError(reason instanceof Error ? reason.message : 'Could not load group'))
      .finally(() => setLoading(false));
  }, [groupId]);

  async function createTopic() {
    if (!body.trim()) return setError(t('required'));
    setBusy(true); setError(null);
    try { await api.post(groupId, body.trim()); setBody(''); await load(); }
    catch (reason) { setError(reason instanceof Error ? reason.message : 'Could not post topic'); }
    finally { setBusy(false); }
  }

  // Upload from this device straight into the group's shared documents.
  async function uploadFile() {
    setError(null);
    try {
      const picked = await pickStudyFile();
      if (picked.status === 'canceled') return;
      if (picked.status === 'unsupported') return setError(t('fileTypes'));
      setBusy(true);
      await api.uploadToGroup(groupId, picked.asset);
      setDocuments(await api.groupDocuments(groupId));
    } catch (reason) { setError(reason instanceof Error ? reason.message : t('actionFailed')); }
    finally { setBusy(false); }
  }

  async function saveSettings() {
    if (!name.trim()) return setError(t('required'));
    setBusy(true); setError(null); setSaved(false);
    try {
      await api.updateGroup(groupId, { name: name.trim(), subject: subject.trim(), description: description.trim() });
      // The update response has no member list; reload the group as the screen shows it.
      showGroup(await api.group(groupId)); setSaved(true);
    } catch (reason) { setError(reason instanceof Error ? reason.message : t('actionFailed')); }
    finally { setBusy(false); }
  }

  function leave() {
    Alert.alert(t('leave'), t('leaveConfirm'), [
      { text: t('cancel'), style: 'cancel' },
      { text: t('leave'), style: 'destructive', onPress: () => {
        setBusy(true); setError(null);
        api.leaveGroup(groupId).then(() => router.back())
          .catch((reason: unknown) => setError(reason instanceof Error ? reason.message : t('actionFailed')))
          .finally(() => setBusy(false));
      } },
    ]);
  }

  if (!session) return <Redirect href="/login" />;
  return <Page>
    <Title>{group?.name || t('groups')}</Title>
    {group?.subject ? <Body>{group.subject}</Body> : null}
    {group?.description ? <Body>{group.description}</Body> : null}
    {group?.join_code ? <Card><Text style={{ color: colors.ink, fontWeight: '700' }}>{t('joinCode')}: {group.join_code}</Text></Card> : null}
    <ErrorText message={error} />
    <Button title={t('aiPanel')} onPress={() => router.push({ pathname: '/group/ai/[id]', params: { id: String(groupId) } })} />
    {canManage ? <Card>
      <Field label={t('newTopic')} value={body} onChangeText={setBody} multiline maxLength={4000} />
      <Button title={busy ? t('loading') : t('send')} onPress={() => void createTopic()} disabled={busy} />
    </Card> : null}
    <Text style={{ color: colors.ink, fontSize: 19, fontWeight: '700', marginTop: 8 }}>{t('topics')}</Text>
    {topics.map((post) => <Pressable key={post.id} onPress={() => router.push({ pathname: '/topic/[groupId]/[id]', params: { groupId: String(groupId), id: String(post.id), title: post.body.slice(0, 120) } })}>
      <Card>
        <Text style={{ color: colors.ink, fontWeight: '700', fontSize: 16 }} numberOfLines={3}>{post.body}</Text>
        <Text style={{ color: colors.muted }}>{post.author_name} · {new Date(post.created_at).toLocaleDateString()}</Text>
      </Card>
    </Pressable>)}
    {loading ? <Busy label={t('loading')} /> : topics.length === 0 ? <Body>{t('noTopics')}</Body> : null}
    {hasMore && !loading ? <Button title={t('open')} onPress={() => void load(true)} secondary /> : null}
    <View style={{ gap: 8, marginTop: 12 }}>
      <Text style={{ color: colors.ink, fontSize: 19, fontWeight: '700' }}>{t('library')}</Text>
      {documents.map((doc) => <Card key={doc.id}><Text style={{ color: colors.ink }}>{doc.title || doc.original_filename}</Text></Card>)}
      {documents.length === 0 && !loading ? <Body>{t('noDocuments')}</Body> : null}
      {group?.my_role ? <Button title={busy ? t('loading') : t('uploadFile')} onPress={() => void uploadFile()} disabled={busy} secondary /> : null}
    </View>
    {canManage ? <Card>
      <Text style={{ color: colors.ink, fontSize: 19, fontWeight: '700' }}>{t('settings')}</Text>
      <Field label={t('groupName')} value={name} onChangeText={(value) => { setName(value); setSaved(false); }} maxLength={120} />
      <Field label={t('subject')} value={subject} onChangeText={(value) => { setSubject(value); setSaved(false); }} maxLength={120} />
      <Field label={t('description')} value={description} onChangeText={(value) => { setDescription(value); setSaved(false); }} multiline maxLength={2000} />
      <Button title={busy ? t('loading') : t('save')} onPress={() => void saveSettings()} disabled={busy} />
      {saved ? <Text style={{ color: colors.purple }}>{t('saved')}</Text> : null}
    </Card> : null}
    {group?.my_role && group.my_role !== 'owner' ? <Button title={t('leave')} onPress={leave} disabled={busy} secondary /> : null}
    <Button title={t('retry')} onPress={() => void load()} secondary />
  </Page>;
}
