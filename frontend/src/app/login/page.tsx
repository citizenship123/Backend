'use client';

import { useState } from 'react';
import Link from 'next/link';
import { useRouter } from 'next/navigation';
import { ArrowRight, Layers3, Loader2, LockKeyhole, Mail } from 'lucide-react';
import { ThemeToggle } from '@/components/theme-toggle';

type ApiErrorItem = { msg?: string };

function formatError(detail: unknown, fallback: string) {
  if (Array.isArray(detail)) {
    return detail.map((item: ApiErrorItem) => item.msg || JSON.stringify(item)).join(', ');
  }
  return typeof detail === 'string' ? detail : fallback;
}

export default function LoginPage() {
  const router = useRouter();
  const [email, setEmail] = useState('');
  const [password, setPassword] = useState('');
  const [error, setError] = useState('');
  const [loading, setLoading] = useState(false);

  const handleSubmit = async (e: React.FormEvent) => {
    e.preventDefault();
    setError('');
    setLoading(true);

    try {
      const apiUrl = process.env.NEXT_PUBLIC_API_URL || 'http://localhost:8000/api/v1';
      const response = await fetch(`${apiUrl}/auth/login`, {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({ email, password }),
      });

      const data = await response.json();

      if (!response.ok) {
        throw new Error(formatError(data.detail, 'Login failed'));
      }

      localStorage.setItem('access_token', data.access_token);
      localStorage.setItem('refresh_token', data.refresh_token);
      router.push('/dashboard');
    } catch (err) {
      setError(err instanceof Error ? err.message : 'An error occurred');
    } finally {
      setLoading(false);
    }
  };

  return (
    <main className="min-h-screen bg-background px-4 py-10 text-foreground">
      <div className="mx-auto flex min-h-[calc(100vh-5rem)] w-full max-w-6xl items-center">
        <section className="hidden flex-1 pr-12 lg:block">
          <Link href="/" className="mb-10 flex items-center gap-2 text-xl font-semibold">
            <span className="flex h-10 w-10 items-center justify-center rounded-lg bg-primary text-primary-foreground">
              <Layers3 className="h-5 w-5" />
            </span>
            Ilm AI
          </Link>
          <h1 className="max-w-xl text-5xl font-semibold tracking-tight">
            Continue from the material you already uploaded.
          </h1>
          <p className="mt-5 max-w-lg text-base leading-7 text-muted-foreground">
            Your private workspace keeps documents, quizzes, learning plans, and citations connected.
          </p>
          <div className="mt-8 grid max-w-lg gap-3">
            {['Grounded chat', 'Saved quiz history', 'Adaptive learning plans'].map((item) => (
              <div key={item} className="rounded-md border border-border bg-card px-4 py-3 text-sm font-medium text-foreground">
                {item}
              </div>
            ))}
          </div>
        </section>

        <section className="mx-auto w-full max-w-md rounded-lg border border-border bg-card p-6 shadow-xl shadow-black/5 sm:p-8">
          <div className="mb-6 flex justify-end lg:hidden">
            <ThemeToggle />
          </div>
          <Link href="/" className="mb-8 flex items-center gap-2 text-lg font-semibold lg:hidden">
            <span className="flex h-9 w-9 items-center justify-center rounded-lg bg-primary text-primary-foreground">
              <Layers3 className="h-5 w-5" />
            </span>
            Ilm AI
          </Link>
          <div className="mb-6">
            <h2 className="text-2xl font-semibold tracking-tight">Sign in</h2>
            <p className="mt-2 text-sm text-muted-foreground">
              New to Ilm AI?{' '}
              <Link href="/register" className="font-semibold text-primary hover:opacity-80">
                Create an account
              </Link>
            </p>
          </div>

          <form onSubmit={handleSubmit} className="space-y-4">
            {error && (
              <div className="rounded-md border border-red-200 bg-red-50 p-3 text-sm text-red-700 dark:border-red-900/60 dark:bg-red-950/30 dark:text-red-300">
                {error}
              </div>
            )}

            <label className="block">
              <span className="mb-1.5 block text-sm font-medium text-foreground">Email</span>
              <span className="relative block">
                <Mail className="pointer-events-none absolute left-3 top-1/2 h-4 w-4 -translate-y-1/2 text-muted-foreground" />
                <input
                  type="email"
                  required
                  value={email}
                  onChange={(e) => setEmail(e.target.value)}
                  className="h-11 w-full rounded-md border border-border bg-background pl-10 pr-3 text-sm outline-none transition focus:border-primary focus:ring-4 focus:ring-primary/10"
                  placeholder="you@example.com"
                />
              </span>
            </label>

            <label className="block">
              <span className="mb-1.5 block text-sm font-medium text-foreground">Password</span>
              <span className="relative block">
                <LockKeyhole className="pointer-events-none absolute left-3 top-1/2 h-4 w-4 -translate-y-1/2 text-muted-foreground" />
                <input
                  type="password"
                  required
                  value={password}
                  onChange={(e) => setPassword(e.target.value)}
                  className="h-11 w-full rounded-md border border-border bg-background pl-10 pr-3 text-sm outline-none transition focus:border-primary focus:ring-4 focus:ring-primary/10"
                  placeholder="Enter your password"
                />
              </span>
            </label>

            <button
              type="submit"
              disabled={loading}
              className="inline-flex h-11 w-full items-center justify-center rounded-md bg-primary text-sm font-semibold text-primary-foreground shadow-sm shadow-primary/20 hover:opacity-90 disabled:cursor-not-allowed disabled:opacity-60"
            >
              {loading ? <Loader2 className="mr-2 h-4 w-4 animate-spin" /> : <ArrowRight className="mr-2 h-4 w-4" />}
              Sign in
            </button>
          </form>
        </section>
      </div>
    </main>
  );
}
