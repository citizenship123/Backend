'use client';

import { useState, useEffect } from 'react';
import Link from 'next/link';
import { useRouter } from 'next/navigation';
import { ArrowRight, Check, Eye, EyeOff, Loader2, LockKeyhole, Mail, Target, UserRound } from 'lucide-react';
import { ThemeToggle } from '@/components/theme-toggle';
import { LanguageToggle } from '@/components/language-toggle';
import { useI18n } from '@/components/i18n-provider';
import { AppLogo } from '@/components/logo';
import { api } from '@/lib/api';
import { errorMessage } from '@/lib/utils';

function BrandMark() {
  return <AppLogo size={40} />;
}

export default function RegisterPage() {
  const router = useRouter();
  const { t } = useI18n();
  // Start waking the API now, so it is ready when the form is submitted.
  useEffect(() => api.wakeBackend(), []);

  const [formData, setFormData] = useState({
    email: '',
    password: '',
    confirmPassword: '',
    fullName: '',
    goal: '',
  });
  const [showPassword, setShowPassword] = useState(false);
  const [error, setError] = useState('');
  const [loading, setLoading] = useState(false);

  const handleChange = (e: React.ChangeEvent<HTMLInputElement>) => {
    setFormData({ ...formData, [e.target.name]: e.target.value });
  };

  const handleSubmit = async (e: React.FormEvent) => {
    e.preventDefault();
    setError('');

    if (formData.password !== formData.confirmPassword) {
      setError(t('auth.passwordMismatch'));
      return;
    }
    if (formData.password.length < 8) {
      setError(t('auth.passwordTooShort'));
      return;
    }

    setLoading(true);
    try {
      // api.register() updates the ApiClient's in-memory token.
      await api.register(formData.email, formData.password, formData.fullName);
      // Seed the first-run guide with what they want to learn (used to
      // personalise the dashboard and prefill the study-plan focus).
      const goal = formData.goal.trim();
      if (goal) localStorage.setItem('ilm_goal', goal);
      else localStorage.removeItem('ilm_goal');
      localStorage.removeItem('ilm_onboarding_dismissed');
      router.push('/dashboard');
    } catch (err) {
      setError(errorMessage(err, t('auth.error')));
    } finally {
      setLoading(false);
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
              Ilm <span className="text-cyan-300">AI</span>
            </span>
          </Link>

          <div>
            <h1 className="max-w-md text-4xl font-semibold leading-tight tracking-tight">
              {t('auth.register.storyTitle')}
            </h1>
            <p className="mt-5 max-w-md text-base leading-7 text-white/70">
              {t('auth.register.storyCopy')}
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

        {/* Right: sign-up form */}
        <section className="relative flex items-center justify-center p-4 sm:p-10">
          <div className="auth-form-card my-4 w-full max-w-md rounded-3xl p-6 sm:p-8">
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
              <h2 className="text-2xl font-semibold tracking-tight">{t('auth.register.title')}</h2>
              <p className="mt-2 text-sm text-muted-foreground">
                {t('auth.register.already')}{' '}
                <Link href="/login" className="font-semibold text-primary hover:opacity-80">
                  {t('auth.register.signIn')}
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
                <span className="mb-1.5 block text-sm font-medium">{t('auth.register.fullName')}</span>
                <span className="relative block">
                  <UserRound className="pointer-events-none absolute left-3 top-1/2 h-4 w-4 -translate-y-1/2 text-muted-foreground" />
                  <input
                    type="text"
                    name="fullName"
                    autoComplete="name"
                    value={formData.fullName}
                    onChange={handleChange}
                    className="h-11 w-full rounded-lg border bg-background pl-10 pr-3 text-sm outline-none transition focus:border-primary focus:ring-4 focus:ring-primary/10"
                    placeholder={t('auth.register.namePlaceholder')}
                  />
                </span>
              </label>

              <label className="block">
                <span className="mb-1.5 block text-sm font-medium">
                  {t('auth.register.goal')}{' '}
                  <span className="font-normal text-muted-foreground">{t('auth.optional')}</span>
                </span>
                <span className="relative block">
                  <Target className="pointer-events-none absolute left-3 top-1/2 h-4 w-4 -translate-y-1/2 text-muted-foreground" />
                  <input
                    type="text"
                    name="goal"
                    value={formData.goal}
                    onChange={handleChange}
                    className="h-11 w-full rounded-lg border bg-background pl-10 pr-3 text-sm outline-none transition focus:border-primary focus:ring-4 focus:ring-primary/10"
                    placeholder={t('auth.register.goalPlaceholder')}
                  />
                </span>
              </label>

              <label className="block">
                <span className="mb-1.5 block text-sm font-medium">{t('auth.email')}</span>
                <span className="relative block">
                  <Mail className="pointer-events-none absolute left-3 top-1/2 h-4 w-4 -translate-y-1/2 text-muted-foreground" />
                  <input
                    type="email"
                    name="email"
                    required
                    autoComplete="email"
                    value={formData.email}
                    onChange={handleChange}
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
                    name="password"
                    required
                    autoComplete="new-password"
                    value={formData.password}
                    onChange={handleChange}
                    className="h-11 w-full rounded-lg border bg-background pl-10 pr-10 text-sm outline-none transition focus:border-primary focus:ring-4 focus:ring-primary/10"
                    placeholder={t('auth.passwordMinimum')}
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

              <label className="block">
                <span className="mb-1.5 block text-sm font-medium">{t('auth.register.confirm')}</span>
                <span className="relative block">
                  <LockKeyhole className="pointer-events-none absolute left-3 top-1/2 h-4 w-4 -translate-y-1/2 text-muted-foreground" />
                  <input
                    type={showPassword ? 'text' : 'password'}
                    name="confirmPassword"
                    required
                    autoComplete="new-password"
                    value={formData.confirmPassword}
                    onChange={handleChange}
                    className="h-11 w-full rounded-lg border bg-background pl-10 pr-3 text-sm outline-none transition focus:border-primary focus:ring-4 focus:ring-primary/10"
                    placeholder={t('auth.register.repeat')}
                  />
                </span>
              </label>

              <button
                type="submit"
                disabled={loading}
                className="inline-flex h-11 w-full items-center justify-center gap-2 rounded-lg bg-primary text-sm font-semibold text-primary-foreground shadow-sm transition hover:bg-primary/90 disabled:cursor-not-allowed disabled:opacity-60"
              >
                {loading ? <Loader2 className="h-4 w-4 animate-spin" /> : <ArrowRight className="h-4 w-4" />}
                {t('auth.register.submit')}
              </button>
            </form>
          </div>
        </section>
      </div>
    </main>
  );
}
