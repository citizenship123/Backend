import { useEffect, useRef, useState } from 'react';
import { Redirect, useLocalSearchParams } from 'expo-router';
import { Pressable, Text, View } from 'react-native';
import { api, type Post } from '@/lib/api';
import { Body, Button, Busy, Card, colors, ErrorText, Field, Page, Title } from '@/components/ui';
import { pickStudyFile } from '@/lib/pick-file';
import { useApp, useCopy } from '@/lib/state';

// Ilm AI answers a few seconds after the question is posted, so the list is
// reloaded at these delays to pick the answer up without a manual refresh.
const AI_ANSWER_RELOAD_DELAYS_MS = [4000, 10000, 20000];
const ILMAI_MENTION = /(^|[^\w#])#ilmai\b/i;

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
  const [replyingTo, setReplyingTo] = useState<Post | null>(null);
  const reloadTimers = useRef<ReturnType<typeof setTimeout>[]>([]);

  useEffect(() => () => reloadTimers.current.forEach(clearTimeout), []);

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
    try {
      const sent = body.trim();
      await api.post(group, sent, topic, replyingTo?.id); setBody(''); setReplyingTo(null); await load();
      if (ILMAI_MENTION.test(sent)) {
        reloadTimers.current.forEach(clearTimeout);
        reloadTimers.current = AI_ANSWER_RELOAD_DELAYS_MS.map((delay) => setTimeout(() => void load(), delay));
      }
    }
    catch (reason) { setError(reason instanceof Error ? reason.message : 'Could not send reply'); }
    finally { setBusy(false); }
  }

  // Post a file into this mini-group; whatever is typed goes along as its message.
  async function attach() {
    setError(null);
    try {
      const picked = await pickStudyFile();
      if (picked.status === 'canceled') return;
      if (picked.status === 'unsupported') return setError(t('fileTypes'));
      setBusy(true);
      await api.postFile(group, topic, picked.asset, body.trim() || undefined, replyingTo?.id);
      setBody(''); setReplyingTo(null); await load();
    } catch (reason) { setError(reason instanceof Error ? reason.message : t('actionFailed')); }
    finally { setBusy(false); }
  }

  if (!session) return <Redirect href="/login" />;
  return <Page>
    <Title>{title || t('topics')}</Title>
    <Body>{t('aiHint')}</Body>
    <ErrorText message={error} />
    {posts.map((post) => {
      const fromAi = post.kind === 'ai' || post.kind === 'ai_error';
      return <Card key={post.id}>
        <Text style={{ color: colors.purple, fontWeight: '700' }}>{post.author_name}</Text>
        {post.reply_to_id && post.reply_to_author ? <View style={{ borderLeftWidth: 3, borderLeftColor: colors.purple, paddingLeft: 10 }}>
          <Text style={{ color: colors.muted, fontSize: 13 }} numberOfLines={2}>{t('aiReplyingTo')} {post.reply_to_author}{post.reply_to_excerpt ? ` · ${post.reply_to_excerpt}` : ''}</Text>
        </View> : null}
        <Text style={{ color: post.kind === 'ai_error' ? colors.danger : colors.ink, lineHeight: 23 }}>{post.kind === 'ai_error' ? t('aiFailed') : post.body}</Text>
        {post.attachment ? <Text style={{ color: colors.purple, fontWeight: '600' }}>{t('attachment')}: {post.attachment.original_filename}</Text> : null}
        <View style={{ flexDirection: 'row', alignItems: 'center', justifyContent: 'space-between' }}>
          <Text style={{ color: colors.muted, fontSize: 12 }}>{new Date(post.created_at).toLocaleString()}</Text>
          {post.kind !== 'ai_error' ? <Pressable accessibilityRole="button" accessibilityLabel={`${t('replyTo')}: ${post.author_name}`} hitSlop={10} onPress={() => setReplyingTo(post)}>
            <Text style={{ color: colors.purple, fontWeight: '600', fontSize: 13 }}>{t('replyTo')}</Text>
          </Pressable> : null}
        </View>
      </Card>;
    })}
    {loading ? <Busy label={t('loading')} /> : posts.length === 0 ? <Body>{t('noMessages')}</Body> : null}
    {hasMore && !loading ? <Button title={t('open')} onPress={() => void load(true)} secondary /> : null}
    <Card>
      {replyingTo ? <View style={{ flexDirection: 'row', alignItems: 'center', gap: 10, borderLeftWidth: 3, borderLeftColor: colors.purple, paddingLeft: 10 }}>
        <Text style={{ flex: 1, color: colors.muted, fontSize: 13 }} numberOfLines={2}>{t('aiReplyingTo')} {replyingTo.author_name} · {replyingTo.body}</Text>
        <Pressable accessibilityRole="button" accessibilityLabel={t('cancel')} hitSlop={10} onPress={() => setReplyingTo(null)}>
          <Text style={{ color: colors.muted, fontWeight: '700' }}>✕</Text>
        </Pressable>
      </View> : null}
      <Field label={t('reply')} value={body} onChangeText={setBody} multiline maxLength={4000} />
      <Button title={busy ? t('loading') : t('send')} onPress={() => void reply()} disabled={busy} />
      <Button title={t('attachFile')} onPress={() => void attach()} disabled={busy} secondary />
    </Card>
    <Button title={t('retry')} onPress={() => void load()} secondary />
  </Page>;
}
