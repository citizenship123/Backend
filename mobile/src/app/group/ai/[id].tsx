import { useEffect, useRef, useState } from 'react';
import { Redirect, useLocalSearchParams } from 'expo-router';
import { Text, View } from 'react-native';
import { api, type AiExchange } from '@/lib/api';
import { Body, Button, Busy, Card, colors, ErrorText, Field, Page, Title } from '@/components/ui';
import { useApp, useCopy } from '@/lib/state';

// Ilm AI answers a few seconds after a question is posted, so the list is
// reloaded at these delays to pick the answer up without a manual refresh.
const AI_ANSWER_RELOAD_DELAYS_MS = [4000, 10000, 20000];
// The model is given a minute; past this the answer is not coming.
const ANSWER_WINDOW_MS = 120_000;
const PAGE_SIZE = 20;

/** Every question members asked Ilm AI in one group, with its answer. */
export default function GroupAi() {
  const { id } = useLocalSearchParams<{ id: string }>();
  const { session } = useApp();
  const t = useCopy();
  const groupId = Number(id);
  const valid = Number.isInteger(groupId) && groupId > 0;
  const [exchanges, setExchanges] = useState<AiExchange[]>([]);
  const [question, setQuestion] = useState('');
  const [hasMore, setHasMore] = useState(false);
  const [busy, setBusy] = useState(false);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);
  // When the list was last refreshed; "still replying" is judged against this
  // rather than the clock at render time, so rendering stays pure.
  const [checkedAt, setCheckedAt] = useState(0);
  // Set when the first load fails without a server message to show.
  const [firstLoadFailed, setFirstLoadFailed] = useState(false);
  const reloadTimers = useRef<ReturnType<typeof setTimeout>[]>([]);

  async function load() {
    if (!valid) return;
    try {
      const latest = await api.aiChat(groupId);
      setExchanges(latest); setHasMore(latest.length === PAGE_SIZE); setCheckedAt(Date.now()); setError(null);
    } catch (reason) { setError(reason instanceof Error ? reason.message : t('loadFailed')); }
    finally { setLoading(false); }
  }

  useEffect(() => {
    if (!valid) return;
    api.aiChat(groupId).then((latest) => {
      setExchanges(latest); setHasMore(latest.length === PAGE_SIZE); setCheckedAt(Date.now());
    }).catch((reason: unknown) => { if (reason instanceof Error) setError(reason.message); else setFirstLoadFailed(true); })
      .finally(() => setLoading(false));
  }, [groupId, valid]);
  useEffect(() => () => reloadTimers.current.forEach(clearTimeout), []);

  async function loadOlder() {
    const oldest = exchanges.at(-1)?.question.id;
    if (!oldest) return;
    setLoading(true);
    try {
      const older = await api.aiChat(groupId, oldest);
      setExchanges((current) => [...current, ...older]); setHasMore(older.length === PAGE_SIZE);
    } catch (reason) { setError(reason instanceof Error ? reason.message : t('loadFailed')); }
    finally { setLoading(false); }
  }

  async function ask() {
    const body = question.trim();
    if (!body) return setError(t('required'));
    setBusy(true); setError(null);
    try {
      const posted = await api.askAi(groupId, body);
      setQuestion('');
      setExchanges((current) => [{ question: posted, answer: null, topic_id: null, topic_name: null }, ...current]);
      setCheckedAt(Date.now());
      reloadTimers.current.forEach(clearTimeout);
      reloadTimers.current = AI_ANSWER_RELOAD_DELAYS_MS.map((delay) => setTimeout(() => void load(), delay));
    } catch (reason) { setError(reason instanceof Error ? reason.message : t('actionFailed')); }
    finally { setBusy(false); }
  }

  if (!session) return <Redirect href="/login" />;
  if (!valid) return <Page><ErrorText message={t('invalidGroup')} /></Page>;
  // The API returns newest first; a conversation reads oldest first.
  const oldestFirst = [...exchanges].reverse();
  return <Page>
    <Title>{t('aiPanel')}</Title>
    <Body>{t('aiPanelHint')}</Body>
    <ErrorText message={error ?? (firstLoadFailed ? t('loadFailed') : null)} />
    {hasMore && !loading ? <Button title={t('older')} onPress={() => void loadOlder()} secondary /> : null}
    {oldestFirst.map(({ question: asked, answer, topic_name }) => {
      const waiting = !answer && checkedAt - new Date(asked.created_at).getTime() < ANSWER_WINDOW_MS;
      return <Card key={asked.id}>
        <Text style={{ color: colors.purple, fontWeight: '700' }}>{asked.author_name}{topic_name ? ` · ${topic_name}` : ''}</Text>
        <Text style={{ color: colors.ink, lineHeight: 23 }}>{asked.body}</Text>
        <Text style={{ color: colors.muted, fontSize: 12 }}>{new Date(asked.created_at).toLocaleString()}</Text>
        <View style={{ borderLeftWidth: 3, borderLeftColor: answer?.kind === 'ai_error' ? colors.danger : colors.purple, paddingLeft: 10 }}>
          {answer
            ? <Text style={{ color: answer.kind === 'ai_error' ? colors.danger : colors.ink, lineHeight: 23 }}>{answer.kind === 'ai_error' ? t('aiFailed') : answer.body}</Text>
            : <Text style={{ color: colors.muted }}>{waiting ? t('aiReplying') : t('aiNoAnswer')}</Text>}
        </View>
      </Card>;
    })}
    {loading ? <Busy label={t('loading')} /> : exchanges.length === 0 ? <Body>{t('aiEmpty')}</Body> : null}
    <Card>
      <Field label={t('aiAsk')} value={question} onChangeText={setQuestion} multiline maxLength={4000} />
      <Button title={busy ? t('loading') : t('aiAskSend')} onPress={() => void ask()} disabled={busy} />
      <Text style={{ color: colors.muted, fontSize: 12 }}>{t('aiVisible')}</Text>
    </Card>
    <Button title={t('retry')} onPress={() => void load()} secondary />
  </Page>;
}
