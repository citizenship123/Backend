'use client';

import { useState } from 'react';
import Link from 'next/link';
import { Loader2 } from 'lucide-react';
import { AppLogo } from '@/components/logo';
import { LanguageToggle } from '@/components/language-toggle';
import { ThemeToggle } from '@/components/theme-toggle';
import { useI18n } from '@/components/i18n-provider';
import { api } from '@/lib/api';
import { errorMessage } from '@/lib/utils';

export default function ForgotPasswordPage() {
  const { t } = useI18n();
  const [email, setEmail] = useState('');
  const [loading, setLoading] = useState(false);
  const [sent, setSent] = useState(false);
  const [error, setError] = useState('');

  const submit = async (event: React.FormEvent) => {
    event.preventDefault();
    setLoading(true);
    setError('');
    try {
      await api.requestPasswordReset(email);
      setSent(true);
    } catch (err) {
      const message = errorMessage(err, t('auth.error'));
      setError(
        message === 'Password reset email is not configured.' ? t('auth.reset.unavailable') : message
      );
    } finally {
      setLoading(false);
    }
  };

  return (
    <main className="min-h-dvh bg-background px-4 py-6 text-foreground">
      <header className="mx-auto flex max-w-5xl items-center justify-between">
        <Link href="/" aria-label="Ilm AI"><AppLogo size={40} /></Link>
        <div className="flex items-center gap-1"><LanguageToggle /><ThemeToggle /></div>
      </header>
      <section className="mx-auto mt-16 max-w-md rounded-2xl border bg-card p-6 shadow-sm sm:p-8">
        <h1 className="text-2xl font-semibold">{t('auth.reset.requestTitle')}</h1>
        <p className="mt-2 text-sm text-muted-foreground">{t('auth.reset.requestHint')}</p>
        {sent ? (
          <p role="status" className="mt-6 rounded-lg bg-primary/10 p-4 text-sm">
            {t('auth.reset.sent')}
          </p>
        ) : (
          <form onSubmit={submit} className="mt-6 space-y-4">
            <label className="block text-sm font-medium" htmlFor="reset-email">{t('auth.email')}</label>
            <input
              id="reset-email"
              type="email"
              required
              autoComplete="email"
              value={email}
              onChange={(event) => setEmail(event.target.value)}
              className="h-11 w-full rounded-lg border bg-background px-3 text-sm outline-none focus:border-primary"
              placeholder="you@example.com"
            />
            {error && <p role="alert" className="text-sm text-destructive">{error}</p>}
            <button type="submit" disabled={loading} className="flex h-11 w-full items-center justify-center gap-2 rounded-lg bg-primary px-4 text-sm font-semibold text-primary-foreground disabled:opacity-60">
              {loading && <Loader2 className="h-4 w-4 animate-spin" aria-hidden="true" />}
              {t('auth.reset.sendLink')}
            </button>
          </form>
        )}
        <Link href="/login" className="mt-6 inline-block text-sm font-medium text-primary hover:underline">
          {t('auth.reset.back')}
        </Link>
      </section>
    </main>
  );
}
