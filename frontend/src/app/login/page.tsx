'use client';

import { useEffect, useRef, useState } from 'react';
import Link from 'next/link';
import { useRouter } from 'next/navigation';
import { ArrowRight, Check, Eye, EyeOff, Loader2, LockKeyhole, Mail } from 'lucide-react';
import { ThemeToggle } from '@/components/theme-toggle';
import { LanguageToggle } from '@/components/language-toggle';
import { useI18n } from '@/components/i18n-provider';
import { AppLogo } from '@/components/logo';
import { api } from '@/lib/api';

const GOOGLE_CLIENT_ID = process.env.NEXT_PUBLIC_GOOGLE_CLIENT_ID;

declare global {
  interface Window {
    google?: any;
  }
}

function BrandMark() {
  return <AppLogo size={40} />;
}

export default function LoginPage() {
  const router = useRouter();
  const { t } = useI18n();
  const [email, setEmail] = useState('');
  const [password, setPassword] = useState('');
  const [showPassword, setShowPassword] = useState(false);
  const [error, setError] = useState('');
  const [loading, setLoading] = useState(false);
  const [slow, setSlow] = useState(false);
  const googleButtonRef = useRef<HTMLDivElement>(null);

  useEffect(() => {
    if (!GOOGLE_CLIENT_ID) return;

    const initGoogle = () => {
      if (!window.google || !googleButtonRef.current) return;
      window.google.accounts.id.initialize({
        client_id: GOOGLE_CLIENT_ID,
        callback: async (response: { credential: string }) => {
          setError('');
          try {
            await api.loginWithGoogle(response.credential);
            router.push('/dashboard');
          } catch (err) {
            setError(err instanceof Error ? err.message : t('auth.googleFailed'));
          }
        },
      });
      window.google.accounts.id.renderButton(googleButtonRef.current, {
        theme: 'outline',
        size: 'large',
        width: 352,
        text: 'signin_with',
      });
    };

    if (window.google) {
      initGoogle();
      return;
    }
    const script = document.createElement('script');
    script.src = 'https://accounts.google.com/gsi/client';
    script.async = true;
    script.onload = initGoogle;
    document.head.appendChild(script);
  }, [router, t]);

  const handleSubmit = async (e: React.FormEvent) => {
    e.preventDefault();
    setError('');
    setSlow(false);
    setLoading(true);
    // The free-tier backend may be cold-starting; reassure after a few seconds.
    const slowTimer = setTimeout(() => setSlow(true), 4000);
    try {
      // The dashboard introduces the study loop on first login.
      await api.login(email, password);
      router.push('/dashboard');
    } catch (err) {
      setError(err instanceof Error ? err.message : t('auth.error'));
    } finally {
      clearTimeout(slowTimer);
      setLoading(false);
      setSlow(false);
    }
  };

  return (
    <main className="relative min-h-dvh overflow-hidden bg-transparent text-foreground">
      <div className="mx-auto grid min-h-dvh w-full max-w-[1400px] lg:grid-cols-2">
        {/* Left: brand story (desktop) */}
        <section className="auth-showcase relative m-4 hidden overflow-hidden rounded-3xl border border-white/10 p-12 shadow-2xl lg:flex lg:flex-col lg:justify-between">
          <Link href="/" className="flex items-center gap-2.5">
            <BrandMark />
            <span className="text-lg font-bold tracking-[-0.035em] text-white">
              Ilm <span className="text-violet-300">AI</span>
            </span>
          </Link>

          <div>
            <h1 className="max-w-md text-4xl font-semibold leading-tight tracking-tight">
              {t('auth.login.storyTitle')}
            </h1>
            <p className="mt-5 max-w-md text-base leading-7 text-white/70">
              {t('auth.login.storyCopy')}
            </p>
            <ul className="mt-8 space-y-3">
              {['auth.highlightGroups', 'auth.highlightReplies', 'auth.highlightSources'].map((key) => (
                <li key={key} className="flex items-start gap-3 text-sm text-white/90">
                  <span className="mt-0.5 flex h-5 w-5 shrink-0 items-center justify-center rounded-full bg-white/10 text-teal-300 ring-1 ring-white/10">
                    <Check className="h-3 w-3" />
                  </span>
                  {t(key)}
                </li>
              ))}
            </ul>
          </div>

          <p className="text-xs text-white/55">{t('auth.privacy')}</p>
        </section>

        {/* Right: sign-in form */}
        <section className="relative flex items-center justify-center p-4 sm:p-10">
          <div className="auth-form-card w-full max-w-md rounded-3xl p-6 sm:p-8">
            <div className="mb-8 flex items-center justify-between lg:justify-end">
              <Link href="/" className="flex items-center gap-2 lg:hidden">
                <BrandMark />
                <span className="text-lg font-bold tracking-[-0.035em]">
                  Ilm <span className="text-primary">AI</span>
                </span>
              </Link>
              <div className="flex items-center gap-1"><LanguageToggle /><ThemeToggle /></div>
            </div>

            <div className="mb-6">
              <h2 className="text-2xl font-semibold tracking-tight">{t('auth.login.title')}</h2>
              <p className="mt-2 text-sm text-muted-foreground">
                {t('auth.login.new')}{' '}
                <Link href="/register" className="font-semibold text-primary hover:opacity-80">
                  {t('auth.login.create')}
                </Link>
              </p>
            </div>

            <form onSubmit={handleSubmit} className="space-y-4">
              {error && (
                <div
                  role="alert"
                  className="flex items-start gap-2 rounded-lg border border-destructive/30 bg-destructive/10 p-3 text-sm text-destructive"
                >
                  {error}
                </div>
              )}

              <label className="block">
                <span className="mb-1.5 block text-sm font-medium">{t('auth.email')}</span>
                <span className="relative block">
                  <Mail className="pointer-events-none absolute left-3 top-1/2 h-4 w-4 -translate-y-1/2 text-muted-foreground" />
                  <input
                    type="email"
                    required
                    autoComplete="email"
                    value={email}
                    onChange={(e) => setEmail(e.target.value)}
                    className="h-11 w-full rounded-lg border bg-background pl-10 pr-3 text-sm outline-none transition focus:border-primary focus:ring-4 focus:ring-primary/10"
                    placeholder="you@example.com"
                  />
                </span>
              </label>

              <label className="block">
                <span className="mb-1.5 block text-sm font-medium">{t('auth.password')}</span>
                <span className="relative block">
                  <LockKeyhole className="pointer-events-none absolute left-3 top-1/2 h-4 w-4 -translate-y-1/2 text-muted-foreground" />
                  <input
                    type={showPassword ? 'text' : 'password'}
                    required
                    autoComplete="current-password"
                    value={password}
                    onChange={(e) => setPassword(e.target.value)}
                    className="h-11 w-full rounded-lg border bg-background pl-10 pr-10 text-sm outline-none transition focus:border-primary focus:ring-4 focus:ring-primary/10"
                    placeholder={t('auth.passwordPlaceholder')}
                  />
                  <button
                    type="button"
                    onClick={() => setShowPassword((v) => !v)}
                    aria-label={showPassword ? t('auth.hidePassword') : t('auth.showPassword')}
                    className="absolute right-2 top-1/2 flex h-7 w-7 -translate-y-1/2 items-center justify-center rounded-md text-muted-foreground transition hover:bg-muted hover:text-foreground"
                  >
                    {showPassword ? <EyeOff className="h-4 w-4" /> : <Eye className="h-4 w-4" />}
                  </button>
                </span>
              </label>

              <button
                type="submit"
                disabled={loading}
                className="inline-flex h-11 w-full items-center justify-center gap-2 rounded-lg bg-primary text-sm font-semibold text-primary-foreground shadow-sm transition hover:bg-primary/90 disabled:cursor-not-allowed disabled:opacity-60"
              >
                {loading ? <Loader2 className="h-4 w-4 animate-spin" /> : <ArrowRight className="h-4 w-4" />}
                {loading ? t('auth.login.submitting') : t('auth.login.submit')}
              </button>

              {slow && (
                <p className="text-center text-xs text-muted-foreground">
                  {t('auth.login.slow')}
                </p>
              )}
            </form>

            {GOOGLE_CLIENT_ID && (
              <>
                <div className="my-5 flex items-center gap-3">
                  <span className="h-px flex-1 bg-border" />
                  <span className="text-xs font-medium uppercase tracking-wide text-muted-foreground">{t('auth.or')}</span>
                  <span className="h-px flex-1 bg-border" />
                </div>
                <div ref={googleButtonRef} className="flex justify-center" />
              </>
            )}
          </div>
        </section>
      </div>
    </main>
  );
}
