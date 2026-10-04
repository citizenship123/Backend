import { useEffect, useState } from 'react';
import { Pressable, Text } from 'react-native';
import { api, type Document } from '@/lib/api';
import { Body, Busy, Card, colors, ErrorText } from './ui';
import { useCopy } from '@/lib/state';

export function DocumentChoices({ selected, onChange }: { selected: number[]; onChange: (value: number[]) => void }) {
  const t = useCopy();
  const [documents, setDocuments] = useState<Document[]>([]);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);
  useEffect(() => {
    api.documents().then((items) => setDocuments(items.filter((item) => item.status === 'completed')))
      .catch((reason) => setError(reason instanceof Error ? reason.message : 'Could not load documents'))
      .finally(() => setLoading(false));
  }, []);
  if (loading) return <Busy label={t('loading')} />;
  return <>
    <ErrorText message={error} />
    {documents.length === 0 ? <Body>{t('noDocuments')}</Body> : documents.map((document) => {
      const checked = selected.includes(document.id);
      return <Pressable key={document.id} accessibilityRole="checkbox" accessibilityState={{ checked }} onPress={() => onChange(checked ? selected.filter((id) => id !== document.id) : [...selected, document.id])}>
        <Card><Text style={{ color: colors.ink, fontWeight: '600' }}>{checked ? '☑' : '□'} {document.title}</Text></Card>
      </Pressable>;
    })}
  </>;
}
