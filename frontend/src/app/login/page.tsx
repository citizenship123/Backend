'use client';

import { useEffect, useRef, useState } from 'react';
import Link from 'next/link';
import { useRouter } from 'next/navigation';
import { ArrowRight, Eye, EyeOff, Loader2, LockKeyhole, Mail, ShieldCheck } from 'lucide-react';
import { ThemeToggle } from '@/components/theme-toggle';
import { LanguageToggle } from '@/components/language-toggle';
import { useI18n } from '@/components/i18n-provider';
import { AppLogo } from '@/components/logo';
import { api } from '@/lib/api';
import { errorMessage } from '@/lib/utils';

const GOOGLE_CLIENT_ID =
  process.env.NEXT_PUBLIC_GOOGLE_CLIENT_ID ||
  '755238738058-r4aa6o6oaq491f1gl8tpiuncp0kte7hg.apps.googleusercontent.com';

let googleInitialized = false;
let handleGoogleCredential: ((response: { credential: string }) => void) | null = null;

/** The part of Google Identity Services this page calls. */
interface GoogleIdentity {
  accounts: {
    id: {
      initialize(options: {
        client_id: string;
        callback: (response: { credential: string }) => void;
      }): void;
      renderButton(
        parent: HTMLElement,
        options: { theme: string; size: string; width: number; text: string }
      ): void;
    };
  };
}

declare global {
  interface Window {
    google?: GoogleIdentity;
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

    handleGoogleCredential = async (response) => {
      setError('');
      try {
        await api.loginWithGoogle(response.credential);
        router.push('/dashboard');
      } catch (err) {
        setError(errorMessage(err, t('auth.googleFailed')));
      }
    };

    const initGoogle = () => {
      if (!window.google || !googleButtonRef.current) return;
      if (!googleInitialized) {
        window.google.accounts.id.initialize({
          client_id: GOOGLE_CLIENT_ID,
          callback: (response: { credential: string }) => handleGoogleCredential?.(response),
        });
        googleInitialized = true;
      }
      googleButtonRef.current.replaceChildren();
      window.google.accounts.id.renderButton(googleButtonRef.current, {
        theme: 'outline',
        size: 'large',
        width: 352,
        text: 'signin_with',
      });
    };

    if (window.google) {
      initGoogle();
      return () => {
        handleGoogleCredential = null;
      };
    }
    const script = document.createElement('script');
    script.src = 'https://accounts.google.com/gsi/client';
    script.async = true;
    script.onload = initGoogle;
    document.head.appendChild(script);
    return () => {
      handleGoogleCredential = null;
      script.onload = null;
      if (!window.google) script.remove();
    };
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
      setError(errorMessage(err, t('auth.error')));
    } finally {
      clearTimeout(slowTimer);
      setLoading(false);
      setSlow(false);
    }
  };

  return (
    <main className="relative min-h-dvh overflow-hidden bg-[#f4f5fa] text-foreground dark:bg-[#090b16]">
      <div
        className="absolute inset-x-0 top-0 h-[58%] bg-[#17154a]"
        style={{
          backgroundImage:
            'radial-gradient(circle at 15% 15%, rgba(61, 213, 220, .24), transparent 28%), radial-gradient(circle at 85% 5%, rgba(154, 103, 255, .42), transparent 32%), linear-gradient(135deg, #11183d 0%, #272060 50%, #4c2bb0 100%)',
        }}
        aria-hidden="true"
      />
      <div className="absolute left-1/2 top-[16%] h-80 w-80 -translate-x-1/2 rounded-full border border-white/10" aria-hidden="true" />
      <div className="absolute left-1/2 top-[16%] h-56 w-56 -translate-x-1/2 rounded-full border border-white/10" aria-hidden="true" />

      <div className="relative z-10 mx-auto flex min-h-dvh w-full max-w-6xl flex-col px-5 py-5 sm:px-8 sm:py-7">
        <header className="flex items-center justify-between">
          <Link href="/" className="flex items-center gap-2.5 text-white">
            <BrandMark />
            <span className="text-lg font-bold tracking-[-0.035em]">
              Ilm <span className="text-violet-200">AI</span>
            </span>
          </Link>
          <div className="flex items-center gap-1.5 rounded-xl bg-white/95 p-1 shadow-lg shadow-black/10 dark:bg-card/95">
            <LanguageToggle />
            <ThemeToggle />
          </div>
        </header>

        <section className="flex flex-1 items-center justify-center py-8 sm:py-10">
          <div className="w-full max-w-[460px]">
            <div className="mb-7 text-center text-white sm:mb-8">
              <p className="text-sm font-medium text-violet-200">Ilm AI</p>
              <h1 className="mx-auto mt-2 max-w-lg text-3xl font-semibold leading-tight tracking-[-0.035em] sm:text-4xl">
                {t('auth.login.storyTitle')}
              </h1>
            </div>

            <div className="rounded-[28px] border border-white/70 bg-card p-6 shadow-[0_32px_80px_-28px_rgba(22,18,77,0.5)] dark:border-white/10 sm:p-9">
              <div className="mb-7">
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
                    className="h-12 w-full rounded-xl border bg-muted/45 pl-10 pr-3 text-sm outline-none transition focus:border-primary focus:bg-background focus:ring-4 focus:ring-primary/10"
                    placeholder="you@example.com"
                  />
                </span>
              </label>

              <label className="block">
                <span className="mb-1.5 flex items-center justify-between text-sm font-medium">
                  {t('auth.password')}
                  <Link href="/forgot-password" className="text-primary hover:underline">
                    {t('auth.forgotPassword')}
                  </Link>
                </span>
                <span className="relative block">
                  <LockKeyhole className="pointer-events-none absolute left-3 top-1/2 h-4 w-4 -translate-y-1/2 text-muted-foreground" />
                  <input
                    type={showPassword ? 'text' : 'password'}
                    required
                    autoComplete="current-password"
                    value={password}
                    onChange={(e) => setPassword(e.target.value)}
                    className="h-12 w-full rounded-xl border bg-muted/45 pl-10 pr-10 text-sm outline-none transition focus:border-primary focus:bg-background focus:ring-4 focus:ring-primary/10"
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
                className="inline-flex h-12 w-full items-center justify-center gap-2 rounded-xl bg-gradient-to-r from-[#6551ee] to-[#7c3aed] text-sm font-semibold text-white shadow-lg shadow-violet-500/20 transition hover:-translate-y-0.5 hover:shadow-xl hover:shadow-violet-500/25 disabled:cursor-not-allowed disabled:opacity-60 disabled:hover:translate-y-0"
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

              <div className="mt-7 flex items-center justify-center gap-2 border-t pt-5 text-xs text-muted-foreground">
                <ShieldCheck className="h-3.5 w-3.5 text-primary" />
                <Link href="/privacy" className="hover:underline">
                  {t('auth.privacy')}
                </Link>
              </div>
            </div>
          </div>
        </section>
      </div>
    </main>
  );
}
