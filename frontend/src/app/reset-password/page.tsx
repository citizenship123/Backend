'use client';

import { Suspense, useState } from 'react';
import Link from 'next/link';
import { useSearchParams } from 'next/navigation';
import { Loader2 } from 'lucide-react';
import { AppLogo } from '@/components/logo';
import { LanguageToggle } from '@/components/language-toggle';
import { ThemeToggle } from '@/components/theme-toggle';
import { useI18n } from '@/components/i18n-provider';
import { api } from '@/lib/api';

function ResetPasswordForm() {
  const { t } = useI18n();
  const token = useSearchParams().get('token') || '';
  const [password, setPassword] = useState('');
  const [confirm, setConfirm] = useState('');
  const [loading, setLoading] = useState(false);
  const [done, setDone] = useState(false);
  const [error, setError] = useState('');

  const submit = async (event: React.FormEvent) => {
    event.preventDefault();
    if (password !== confirm) {
      setError(t('auth.passwordMismatch'));
      return;
    }
    setLoading(true);
    setError('');
    try {
      await api.confirmPasswordReset(token, password);
      api.setToken(null);
      api.setRefreshToken(null);
      setDone(true);
    } catch (err) {
      setError(err instanceof Error ? err.message : t('auth.error'));
    } finally {
      setLoading(false);
    }
  };

  return (
    <section className="mx-auto mt-16 max-w-md rounded-2xl border bg-card p-6 shadow-sm sm:p-8">
      <h1 className="text-2xl font-semibold">{t('auth.reset.newTitle')}</h1>
      {done ? (
        <p role="status" className="mt-6 rounded-lg bg-primary/10 p-4 text-sm">{t('auth.reset.done')}</p>
      ) : !token ? (
        <p role="alert" className="mt-6 text-sm text-destructive">{t('auth.reset.invalidLink')}</p>
      ) : (
        <form onSubmit={submit} className="mt-6 space-y-4">
          <label className="block text-sm font-medium" htmlFor="new-password">{t('auth.reset.newPassword')}</label>
          <input
            id="new-password"
            type="password"
            required
            minLength={8}
            maxLength={100}
            autoComplete="new-password"
            value={password}
            onChange={(event) => setPassword(event.target.value)}
            className="h-11 w-full rounded-lg border bg-background px-3 text-sm outline-none focus:border-primary"
          />
          <label className="block text-sm font-medium" htmlFor="confirm-password">{t('auth.register.confirm')}</label>
          <input
            id="confirm-password"
            type="password"
            required
            minLength={8}
            maxLength={100}
            autoComplete="new-password"
            value={confirm}
            onChange={(event) => setConfirm(event.target.value)}
            className="h-11 w-full rounded-lg border bg-background px-3 text-sm outline-none focus:border-primary"
          />
          {error && <p role="alert" className="text-sm text-destructive">{error}</p>}
          <button type="submit" disabled={loading} className="flex h-11 w-full items-center justify-center gap-2 rounded-lg bg-primary px-4 text-sm font-semibold text-primary-foreground disabled:opacity-60">
            {loading && <Loader2 className="h-4 w-4 animate-spin" aria-hidden="true" />}
            {t('auth.reset.savePassword')}
          </button>
        </form>
      )}
      <Link href="/login" className="mt-6 inline-block text-sm font-medium text-primary hover:underline">
        {t('auth.reset.back')}
      </Link>
    </section>
  );
}

export default function ResetPasswordPage() {
  return (
    <main className="min-h-dvh bg-background px-4 py-6 text-foreground">
      <header className="mx-auto flex max-w-5xl items-center justify-between">
        <Link href="/" aria-label="Ilm AI"><AppLogo size={40} /></Link>
        <div className="flex items-center gap-1"><LanguageToggle /><ThemeToggle /></div>
      </header>
      <Suspense fallback={null}><ResetPasswordForm /></Suspense>
    </main>
  );
}
