'use client';

import { useState, useEffect } from 'react';
import { useRouter } from 'next/navigation';
import Link from 'next/link';
import { api } from '@/lib/api';
import { AppShell } from '@/components/app-shell';
import { useI18n } from '@/components/i18n-provider';
import { Card, SecondaryButton } from '@/components/ui';
import {
  BookOpenCheck,
  CheckCircle2,
  FileText,
  Loader2,
  MessageSquareText,
  UploadCloud,
} from 'lucide-react';
import { errorMessage } from '@/lib/utils';

const MAX_FILE_SIZE_MB = 50;
const MAX_FILES = 10;
const ALLOWED_EXTENSIONS = ['pdf', 'docx', 'txt', 'md'];
const POLL_INTERVAL_MS = 3000;

interface UploadedDocument {
  id: number;
  title: string | null;
  original_filename: string;
  status: string;
}

export default function UploadPage() {
  const { t } = useI18n();
  const router = useRouter();
  const [mode, setMode] = useState<'file' | 'paste'>('file');
  const [files, setFiles] = useState<File[]>([]);
  const [pastedText, setPastedText] = useState('');
  const [title, setTitle] = useState('');
  const [topic, setTopic] = useState('');
  const [existingTopics, setExistingTopics] = useState<string[]>([]);
  const [dragging, setDragging] = useState(false);
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState('');
  const [uploaded, setUploaded] = useState<UploadedDocument[]>([]);

  useEffect(() => {
    void api.restoreSession().then((authenticated) => {
      if (!authenticated) {
        router.push('/login');
        return;
      }
      api
        .listDocumentTopics()
        .then((rows) =>
          setExistingTopics(rows.map((r) => r.topic).filter((t) => t !== 'Uncategorized'))
        )
        .catch(() => undefined);
    });
  }, [router]);

  // Processing runs on the server after the upload returns; poll until it settles.
  const stillProcessing = uploaded.some(
    (document) => document.status === 'pending' || document.status === 'processing'
  );
  useEffect(() => {
    if (uploaded.length === 0 || !stillProcessing) return;
    const timer = window.setInterval(() => {
      void Promise.all(
        uploaded.map((document) =>
          document.status === 'pending' || document.status === 'processing'
            ? api.getDocument(document.id)
            : document
        )
      )
        .then((latest) => {
          const failedCount = latest.filter((document) => document.status === 'failed').length;
          setUploaded(latest.filter((document) => document.status !== 'failed'));
          if (failedCount > 0) {
            setError(t('upload.processingFailedMany', { count: failedCount }));
          }
        })
        .catch(() => undefined); // transient; the next tick retries
    }, POLL_INTERVAL_MS);
    return () => window.clearInterval(timer);
  }, [stillProcessing, t, uploaded]);

  const validateAndSetFiles = (selected: File[]) => {
    setError('');
    if (selected.length === 0) {
      setFiles([]);
      return;
    }
    if (selected.length > MAX_FILES) {
      setError(t('upload.tooMany', { count: MAX_FILES }));
      setFiles([]);
      return;
    }
    for (const selectedFile of selected) {
      const extension = selectedFile.name.split('.').pop()?.toLowerCase() || '';
      if (!ALLOWED_EXTENSIONS.includes(extension)) {
        setError(`"${selectedFile.name}" is not supported. Please pick PDF, DOCX, TXT, or MD files.`);
        setFiles([]);
        return;
      }
      if (selectedFile.size > MAX_FILE_SIZE_MB * 1024 * 1024) {
        const sizeMb = (selectedFile.size / (1024 * 1024)).toFixed(1);
        setError(`"${selectedFile.name}" is ${sizeMb} MB — the maximum is ${MAX_FILE_SIZE_MB} MB.`);
        setFiles([]);
        return;
      }
    }
    setFiles(selected);
    if (selected.length > 1) setTitle('');
  };

  const handleSubmit = async (e: React.FormEvent) => {
    e.preventDefault();
    setError('');

    let payloads = files;
    if (mode === 'paste') {
      if (pastedText.trim().length < 50) {
        setError(t('errors.pasteTooShort'));
        return;
      }
      const name = `${(title || 'pasted-notes').replace(/[\\/:*?"<>|]/g, '').trim() || 'pasted-notes'}.md`;
      payloads = [new File([pastedText], name, { type: 'text/markdown' })];
    } else if (files.length === 0) {
      setError(t('errors.chooseFile'));
      return;
    }

    setLoading(true);
    try {
      const results = await Promise.allSettled(
        payloads.map((payload) =>
          api.uploadDocument(
            payload,
            payloads.length === 1 ? title || undefined : undefined,
            undefined,
            topic || undefined
          )
        )
      );
      const documents = results.flatMap((result) =>
        result.status === 'fulfilled' ? [result.value] : []
      );
      const failures = results.filter((result): result is PromiseRejectedResult => result.status === 'rejected');

      if (documents.length > 0) setUploaded(documents);
      if (failures.length === results.length) {
        setError(errorMessage(failures[0]?.reason, t('upload.failed')));
      } else if (failures.length > 0) {
        setError(t('upload.partialFailed', { count: failures.length }));
      }
    } finally {
      setLoading(false);
    }
  };

  return (
    <AppShell title={t('dashboard.uploadDocument')}>
      <main className="mx-auto max-w-3xl">
        <p className="mb-8 text-sm text-muted-foreground">
          {t('upload.intro')}
        </p>

        {error && (
          <div className="mb-6 rounded-lg border border-destructive/40 bg-destructive/10 px-4 py-3 text-sm text-destructive">
            {error}
          </div>
        )}

        {uploaded.length > 0 && stillProcessing ? (
          <Card className="p-5" aria-live="polite">
            <div className="flex items-center gap-3">
              <span className="flex h-10 w-10 shrink-0 items-center justify-center rounded-lg bg-primary/10 text-primary">
                <Loader2 className="h-5 w-5 animate-spin" aria-hidden />
              </span>
              <div>
                <p className="font-medium">
                  {uploaded.length === 1
                    ? t('upload.processing')
                    : t('upload.processingMany', { count: uploaded.length })}
                </p>
                <p className="text-sm text-muted-foreground">{t('upload.processingHint')}</p>
              </div>
            </div>
          </Card>
        ) : uploaded.length > 0 ? (
          <Card className="p-5">
            <div className="flex items-center gap-3">
              <span className="flex h-10 w-10 shrink-0 items-center justify-center rounded-lg bg-teal-500/15 text-teal-700 dark:text-teal-300">
                <CheckCircle2 className="h-5 w-5" aria-hidden />
              </span>
              <div>
                <p className="font-medium">
                  {uploaded.length === 1
                    ? t('upload.ready', {
                        title: uploaded[0].title || uploaded[0].original_filename,
                      })
                    : t('upload.readyMany', { count: uploaded.length })}
                </p>
                <p className="text-sm text-muted-foreground">
                  {t('upload.next')}
                </p>
              </div>
            </div>
            <div className="mt-6 flex flex-wrap gap-2">
              <Link
                href="/quizzes/generate"
                className="inline-flex h-10 items-center justify-center gap-2 rounded-lg bg-primary px-4 text-sm font-semibold text-primary-foreground shadow-sm transition hover:bg-primary/90"
              >
                <BookOpenCheck className="h-4 w-4" aria-hidden />
                {t('upload.quiz')}
              </Link>
              <Link
                href="/chat"
                className="inline-flex h-10 items-center justify-center gap-2 rounded-lg border bg-card px-4 text-sm font-semibold shadow-sm transition hover:bg-accent"
              >
                <MessageSquareText className="h-4 w-4" aria-hidden />
                {t('upload.ask')}
              </Link>
              <SecondaryButton
                className="h-10"
                onClick={() => {
                  setUploaded([]);
                  setFiles([]);
                  setTitle('');
                }}
              >
                <UploadCloud className="h-4 w-4" aria-hidden />
                {t('upload.another')}
              </SecondaryButton>
            </div>
          </Card>
        ) : (
          <form onSubmit={handleSubmit} className="space-y-6 rounded-xl border bg-card p-5 shadow-sm">
            <div className="flex gap-1 rounded-lg bg-muted p-1">
              {(
                [
                  { id: 'file', label: t('upload.fileTab') },
                  { id: 'paste', label: t('upload.textTab') },
                ] as const
              ).map((m) => (
                <button
                  key={m.id}
                  type="button"
                  onClick={() => {
                    setMode(m.id);
                    setError('');
                  }}
                  className={`flex-1 rounded-md px-3 py-1.5 text-sm font-medium transition ${
                    mode === m.id
                      ? 'bg-card text-foreground shadow-sm'
                      : 'text-muted-foreground hover:text-foreground'
                  }`}
                >
                  {m.label}
                </button>
              ))}
            </div>

            {mode === 'paste' ? (
              <div>
                <label className="mb-2 block text-sm font-medium">{t('upload.yourText')}</label>
                <textarea
                  value={pastedText}
                  onChange={(e) => setPastedText(e.target.value)}
                  rows={10}
                  placeholder={t('upload.textPlaceholder')}
                  className="w-full rounded-lg border bg-background px-3 py-2 text-sm outline-none transition focus:border-primary focus:ring-4 focus:ring-primary/10"
                />
                <p className="mt-1 text-xs text-muted-foreground">
                  {t('upload.characters', { count: pastedText.length.toLocaleString() })}
                </p>
              </div>
            ) : (
            <div>
              <label className="mb-2 block text-sm font-medium">{t('upload.file')}</label>
              <label
                onDragOver={(e) => {
                  e.preventDefault();
                  setDragging(true);
                }}
                onDragLeave={() => setDragging(false)}
                onDrop={(e) => {
                  e.preventDefault();
                  setDragging(false);
                  validateAndSetFiles(Array.from(e.dataTransfer.files || []));
                }}
                className={`flex cursor-pointer flex-col items-center justify-center gap-2 rounded-lg border-2 border-dashed px-6 py-10 text-center transition ${
                  dragging
                    ? 'border-primary bg-primary/10'
                    : files.length > 0
                      ? 'border-primary/50 bg-primary/5'
                      : 'border-border hover:border-primary/40'
                }`}
              >
                <input
                  type="file"
                  accept=".pdf,.docx,.txt,.md"
                  multiple
                  onChange={(e) => validateAndSetFiles(Array.from(e.target.files || []))}
                  className="hidden"
                />
                {files.length > 0 ? (
                  <>
                    <FileText className="h-8 w-8 text-primary" aria-hidden />
                    <span className="text-sm font-medium">
                      {t('upload.selected', { count: files.length })}
                    </span>
                    <ul className="max-w-full space-y-1 text-xs text-muted-foreground">
                      {files.map((selectedFile) => (
                        <li key={`${selectedFile.name}-${selectedFile.size}`} className="truncate">
                          {selectedFile.name} ({(selectedFile.size / (1024 * 1024)).toFixed(2)} MB)
                        </li>
                      ))}
                    </ul>
                  </>
                ) : (
                  <>
                    <UploadCloud className="h-8 w-8 text-muted-foreground" aria-hidden />
                    <span className="text-sm font-medium">
                  {t('upload.drop')}
                </span>
                    <span className="text-xs text-muted-foreground">
                      PDF, DOCX, TXT, or MD — up to {MAX_FILE_SIZE_MB} MB each, {MAX_FILES} files
                    </span>
                  </>
                )}
              </label>
            </div>
            )}

            <div>
              <label className="mb-2 block text-sm font-medium">
                {t('upload.title')} <span className="font-normal text-muted-foreground">{t('auth.optional')}</span>
              </label>
              <input
                type="text"
                value={title}
                onChange={(e) => setTitle(e.target.value)}
                disabled={mode === 'file' && files.length > 1}
                placeholder={t('upload.titlePlaceholder')}
                className="h-11 w-full rounded-lg border bg-background px-3 text-sm outline-none transition focus:border-primary focus:ring-4 focus:ring-primary/10 disabled:cursor-not-allowed disabled:opacity-60"
              />
              {mode === 'file' && files.length > 1 && (
                <p className="mt-1 text-xs text-muted-foreground">{t('upload.multiTitle')}</p>
              )}
            </div>

            <div>
              <label className="mb-2 block text-sm font-medium">
                {t('upload.collection')} <span className="font-normal text-muted-foreground">{t('auth.optional')}</span>
              </label>
              <input
                type="text"
                value={topic}
                onChange={(e) => setTopic(e.target.value)}
                list="existing-topics"
                placeholder={t('upload.collectionPlaceholder')}
                className="h-11 w-full rounded-lg border bg-background px-3 text-sm outline-none transition focus:border-primary focus:ring-4 focus:ring-primary/10"
              />
              <datalist id="existing-topics">
                {existingTopics.map((t) => (
                  <option key={t} value={t} />
                ))}
              </datalist>
              {existingTopics.length > 0 && (
                <div className="mt-2 flex flex-wrap gap-1.5">
                  {existingTopics.slice(0, 6).map((t) => (
                    <button
                      key={t}
                      type="button"
                      onClick={() => setTopic(t)}
                      className={`rounded-full px-2.5 py-0.5 text-xs font-medium transition ${
                        topic === t
                          ? 'bg-primary text-primary-foreground'
                          : 'bg-muted text-muted-foreground hover:text-foreground'
                      }`}
                    >
                      {t}
                    </button>
                  ))}
                </div>
              )}
            </div>

            <button
              type="submit"
              disabled={loading || (mode === 'file' ? files.length === 0 : pastedText.trim().length < 50)}
              className="inline-flex h-11 w-full items-center justify-center gap-2 rounded-lg bg-primary px-4 text-sm font-semibold text-primary-foreground shadow-sm transition hover:bg-primary/90 disabled:opacity-60"
            >
              {loading ? (
                <>
                  <Loader2 className="h-4 w-4 animate-spin" aria-hidden />
                  {t('upload.processing')}
                </>
              ) : (
                <>
                  <UploadCloud className="h-4 w-4" aria-hidden />
                  {mode === 'file' && files.length > 1
                    ? t('upload.submitMany', { count: files.length })
                    : t('upload.submit')}
                </>
              )}
            </button>
          </form>
        )}
      </main>
    </AppShell>
  );
}
