import { useState } from 'react';
import { router } from 'expo-router';
import { Alert, Text, View } from 'react-native';
import { api, type Language } from '@/lib/api';
import { Button, Card, colors, ErrorText, Page, Title } from '@/components/ui';
import { useApp, useCopy } from '@/lib/state';

export default function Profile() {
  const { session, language, storageError, setLanguage } = useApp();
  const t = useCopy();
  const [error, setError] = useState<string | null>(null);
  const [busy, setBusy] = useState(false);
  async function logout() {
    setBusy(true); setError(null);
    try {
      const result = await api.logout();
      if (!result.serverRevoked) Alert.alert(t('logout'), t('logoutUnconfirmed'));
    }
    catch (reason) { setError(reason instanceof Error ? reason.message : 'Could not sign out'); }
    finally { setBusy(false); }
  }
  return <Page>
    <Title>{t('profile')}</Title>
    <Card>
      <Text style={{ fontSize: 20, fontWeight: '700', color: colors.ink }}>{session?.user.full_name || session?.user.email}</Text>
      <Text style={{ color: colors.muted }}>{session?.user.email}</Text>
    </Card>
    <Card>
      <Text style={{ color: colors.ink, fontWeight: '700' }}>Til · Language · Язык</Text>
      <View style={{ flexDirection: 'row', gap: 8 }}>
        {(['uz', 'en', 'ru'] as Language[]).map((code) => <View key={code} style={{ flex: 1 }}><Button title={code.toUpperCase()} onPress={() => setLanguage(code)} secondary={language !== code} /></View>)}
      </View>
    </Card>
    <Button title={t('study')} onPress={() => router.push('/study')} />
    <ErrorText message={error || storageError} />
    <Button title={t('logout')} onPress={() => void logout()} disabled={busy} secondary />
  </Page>;
}
