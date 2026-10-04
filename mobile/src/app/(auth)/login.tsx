import { useState } from 'react';
import { Image, KeyboardAvoidingView, Platform, Text, View } from 'react-native';
import { Link } from 'expo-router';
import { api } from '@/lib/api';
import { Button, Card, ErrorText, Field, Page, Title, colors } from '@/components/ui';
import { useApp, useCopy } from '@/lib/state';

export default function Login() {
  const t = useCopy();
  const { storageError } = useApp();
  const [email, setEmail] = useState('');
  const [password, setPassword] = useState('');
  const [error, setError] = useState<string | null>(null);
  const [busy, setBusy] = useState(false);

  async function submit() {
    if (!email.trim() || !password) return setError(t('required'));
    setBusy(true); setError(null);
    try { await api.login(email.trim(), password); }
    catch (reason) { setError(reason instanceof Error ? reason.message : 'Could not sign in'); }
    finally { setBusy(false); }
  }

  return <KeyboardAvoidingView style={{ flex: 1 }} behavior={Platform.OS === 'ios' ? 'padding' : undefined}>
    <Page>
      <View style={{ alignItems: 'center', paddingVertical: 30, gap: 10 }}>
        <Image source={require('../../../assets/icon.png')} style={{ width: 96, height: 96, borderRadius: 24 }} />
        <Title>Ilm AI</Title>
        <Text style={{ color: colors.muted }}>{t('account')}</Text>
      </View>
      <Card>
        <Title>{t('login')}</Title>
        <Field label={t('email')} value={email} onChangeText={setEmail} autoCapitalize="none" autoComplete="email" keyboardType="email-address" />
        <Field label={t('password')} value={password} onChangeText={setPassword} secureTextEntry autoComplete="password" />
        <ErrorText message={error || storageError} />
        <Button title={busy ? t('loading') : t('login')} onPress={submit} disabled={busy} />
        <Link href="/register" style={{ textAlign: 'center', color: colors.purple, padding: 10 }}>{t('register')}</Link>
      </Card>
      <Text style={{ color: colors.muted, textAlign: 'center' }}>{t('slow')}</Text>
    </Page>
  </KeyboardAvoidingView>;
}
