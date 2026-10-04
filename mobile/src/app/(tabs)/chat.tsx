import { useEffect, useState } from 'react';
import { KeyboardAvoidingView, Platform, Pressable, ScrollView, Text, View } from 'react-native';
import { api, type Conversation, type Message } from '@/lib/api';
import { parseCitations } from '@/lib/citations';
import { Body, Button, Busy, Card, colors, ErrorText, Field, Title } from '@/components/ui';
import { useApp, useCopy } from '@/lib/state';

export default function Chat() {
  const { language } = useApp();
  const t = useCopy();
  const [conversations, setConversations] = useState<Conversation[]>([]);
  const [conversationId, setConversationId] = useState<number | undefined>();
  const [messages, setMessages] = useState<Message[]>([]);
  const [query, setQuery] = useState('');
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState<string | null>(null);

  async function loadHistory() {
    try { setConversations(await api.conversations()); }
    catch (reason) { setError(reason instanceof Error ? reason.message : 'Could not load chats'); }
  }
  useEffect(() => {
    api.conversations().then(setConversations)
      .catch((reason) => setError(reason instanceof Error ? reason.message : 'Could not load chats'));
  }, []);

  async function open(id: number) {
    setError(null);
    try { setMessages((await api.conversation(id)).messages); setConversationId(id); }
    catch (reason) { setError(reason instanceof Error ? reason.message : 'Could not load chat'); }
  }

  async function send() {
    if (!query.trim()) return;
    setBusy(true); setError(null);
    try {
      const question = query.trim();
      const answer = await api.chat(question, language, conversationId);
      setMessages((current) => [...current, { role: 'user', content: question }, { role: 'assistant', content: answer.answer, citations: parseCitations(answer.citations) }]);
      setConversationId(answer.conversation_id); setQuery('');
      await loadHistory();
    } catch (reason) { setError(reason instanceof Error ? reason.message : 'Could not send message'); }
    finally { setBusy(false); }
  }

  return <KeyboardAvoidingView style={{ flex: 1 }} behavior={Platform.OS === 'ios' ? 'padding' : undefined}>
    <View style={{ flex: 1, backgroundColor: colors.pale }}>
      <View style={{ padding: 16, gap: 8, backgroundColor: colors.white }}>
        <Title>{t('chat')}</Title>
        <Button title={t('newChat')} onPress={() => { setConversationId(undefined); setMessages([]); setError(null); }} secondary />
        <ScrollView horizontal showsHorizontalScrollIndicator={false} contentContainerStyle={{ gap: 8 }} accessibilityLabel={t('history')}>
          {conversations.map((item) => <Pressable key={item.id} onPress={() => void open(item.id)} style={{ backgroundColor: conversationId === item.id ? '#EDEAFE' : colors.pale, borderRadius: 10, padding: 10, maxWidth: 170 }}>
            <Text numberOfLines={1} style={{ color: colors.ink }}>{item.title || t('chat')}</Text>
          </Pressable>)}
        </ScrollView>
      </View>
      <ScrollView style={{ flex: 1 }} contentContainerStyle={{ padding: 16, gap: 12 }} keyboardShouldPersistTaps="handled">
        {messages.length === 0 ? <Body>{t('noMessages')}</Body> : messages.map((message, index) => <Card key={`${index}-${message.role}`}>
          <Text style={{ color: message.role === 'assistant' ? colors.purple : colors.ink, fontWeight: '700' }}>{message.role === 'assistant' ? 'Ilm AI' : t('profile')}</Text>
          <Text style={{ color: colors.ink, lineHeight: 23 }}>{message.content}</Text>
          {message.citations?.length ? <View style={{ gap: 3 }}><Text style={{ color: colors.muted, fontWeight: '700' }}>{t('sources')}</Text>
            {message.citations.map((citation, sourceIndex) => <Text key={sourceIndex} style={{ color: colors.purple }}>[{sourceIndex + 1}] {citation.document_title}{citation.page_number ? ` · p.${citation.page_number}` : ''}</Text>)}
          </View> : null}
        </Card>)}
        {busy ? <Busy label={t('loading')} /> : null}
      </ScrollView>
      <View style={{ padding: 12, gap: 8, backgroundColor: colors.white }}>
        <ErrorText message={error} />
        <Field label={t('ask')} value={query} onChangeText={setQuery} multiline maxLength={4000} />
        <Button title={t('send')} onPress={() => void send()} disabled={busy || !query.trim()} />
      </View>
    </View>
  </KeyboardAvoidingView>;
}
