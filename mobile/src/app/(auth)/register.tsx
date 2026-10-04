import { useState } from 'react';
import { KeyboardAvoidingView, Platform } from 'react-native';
import { Link } from 'expo-router';
import { api } from '@/lib/api';
import { Button, Card, ErrorText, Field, Page, Title, colors } from '@/components/ui';
import { useCopy } from '@/lib/state';

export default function Register() {
  const t = useCopy();
  const [name, setName] = useState('');
  const [email, setEmail] = useState('');
  const [password, setPassword] = useState('');
  const [error, setError] = useState<string | null>(null);
  const [busy, setBusy] = useState(false);

  async function submit() {
    if (!email.trim() || password.length < 8) return setError(t('required'));
    setBusy(true); setError(null);
    try { await api.register(email.trim(), password, name.trim()); }
    catch (reason) { setError(reason instanceof Error ? reason.message : 'Could not create account'); }
    finally { setBusy(false); }
  }

  return <KeyboardAvoidingView style={{ flex: 1 }} behavior={Platform.OS === 'ios' ? 'padding' : undefined}>
    <Page>
      <Title>{t('register')}</Title>
      <Card>
        <Field label={t('name')} value={name} onChangeText={setName} autoComplete="name" />
        <Field label={t('email')} value={email} onChangeText={setEmail} autoCapitalize="none" autoComplete="email" keyboardType="email-address" />
        <Field label={`${t('password')} (8+)`} value={password} onChangeText={setPassword} secureTextEntry autoComplete="new-password" />
        <ErrorText message={error} />
        <Button title={busy ? t('loading') : t('register')} onPress={submit} disabled={busy} />
        <Link href="/login" style={{ textAlign: 'center', color: colors.purple, padding: 10 }}>{t('login')}</Link>
      </Card>
    </Page>
  </KeyboardAvoidingView>;
}
