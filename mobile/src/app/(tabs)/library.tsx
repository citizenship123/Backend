import { useEffect, useState } from 'react';
import * as DocumentPicker from 'expo-document-picker';
import { Text } from 'react-native';
import { api, type Document } from '@/lib/api';
import { Body, Button, Busy, Card, colors, ErrorText, Page, Title } from '@/components/ui';
import { useCopy } from '@/lib/state';

export default function Library() {
  const t = useCopy();
  const [documents, setDocuments] = useState<Document[]>([]);
  const [offset, setOffset] = useState(0);
  const [hasMore, setHasMore] = useState(false);
  const [busy, setBusy] = useState(false);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);

  async function load(nextOffset = 0) {
    setLoading(true); setError(null);
    try {
      const result = await api.documents(nextOffset);
      setDocuments((current) => nextOffset ? [...current, ...result] : result);
      setOffset(nextOffset); setHasMore(result.length === 30);
    } catch (reason) { setError(reason instanceof Error ? reason.message : 'Could not load documents'); }
    finally { setLoading(false); }
  }
  useEffect(() => {
    api.documents().then((result) => { setDocuments(result); setHasMore(result.length === 30); })
      .catch((reason) => setError(reason instanceof Error ? reason.message : 'Could not load documents'))
      .finally(() => setLoading(false));
  }, []);

  // Uploads are processed on the server after they return. Refresh the first
  // page quietly until nothing is pending, so the status settles on its own.
  const processing = documents.some((d) => d.status === 'pending' || d.status === 'processing');
  useEffect(() => {
    if (!processing || offset !== 0) return;
    const timer = setInterval(() => {
      api.documents(0).then((result) => { setDocuments(result); setHasMore(result.length === 30); })
        .catch(() => undefined); // transient; the next tick retries
    }, 4000);
    return () => clearInterval(timer);
  }, [processing, offset]);

  async function upload() {
    setError(null);
    try {
      const result = await DocumentPicker.getDocumentAsync({ copyToCacheDirectory: true, type: '*/*' });
      if (result.canceled || !result.assets[0]) return;
      setBusy(true);
      await api.upload(result.assets[0]);
      await load();
    } catch (reason) { setError(reason instanceof Error ? reason.message : 'Could not upload document'); }
    finally { setBusy(false); }
  }

  return <Page>
    <Title>{t('library')}</Title>
    <Button title={busy ? t('loading') : t('upload')} onPress={() => void upload()} disabled={busy} />
    <ErrorText message={error} />
    {documents.map((document) => <Card key={document.id}>
      <Text style={{ color: colors.ink, fontSize: 17, fontWeight: '700' }}>{document.title || document.original_filename}</Text>
      <Text style={{ color: colors.muted }}>{document.topic || document.workspace_name || document.original_filename}</Text>
      <Text style={{ color: document.status === 'failed' ? colors.danger : colors.purple }}>{document.status}</Text>
    </Card>)}
    {loading ? <Busy label={t('loading')} /> : documents.length === 0 ? <Body>{t('noDocuments')}</Body> : null}
    {hasMore && !loading ? <Button title={t('open')} onPress={() => void load(offset + 30)} secondary /> : null}
    <Button title={t('retry')} onPress={() => void load()} secondary />
  </Page>;
}
