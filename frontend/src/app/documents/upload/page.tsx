'use client';

import { useState, useEffect } from 'react';
import { useRouter } from 'next/navigation';
import Link from 'next/link';
import { api } from '@/lib/api';
import { AppShell } from '@/components/app-shell';
import { Card, SecondaryButton } from '@/components/ui';
import {
  BookOpenCheck,
  CheckCircle2,
  FileText,
  Loader2,
  MessageSquareText,
  UploadCloud,
} from 'lucide-react';

const MAX_FILE_SIZE_MB = 50;
const ALLOWED_EXTENSIONS = ['pdf', 'docx', 'txt', 'md'];

interface UploadedDocument {
  id: number;
  title?: string | null;
  original_filename: string;
  total_chunks: number;
  status: string;
}

export default function UploadPage() {
  const router = useRouter();
  const [mode, setMode] = useState<'file' | 'paste'>('file');
  const [file, setFile] = useState<File | null>(null);
  const [pastedText, setPastedText] = useState('');
  const [title, setTitle] = useState('');
  const [topic, setTopic] = useState('');
  const [existingTopics, setExistingTopics] = useState<string[]>([]);
  const [dragging, setDragging] = useState(false);
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState('');
  const [uploaded, setUploaded] = useState<UploadedDocument | null>(null);

  useEffect(() => {
    const token = localStorage.getItem('access_token');
    if (!token) {
      router.push('/login');
      return;
    }
    api
      .listDocumentTopics()
      .then((rows) =>
        setExistingTopics(rows.map((r) => r.topic).filter((t) => t !== 'Uncategorized'))
      )
      .catch(() => undefined);
  }, [router]);

  const validateAndSetFile = (selected: File | null) => {
    setError('');
    if (!selected) {
      setFile(null);
      return;
    }
    const extension = selected.name.split('.').pop()?.toLowerCase() || '';
    if (!ALLOWED_EXTENSIONS.includes(extension)) {
      setError(`"${selected.name}" is not supported. Please pick a PDF, DOCX, TXT, or MD file.`);
      setFile(null);
      return;
    }
    if (selected.size > MAX_FILE_SIZE_MB * 1024 * 1024) {
      const sizeMb = (selected.size / (1024 * 1024)).toFixed(1);
      setError(`This file is ${sizeMb} MB — the maximum is ${MAX_FILE_SIZE_MB} MB.`);
      setFile(null);
      return;
    }
    setFile(selected);
  };

  const handleSubmit = async (e: React.FormEvent) => {
    e.preventDefault();
    setError('');

    let payload = file;
    if (mode === 'paste') {
      if (pastedText.trim().length < 50) {
        setError('Please paste at least a paragraph of text (50+ characters).');
        return;
      }
      const name = `${(title || 'pasted-notes').replace(/[\\/:*?"<>|]/g, '').trim() || 'pasted-notes'}.md`;
      payload = new File([pastedText], name, { type: 'text/markdown' });
    } else if (!file) {
      setError('Please choose a file first.');
      return;
    }

    setLoading(true);
    try {
      const document = await api.uploadDocument(
        payload as File,
        title || undefined,
        undefined,
        topic || undefined
      );
      setUploaded(document);
    } catch (err) {
      setError(err instanceof Error ? err.message : 'Upload failed. Please try again.');
    } finally {
      setLoading(false);
    }
  };

  return (
    <AppShell title="Upload material">
      <main className="mx-auto max-w-3xl">
        <div className="mb-8 flex items-center gap-3">
          <span className="flex h-10 w-10 items-center justify-center rounded-lg bg-primary text-primary-foreground">
            <UploadCloud className="h-5 w-5" aria-hidden />
          </span>
          <div>
            <h1 className="font-serif text-lg font-medium">Upload study material</h1>
            <p className="text-sm text-muted-foreground">
              Add a PDF, Word document, or text file — then generate quizzes and chat with it.
            </p>
          </div>
        </div>

        {uploaded ? (
          <Card className="p-5">
            <div className="flex items-center gap-3">
              <span className="flex h-10 w-10 shrink-0 items-center justify-center rounded-lg bg-teal-500/15 text-teal-700 dark:text-teal-300">
                <CheckCircle2 className="h-5 w-5" aria-hidden />
              </span>
              <div>
                <p className="font-medium">
                  {uploaded.title || uploaded.original_filename} is ready
                </p>
                <p className="text-sm text-muted-foreground">
                  Processed into {uploaded.total_chunks} searchable section
                  {uploaded.total_chunks === 1 ? '' : 's'}. What would you like to do next?
                </p>
              </div>
            </div>
            <div className="mt-6 flex flex-wrap gap-2">
              <Link
                href="/quizzes/generate"
                className="inline-flex h-10 items-center justify-center gap-2 rounded-lg bg-primary px-4 text-sm font-semibold text-primary-foreground shadow-sm transition hover:bg-primary/90"
              >
                <BookOpenCheck className="h-4 w-4" aria-hidden />
                Generate a quiz
              </Link>
              <Link
                href="/chat"
                className="inline-flex h-10 items-center justify-center gap-2 rounded-lg border bg-card px-4 text-sm font-semibold shadow-sm transition hover:bg-accent"
              >
                <MessageSquareText className="h-4 w-4" aria-hidden />
                Ask questions
              </Link>
              <SecondaryButton
                className="h-10"
                onClick={() => {
                  setUploaded(null);
                  setFile(null);
                  setTitle('');
                }}
              >
                <UploadCloud className="h-4 w-4" aria-hidden />
                Upload another
              </SecondaryButton>
            </div>
          </Card>
        ) : (
          <form onSubmit={handleSubmit} className="space-y-6 rounded-xl border bg-card p-5 shadow-sm">
            {error && (
              <div className="rounded-lg border border-destructive/40 bg-destructive/10 px-4 py-3 text-sm text-destructive">
                {error}
              </div>
            )}

            <div className="flex gap-1 rounded-lg bg-muted p-1">
              {(
                [
                  { id: 'file', label: 'Upload a file' },
                  { id: 'paste', label: 'Paste text' },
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
                <label className="mb-2 block text-sm font-medium">Your text</label>
                <textarea
                  value={pastedText}
                  onChange={(e) => setPastedText(e.target.value)}
                  rows={10}
                  placeholder="Paste lecture notes, an article, a transcript — anything you want to learn…"
                  className="w-full rounded-lg border bg-background px-3 py-2 text-sm outline-none transition focus:border-primary focus:ring-4 focus:ring-primary/10"
                />
                <p className="mt-1 text-xs text-muted-foreground">
                  {pastedText.length.toLocaleString()} characters
                </p>
              </div>
            ) : (
            <div>
              <label className="mb-2 block text-sm font-medium">File</label>
              <label
                onDragOver={(e) => {
                  e.preventDefault();
                  setDragging(true);
                }}
                onDragLeave={() => setDragging(false)}
                onDrop={(e) => {
                  e.preventDefault();
                  setDragging(false);
                  validateAndSetFile(e.dataTransfer.files?.[0] || null);
                }}
                className={`flex cursor-pointer flex-col items-center justify-center gap-2 rounded-lg border-2 border-dashed px-6 py-10 text-center transition ${
                  dragging
                    ? 'border-primary bg-primary/10'
                    : file
                      ? 'border-primary/50 bg-primary/5'
                      : 'border-border hover:border-primary/40'
                }`}
              >
                <input
                  type="file"
                  accept=".pdf,.docx,.txt,.md"
                  onChange={(e) => validateAndSetFile(e.target.files?.[0] || null)}
                  className="hidden"
                />
                {file ? (
                  <>
                    <FileText className="h-8 w-8 text-primary" aria-hidden />
                    <span className="text-sm font-medium">{file.name}</span>
                    <span className="text-xs text-muted-foreground">
                      {(file.size / (1024 * 1024)).toFixed(2)} MB — click to choose a different file
                    </span>
                  </>
                ) : (
                  <>
                    <UploadCloud className="h-8 w-8 text-muted-foreground" aria-hidden />
                    <span className="text-sm font-medium">
                  Drag &amp; drop a file here, or click to choose
                </span>
                    <span className="text-xs text-muted-foreground">
                      PDF, DOCX, TXT, or MD — up to {MAX_FILE_SIZE_MB} MB
                    </span>
                  </>
                )}
              </label>
            </div>
            )}

            <div>
              <label className="mb-2 block text-sm font-medium">
                Title <span className="font-normal text-muted-foreground">(optional)</span>
              </label>
              <input
                type="text"
                value={title}
                onChange={(e) => setTitle(e.target.value)}
                placeholder="e.g. Biology Chapter 4 — Photosynthesis"
                className="h-11 w-full rounded-lg border bg-background px-3 text-sm outline-none transition focus:border-primary focus:ring-4 focus:ring-primary/10"
              />
            </div>

            <div>
              <label className="mb-2 block text-sm font-medium">
                Collection <span className="font-normal text-muted-foreground">(optional)</span>
              </label>
              <input
                type="text"
                value={topic}
                onChange={(e) => setTopic(e.target.value)}
                list="existing-topics"
                placeholder='Group related materials, e.g. "Cloud Architecture" or "Italian Cooking Theory"'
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
              disabled={loading || (mode === 'file' ? !file : pastedText.trim().length < 50)}
              className="inline-flex h-11 w-full items-center justify-center gap-2 rounded-lg bg-primary px-4 text-sm font-semibold text-primary-foreground shadow-sm transition hover:bg-primary/90 disabled:opacity-60"
            >
              {loading ? (
                <>
                  <Loader2 className="h-4 w-4 animate-spin" aria-hidden />
                  Processing your document…
                </>
              ) : (
                <>
                  <UploadCloud className="h-4 w-4" aria-hidden />
                  Upload document
                </>
              )}
            </button>
          </form>
        )}
      </main>
    </AppShell>
  );
}
