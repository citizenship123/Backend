'use client';

import { useState } from 'react';
import Link from 'next/link';
import { useRouter } from 'next/navigation';
import { ArrowRight, Check, Eye, EyeOff, Loader2, LockKeyhole, Mail, Target, UserRound } from 'lucide-react';
import { ThemeToggle } from '@/components/theme-toggle';
import { AppLogo, AnimatedLogo } from '@/components/logo';
import { api } from '@/lib/api';

const HIGHLIGHTS = [
  'Study groups for courses, projects, and research',
  'Questions, helpful replies, and project collaborators',
  'Shared sources alongside your personal AI study tools',
];

function BrandMark() {
  return <AppLogo size={40} />;
}

export default function RegisterPage() {
  const router = useRouter();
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
      setError('Passwords do not match');
      return;
    }
    if (formData.password.length < 8) {
      setError('Password must be at least 8 characters');
      return;
    }

    setLoading(true);
    try {
      // api.register() updates the ApiClient's in-memory token (not just
      // storage), so the redirect to the community hub stays authenticated.
      await api.register(formData.email, formData.password, formData.fullName);
      // Seed the first-run guide with what they want to learn (used to
      // personalise the dashboard and prefill the study-plan focus).
      const goal = formData.goal.trim();
      if (goal) localStorage.setItem('ilm_goal', goal);
      else localStorage.removeItem('ilm_goal');
      localStorage.removeItem('ilm_onboarding_dismissed');
      router.push('/workspaces/discover');
    } catch (err) {
      setError(err instanceof Error ? err.message : 'An error occurred');
    } finally {
      setLoading(false);
    }
  };

  return (
    <main className="min-h-dvh bg-background text-foreground">
      <div className="mx-auto grid min-h-dvh w-full max-w-6xl lg:grid-cols-2">
        {/* Left: brand story (desktop) */}
        <section className="relative hidden flex-col justify-between border-r bg-card/40 p-12 lg:flex">
          <Link href="/" className="flex items-center gap-2.5">
            <BrandMark />
            <span className="font-serif text-lg font-semibold tracking-tight">
              Ilm <span className="text-primary">AI</span>
            </span>
          </Link>

          <div>
            <AnimatedLogo className="mb-8" size={132} />
            <h1 className="max-w-md text-4xl font-semibold leading-tight tracking-tight">
              Find your people. Start learning together.
            </h1>
            <p className="mt-5 max-w-md text-base leading-7 text-muted-foreground">
              Join a study group, ask a question, or bring a project team together. Share your
              sources and use AI study tools to support your own understanding.
            </p>
            <ul className="mt-8 space-y-3">
              {HIGHLIGHTS.map((item) => (
                <li key={item} className="flex items-start gap-3 text-sm text-foreground">
                  <span className="mt-0.5 flex h-5 w-5 shrink-0 items-center justify-center rounded-full bg-teal-500/15 text-teal-700 dark:text-teal-300">
                    <Check className="h-3 w-3" />
                  </span>
                  {item}
                </li>
              ))}
            </ul>
          </div>

          <p className="text-xs text-muted-foreground">Private by default · Your materials stay yours</p>
        </section>

        {/* Right: sign-up form */}
        <section className="flex items-center justify-center p-6 sm:p-10">
          <div className="w-full max-w-sm">
            <div className="mb-8 flex items-center justify-between lg:justify-end">
              <Link href="/" className="flex items-center gap-2 lg:hidden">
                <BrandMark />
                <span className="font-serif text-lg font-semibold tracking-tight">
                  Ilm <span className="text-primary">AI</span>
                </span>
              </Link>
              <ThemeToggle />
            </div>

            <div className="mb-6">
              <h2 className="text-2xl font-semibold tracking-tight">Create account</h2>
              <p className="mt-2 text-sm text-muted-foreground">
                Already registered?{' '}
                <Link href="/login" className="font-semibold text-primary hover:opacity-80">
                  Sign in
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
                <span className="mb-1.5 block text-sm font-medium">Full name</span>
                <span className="relative block">
                  <UserRound className="pointer-events-none absolute left-3 top-1/2 h-4 w-4 -translate-y-1/2 text-muted-foreground" />
                  <input
                    type="text"
                    name="fullName"
                    autoComplete="name"
                    value={formData.fullName}
                    onChange={handleChange}
                    className="h-11 w-full rounded-lg border bg-background pl-10 pr-3 text-sm outline-none transition focus:border-primary focus:ring-4 focus:ring-primary/10"
                    placeholder="Your name"
                  />
                </span>
              </label>

              <label className="block">
                <span className="mb-1.5 block text-sm font-medium">
                  What do you want to learn?{' '}
                  <span className="font-normal text-muted-foreground">(optional)</span>
                </span>
                <span className="relative block">
                  <Target className="pointer-events-none absolute left-3 top-1/2 h-4 w-4 -translate-y-1/2 text-muted-foreground" />
                  <input
                    type="text"
                    name="goal"
                    value={formData.goal}
                    onChange={handleChange}
                    className="h-11 w-full rounded-lg border bg-background pl-10 pr-3 text-sm outline-none transition focus:border-primary focus:ring-4 focus:ring-primary/10"
                    placeholder="e.g. Organic chemistry, IELTS, calculus"
                  />
                </span>
              </label>

              <label className="block">
                <span className="mb-1.5 block text-sm font-medium">Email</span>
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
                <span className="mb-1.5 block text-sm font-medium">Password</span>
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
                    placeholder="At least 8 characters"
                  />
                  <button
                    type="button"
                    onClick={() => setShowPassword((v) => !v)}
                    aria-label={showPassword ? 'Hide password' : 'Show password'}
                    className="absolute right-2 top-1/2 flex h-7 w-7 -translate-y-1/2 items-center justify-center rounded-md text-muted-foreground transition hover:bg-muted hover:text-foreground"
                  >
                    {showPassword ? <EyeOff className="h-4 w-4" /> : <Eye className="h-4 w-4" />}
                  </button>
                </span>
              </label>

              <label className="block">
                <span className="mb-1.5 block text-sm font-medium">Confirm password</span>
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
                    placeholder="Repeat password"
                  />
                </span>
              </label>

              <button
                type="submit"
                disabled={loading}
                className="inline-flex h-11 w-full items-center justify-center gap-2 rounded-lg bg-primary text-sm font-semibold text-primary-foreground shadow-sm transition hover:bg-primary/90 disabled:cursor-not-allowed disabled:opacity-60"
              >
                {loading ? <Loader2 className="h-4 w-4 animate-spin" /> : <ArrowRight className="h-4 w-4" />}
                Create account
              </button>
            </form>
          </div>
        </section>
      </div>
    </main>
  );
}
