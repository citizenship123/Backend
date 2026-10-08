'use client';

import { useEffect } from 'react';
import Link from 'next/link';
import { useRouter } from 'next/navigation';
import { ArrowRight, GraduationCap, Sparkles, Users } from 'lucide-react';
import { HeroVisual } from '@/components/hero-visual';
import { useI18n } from '@/components/i18n-provider';
import { LanguageToggle } from '@/components/language-toggle';
import { AppLogo } from '@/components/logo';
import { ThemeToggle } from '@/components/theme-toggle';
import { api } from '@/lib/api';

const FEATURES = [
  { id: 'groups', Icon: Users },
  { id: 'ai', Icon: Sparkles },
  { id: 'study', Icon: GraduationCap },
] as const;

/** Public front page: what Ilm AI is, with the way in. */
export default function LandingPage() {
  const router = useRouter();
  const { t } = useI18n();

  useEffect(() => {
    // Someone already signed in on this tab goes straight to their dashboard.
    if (api.getToken()) {
      router.replace('/dashboard');
      return;
    }
    api.wakeBackend();
  }, [router]);

  return (
    <main className="min-h-dvh bg-background text-foreground">
      <div className="mx-auto flex w-full max-w-6xl flex-col px-5 py-5 sm:px-8 sm:py-7">
        <header className="flex items-center justify-between gap-3">
          <Link href="/" className="flex items-center gap-2.5">
            <AppLogo size={40} />
            <span className="text-lg font-bold tracking-[-0.035em]">
              Ilm <span className="text-primary">AI</span>
            </span>
          </Link>
          <div className="flex items-center gap-2">
            <LanguageToggle />
            <ThemeToggle />
            <Link
              href="/login"
              className="inline-flex h-9 items-center rounded-md border border-border bg-background px-3 text-sm font-semibold transition hover:bg-accent"
            >
              {t('auth.login.submit')}
            </Link>
          </div>
        </header>

        <section className="grid items-center gap-8 py-10 lg:grid-cols-[minmax(0,1fr)_600px] lg:py-16">
          <div>
            <h1 className="text-4xl font-semibold leading-tight tracking-[-0.035em] sm:text-5xl">
              {t('auth.register.storyTitle')}
            </h1>
            <p className="mt-5 max-w-xl text-base leading-relaxed text-muted-foreground sm:text-lg">
              {t('auth.register.storyCopy')}
            </p>
            <div className="mt-8 flex flex-wrap gap-3">
              <Link
                href="/register"
                className="inline-flex h-12 items-center gap-2 rounded-xl bg-primary px-6 text-sm font-semibold text-primary-foreground shadow-sm transition hover:bg-primary/90"
              >
                {t('auth.register.submit')}
                <ArrowRight className="h-4 w-4" aria-hidden="true" />
              </Link>
              <Link
                href="/login"
                className="inline-flex h-12 items-center rounded-xl border border-border bg-card px-6 text-sm font-semibold transition hover:bg-accent"
              >
                {t('auth.login.submit')}
              </Link>
            </div>
          </div>
          <div className="hidden lg:block">
            <HeroVisual />
          </div>
        </section>

        <section className="pb-12" aria-labelledby="features-heading">
          <h2 id="features-heading" className="text-2xl font-semibold tracking-tight">
            {t('landing.featuresTitle')}
          </h2>
          <div className="mt-6 grid gap-4 md:grid-cols-3">
            {FEATURES.map(({ id, Icon }) => (
              <article key={id} className="rounded-2xl border bg-card p-6 shadow-sm">
                <span className="flex h-11 w-11 items-center justify-center rounded-xl bg-primary/10 text-primary">
                  <Icon className="h-5 w-5" aria-hidden="true" />
                </span>
                <h3 className="mt-4 text-lg font-semibold">{t(`landing.feature.${id}.title`)}</h3>
                <p className="mt-2 text-sm leading-relaxed text-muted-foreground">
                  {t(`landing.feature.${id}.copy`)}
                </p>
              </article>
            ))}
          </div>
        </section>

        <footer className="border-t py-6 text-center text-xs text-muted-foreground">
          <Link href="/privacy" className="hover:underline">
            {t('auth.privacy')}
          </Link>
        </footer>
      </div>
    </main>
  );
}
