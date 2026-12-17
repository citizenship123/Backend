'use client';

import { useCallback, useEffect, useRef, useState } from 'react';
import { useRouter } from 'next/navigation';
import Link from 'next/link';
import { ThemeToggle } from '@/components/theme-toggle';
import { LanguageToggle } from '@/components/language-toggle';
import { useI18n } from '@/components/i18n-provider';
import { api } from '@/lib/api';
import { Card, PrimaryButton, SecondaryButton } from '@/components/ui';
import {
  ArrowLeft,
  CheckCircle2,
  Copy,
  ExternalLink,
  Loader2,
  Send,
  Unlink,
} from 'lucide-react';
import { errorMessage } from '@/lib/utils';

interface LinkCode {
  link_code: string;
  expires_in: number;
  bot_username: string | null;
  deep_link: string | null;
}

interface LinkStatus {
  is_linked: boolean;
  telegram_username: string | null;
  telegram_id: string | null;
}

export default function TelegramSettingsPage() {
  const router = useRouter();
  const { t } = useI18n();
  const [status, setStatus] = useState<LinkStatus | null>(null);
  const [linkCode, setLinkCode] = useState<LinkCode | null>(null);
  const [secondsLeft, setSecondsLeft] = useState(0);
  const [loading, setLoading] = useState(true);
  const [generating, setGenerating] = useState(false);
  const [copied, setCopied] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const pollRef = useRef<ReturnType<typeof setInterval> | null>(null);

  const fetchStatus = useCallback(async (): Promise<LinkStatus | null> => {
    try {
      const data = await api.getTelegramLinkStatus();
      setStatus(data);
      return data;
    } catch {
      return null;
    }
  }, []);

  useEffect(() => {
    void api.restoreSession().then((authenticated) => {
      if (!authenticated) {
        router.push('/login');
        return;
      }
      void fetchStatus().finally(() => setLoading(false));
    });
  }, [router, fetchStatus]);

  // While a code is displayed, poll link status and count down expiry
  useEffect(() => {
    if (!linkCode || status?.is_linked) return;

    pollRef.current = setInterval(async () => {
      setSecondsLeft((s) => Math.max(0, s - 3));
      const data = await fetchStatus();
      if (data?.is_linked) {
        setLinkCode(null);
      }
    }, 3000);

    return () => {
      if (pollRef.current) clearInterval(pollRef.current);
    };
  }, [linkCode, status?.is_linked, fetchStatus]);

  useEffect(() => {
    if (secondsLeft === 0 && linkCode) {
      setLinkCode(null);
    }
  }, [secondsLeft, linkCode]);

  const handleGenerate = async () => {
    setGenerating(true);
    setError(null);
    try {
      const data = await api.generateTelegramLinkCode();
      // No bot username / deep link means the bot isn't configured on the server,
      // so a code is useless — there's nothing to open or message.
      if (!data.bot_username && !data.deep_link) {
        setError(
          "Telegram linking isn't available yet — the bot hasn't been connected on the server."
        );
        return;
      }
      setLinkCode(data);
      setSecondsLeft(data.expires_in);
    } catch (e) {
      setError(errorMessage(e, t('errors.linkCodeFailed')));
    } finally {
      setGenerating(false);
    }
  };

  const handleUnlink = async () => {
    setError(null);
    try {
      await api.unlinkTelegram();
      setStatus({ is_linked: false, telegram_username: null, telegram_id: null });
    } catch (e) {
      setError(errorMessage(e, t('errors.unlinkFailed')));
    }
  };

  const handleCopy = async () => {
    if (!linkCode) return;
    await navigator.clipboard.writeText(linkCode.link_code);
    setCopied(true);
    setTimeout(() => setCopied(false), 2000);
  };

  if (loading) {
    return (
      <div className="flex min-h-screen items-center justify-center bg-background text-muted-foreground">
        <Loader2 className="h-5 w-5 animate-spin text-primary" />
        <span className="ml-3 text-sm font-medium">{t('telegram.loading')}</span>
      </div>
    );
  }

  return (
    <div className="min-h-screen bg-background text-foreground">
      <header className="border-b bg-card">
        <div className="mx-auto flex h-16 max-w-3xl items-center justify-between px-4">
          <Link
            href="/dashboard"
            className="inline-flex items-center gap-2 text-sm font-medium text-muted-foreground transition hover:text-foreground"
          >
            <ArrowLeft className="h-4 w-4" aria-hidden="true" />
            {t('telegram.back')}
          </Link>
          <div className="flex items-center gap-1"><LanguageToggle /><ThemeToggle /></div>
        </div>
      </header>

      <main className="mx-auto max-w-3xl px-4 py-10">
        <div className="mb-8 flex items-center gap-3">
          <span className="flex h-10 w-10 items-center justify-center rounded-lg bg-primary text-primary-foreground shadow-sm">
            <Send className="h-5 w-5" aria-hidden="true" />
          </span>
          <div>
            <h1 className="text-lg font-semibold">Telegram</h1>
            <p className="text-sm text-muted-foreground">
              {t('telegram.description')}
            </p>
          </div>
        </div>

        {error && (
          <div
            role="alert"
            className="mb-6 rounded-lg border border-destructive/30 bg-destructive/10 px-4 py-3 text-sm text-destructive"
          >
            {error}
          </div>
        )}

        {status?.is_linked ? (
          <Card className="p-5">
            <div className="flex items-center gap-3">
              <span className="flex h-9 w-9 shrink-0 items-center justify-center rounded-lg bg-teal-500/15 text-teal-700 dark:text-teal-300">
                <CheckCircle2 className="h-5 w-5" aria-hidden="true" />
              </span>
              <div>
                <p className="text-lg font-semibold">{t('telegram.connected')}</p>
                <p className="text-sm text-muted-foreground">
                  {status.telegram_username
                    ? t('telegram.linkedTo', { username: status.telegram_username })
                    : t('telegram.linked')}
                </p>
              </div>
            </div>
            <SecondaryButton onClick={handleUnlink} className="mt-6">
              <Unlink className="h-4 w-4" aria-hidden="true" />
              {t('telegram.unlink')}
            </SecondaryButton>
          </Card>
        ) : linkCode ? (
          <Card className="p-5">
            <p className="mb-1 text-sm font-medium">{t('telegram.code')}</p>
            <p className="mb-4 text-sm text-muted-foreground">
              Expires in {Math.floor(secondsLeft / 60)}:
              {String(secondsLeft % 60).padStart(2, '0')} — waiting for you to confirm in
              Telegram…
            </p>

            <div className="mb-6 flex items-center gap-2">
              <code className="rounded-lg border bg-background px-4 py-3 font-mono text-2xl tabular-nums tracking-[0.3em]">
                {linkCode.link_code}
              </code>
              <SecondaryButton onClick={handleCopy}>
                <Copy className="h-4 w-4" aria-hidden="true" />
                {copied ? t('telegram.copied') : t('telegram.copy')}
              </SecondaryButton>
            </div>

            {linkCode.deep_link ? (
              <a
                href={linkCode.deep_link}
                target="_blank"
                rel="noopener noreferrer"
                className="inline-flex h-10 items-center gap-2 rounded-lg bg-primary px-4 text-sm font-semibold text-primary-foreground shadow-sm transition hover:bg-primary/90"
              >
                <ExternalLink className="h-4 w-4" aria-hidden="true" />
                {t('telegram.open')}
              </a>
            ) : (
              <p className="text-sm text-muted-foreground">
                Open the Ilm AI bot in Telegram and send this code as a message.
              </p>
            )}

            <div className="mt-6 flex items-center gap-2 text-sm text-muted-foreground">
              <Loader2 className="h-4 w-4 animate-spin" aria-hidden="true" />
              {t('telegram.checking')}
            </div>
          </Card>
        ) : (
          <Card className="p-5">
            <p className="mb-1 text-lg font-semibold">{t('telegram.connect')}</p>
            <p className="mb-6 text-sm text-muted-foreground">
              {t('telegram.connectHint')}
            </p>
            <PrimaryButton onClick={handleGenerate} disabled={generating}>
              {generating ? (
                <Loader2 className="h-4 w-4 animate-spin" aria-hidden="true" />
              ) : (
                <Send className="h-4 w-4" aria-hidden="true" />
              )}
              {t('telegram.connectButton')}
            </PrimaryButton>
          </Card>
        )}
      </main>
    </div>
  );
}
