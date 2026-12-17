'use client';

import { useState, useEffect, useRef } from 'react';
import dynamic from 'next/dynamic';
import Link from 'next/link';
import { BookOpenCheck, Check, Copy, FileText, History, Loader2, Mic, Paperclip, Plus, Square, Trash2, X } from 'lucide-react';
import { api } from '@/lib/api';
import { AppShell } from '@/components/app-shell';
import { useI18n } from '@/components/i18n-provider';
import { Card } from '@/components/ui';
import { AnimatedLogo } from '@/components/logo';
import { errorMessage } from '@/lib/utils';

const MarkdownMessage = dynamic(
  () => import('@/components/markdown-message').then((module) => module.MarkdownMessage),
  { ssr: false }
);

interface Message {
  role: 'user' | 'assistant';
  content: string;
  citations?: Array<{ document_title: string; page_number?: number }>;
  voice?: boolean;
}

function pickRecordingMimeType(): string {
  if (typeof MediaRecorder === 'undefined') return '';
  const candidates = ['audio/webm;codecs=opus', 'audio/webm', 'audio/mp4', 'audio/ogg'];
  return candidates.find((type) => MediaRecorder.isTypeSupported(type)) || '';
}

export default function ChatPage() {
  const { t, language: interfaceLanguage, formatDate } = useI18n();
  const [messages, setMessages] = useState<Message[]>([]);
  const [input, setInput] = useState('');
  const [loading, setLoading] = useState(false);
  const [streaming, setStreaming] = useState(false);
  const [copiedIndex, setCopiedIndex] = useState<number | null>(null);
  const [documents, setDocuments] = useState<Array<{ id: number; title: string }>>([]);
  const [selectedDocIds, setSelectedDocIds] = useState<number[]>([]);
  const [language, setLanguage] = useState('en');
  const [conversationId, setConversationId] = useState<number | null>(null);
  const [conversations, setConversations] = useState<
    Array<{ id: number; title: string | null; updated_at: string; message_count: number }>
  >([]);
  const [showHistory, setShowHistory] = useState(false);
  const [recording, setRecording] = useState(false);
  const [transcribing, setTranscribing] = useState(false);
  const [recordSeconds, setRecordSeconds] = useState(0);
  const [voiceError, setVoiceError] = useState<string | null>(null);
  const [loadError, setLoadError] = useState<string | null>(null);
  const [uploading, setUploading] = useState(false);
  const [scopedDoc, setScopedDoc] = useState<{ id: number; title: string } | null>(null);
  const messagesEndRef = useRef<HTMLDivElement>(null);
  const fileInputRef = useRef<HTMLInputElement>(null);
  const recorderRef = useRef<MediaRecorder | null>(null);
  const chunksRef = useRef<Blob[]>([]);
  const discardRecordingRef = useRef(false);
  const recordTimerRef = useRef<ReturnType<typeof setInterval> | null>(null);
  const abortRef = useRef<AbortController | null>(null);

  useEffect(() => setLanguage(interfaceLanguage), [interfaceLanguage]);

  useEffect(() => {
    fetchDocuments();
    void fetchConversations();
  }, []);

  // Stop any in-progress recording or stream when leaving the page
  useEffect(() => {
    return () => {
      discardRecordingRef.current = true;
      if (recorderRef.current && recorderRef.current.state !== 'inactive') {
        recorderRef.current.stop();
      }
      if (recordTimerRef.current) clearInterval(recordTimerRef.current);
      abortRef.current?.abort();
    };
  }, []);

  useEffect(() => {
    messagesEndRef.current?.scrollIntoView({ behavior: 'smooth' });
  }, [messages]);

  // Auto-send a question launched from elsewhere (e.g. the dashboard ask box)
  // via /chat?q=... — fires once on mount.
  const autoSentRef = useRef(false);
  useEffect(() => {
    const q = new URLSearchParams(window.location.search).get('q');
    if (q && !autoSentRef.current) {
      autoSentRef.current = true;
      void sendMessage(q);
    }
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, []);

  const fetchDocuments = async () => {
    try {
      setDocuments(await api.listDocuments({ limit: 100 }));
    } catch {
      setLoadError(t('docs.loadFailed'));
    }
  };

  const fetchConversations = async () => {
    try {
      const data = await api.getConversations();
      setConversations(Array.isArray(data) ? data : []);
      setLoadError(null);
    } catch {
      setLoadError(t('chat.historyLoadFailed'));
    }
  };

  const loadConversation = async (id: number) => {
    try {
      const data = await api.getConversation(id);
      const msgs: Message[] = (data.messages || []).map((m) => ({
        role: m.role === 'user' ? 'user' : 'assistant',
        content: m.content,
        citations: Array.isArray(m.sources)
          ? (m.sources as Array<{ document_title?: string; page_number?: number }>)
              .filter((s) => s && s.document_title)
              .map((s) => ({ document_title: s.document_title as string, page_number: s.page_number }))
          : undefined,
      }));
      setMessages(msgs);
      setConversationId(id);
      setShowHistory(false);
      setScopedDoc(null);
      setSelectedDocIds([]);
      setLoadError(null);
    } catch {
      setLoadError(t('chat.conversationLoadFailed'));
    }
  };

  const newChat = () => {
    setMessages([]);
    setConversationId(null);
    setShowHistory(false);
    setScopedDoc(null);
    setSelectedDocIds([]);
  };

  const removeConversation = async (id: number, e: React.MouseEvent) => {
    e.stopPropagation();
    try {
      await api.deleteConversation(id);
      setConversations((prev) => prev.filter((c) => c.id !== id));
      if (conversationId === id) newChat();
      setLoadError(null);
    } catch {
      setLoadError(t('chat.deleteFailed'));
    }
  };

  const sendMessage = async (text: string, options?: { voice?: boolean }) => {
    if (!text.trim() || streaming) return;
    const userMsg: Message = { role: 'user', content: text, voice: options?.voice };
    setMessages(prev => [...prev, userMsg]);
    setInput('');
    setLoading(true);
    setStreaming(true);
    const controller = new AbortController();
    abortRef.current = controller;

    // Placeholder assistant message that fills in as tokens stream
    let started = false;
    const appendDelta = (text: string) => {
      if (!started) {
        started = true;
        setLoading(false);
        setMessages(prev => [...prev, { role: 'assistant', content: text }]);
        return;
      }
      setMessages(prev => {
        const next = [...prev];
        const last = next[next.length - 1];
        next[next.length - 1] = { ...last, content: last.content + text };
        return next;
      });
    };

    try {
      const body: { query: string; language: string; document_ids?: number[]; conversation_id?: number } = { query: text, language };
      if (selectedDocIds.length > 0) body.document_ids = selectedDocIds;
      if (conversationId) body.conversation_id = conversationId;

      await api.chatStreamWithDocuments(body, {
        signal: controller.signal,
        onDelta: appendDelta,
        onDone: (meta) => {
          setConversationId(meta.conversation_id);
          void fetchConversations();
          setMessages(prev => {
            const next = [...prev];
            const last = next[next.length - 1];
            if (last?.role === 'assistant') {
              next[next.length - 1] = { ...last, citations: meta.citations };
            }
            return next;
          });
        },
      });
    } catch (err) {
      // A user-initiated stop is not an error — keep the partial answer as-is.
      if (controller.signal.aborted) {
        // no-op
      } else {
        const errorMsg = errorMessage(err, 'Something went wrong. Please try again.');
        if (started) {
          appendDelta(`\n\n_${errorMsg}_`);
        } else {
          setMessages(prev => [...prev, { role: 'assistant', content: errorMsg }]);
        }
      }
    } finally {
      setLoading(false);
      setStreaming(false);
      abortRef.current = null;
    }
  };

  const stopGenerating = () => {
    abortRef.current?.abort();
  };

  const copyMessage = async (content: string, index: number) => {
    try {
      await navigator.clipboard.writeText(content);
      setCopiedIndex(index);
      setTimeout(() => setCopiedIndex((c) => (c === index ? null : c)), 1500);
    } catch {
      // Clipboard access can be blocked; the message text is still selectable.
    }
  };

  const handleSend = () => sendMessage(input);

  const handleUpload = async (e: React.ChangeEvent<HTMLInputElement>) => {
    const file = e.target.files?.[0];
    e.target.value = '';
    if (!file) return;
    setVoiceError(null);
    setUploading(true);
    try {
      const doc = (await api.uploadDocument(file, file.name)) as {
        id: number;
        title?: string;
        original_filename?: string;
      };
      const title = doc.title || doc.original_filename || file.name;
      setDocuments((prev) => [{ id: doc.id, title }, ...prev.filter((d) => d.id !== doc.id)]);
      setScopedDoc({ id: doc.id, title });
      setSelectedDocIds([doc.id]);
      setMessages((prev) => [
        ...prev,
        {
          role: 'assistant',
          content: `Attached **${title}**. I'll answer only from this file — ask me anything about it.`,
        },
      ]);
    } catch (err) {
      setVoiceError(errorMessage(err, t('errors.uploadFailed')));
    } finally {
      setUploading(false);
    }
  };

  const clearScope = () => {
    setScopedDoc(null);
    setSelectedDocIds([]);
  };

  const startRecording = async () => {
    if (recording || transcribing || loading) return;
    setVoiceError(null);

    if (!navigator.mediaDevices?.getUserMedia || typeof MediaRecorder === 'undefined') {
      setVoiceError(t('errors.voiceUnsupported'));
      return;
    }

    let stream: MediaStream;
    try {
      stream = await navigator.mediaDevices.getUserMedia({ audio: true });
    } catch {
      setVoiceError(t('errors.micDenied'));
      return;
    }

    const mimeType = pickRecordingMimeType();
    const recorder = new MediaRecorder(stream, mimeType ? { mimeType } : undefined);
    recorderRef.current = recorder;
    chunksRef.current = [];
    discardRecordingRef.current = false;

    recorder.ondataavailable = (e) => {
      if (e.data.size > 0) chunksRef.current.push(e.data);
    };

    recorder.onstop = async () => {
      stream.getTracks().forEach((track) => track.stop());
      if (recordTimerRef.current) clearInterval(recordTimerRef.current);
      setRecording(false);
      setRecordSeconds(0);

      if (discardRecordingRef.current || chunksRef.current.length === 0) return;

      const blob = new Blob(chunksRef.current, { type: recorder.mimeType || 'audio/webm' });
      setTranscribing(true);
      try {
        const { text } = await api.transcribeAudio(blob, language);
        setTranscribing(false);
        await sendMessage(text, { voice: true });
      } catch (err) {
        setTranscribing(false);
        setVoiceError(errorMessage(err, t('errors.transcriptionFailed')));
      }
    };

    recorder.start();
    setRecording(true);
    setRecordSeconds(0);
    recordTimerRef.current = setInterval(() => setRecordSeconds((s) => s + 1), 1000);
  };

  const stopRecording = (discard = false) => {
    discardRecordingRef.current = discard;
    if (recorderRef.current && recorderRef.current.state !== 'inactive') {
      recorderRef.current.stop();
    }
  };

  const formatDuration = (seconds: number) =>
    `${Math.floor(seconds / 60)}:${(seconds % 60).toString().padStart(2, '0')}`;

  return (
    <AppShell title={t('nav.companion')} noPadding>
      {/*
        Fill the viewport below the shell chrome:
        - mobile: top bar (~57px) + title bar (~61px) + fixed bottom nav (pb-20 = 80px on main)
        - desktop: title bar only (~65px); sidebar offset handled by the shell
      */}
      <div className="mx-auto flex h-[calc(100dvh-198px)] w-full max-w-4xl flex-col gap-3 px-4 py-4 sm:px-6 lg:h-[calc(100dvh-65px)]">
        {/* Controls */}
        <Card className="relative flex flex-wrap items-center gap-2 p-3">
          <button
            onClick={newChat}
            className="inline-flex h-9 items-center gap-1.5 rounded-lg bg-primary px-3 text-sm font-semibold text-primary-foreground transition hover:bg-primary/90"
          >
            <Plus className="h-4 w-4" aria-hidden="true" /> {t('chat.new')}
          </button>
          <button
            onClick={() => {
              setShowHistory((v) => !v);
              if (!showHistory) void fetchConversations();
            }}
            className={`inline-flex h-9 items-center gap-1.5 rounded-lg border px-3 text-sm font-medium transition hover:bg-accent ${
              showHistory ? 'bg-accent text-foreground' : 'bg-card text-foreground'
            }`}
          >
            <History className="h-4 w-4" aria-hidden="true" /> {t('chat.history')}
          </button>
          <select
            value={language}
            onChange={(e) => setLanguage(e.target.value)}
            className="h-9 rounded-lg border bg-background px-3 text-sm outline-none ring-primary/40 focus:ring-2"
          >
            <option value="en">English</option>
            <option value="uz">O&apos;zbekcha</option>
            <option value="ru">Русский</option>
          </select>
          <div className="flex-1" />
          {scopedDoc ? (
            <div className="flex items-center gap-1.5 rounded-full bg-primary/10 px-2.5 py-1 text-xs font-medium text-primary">
              <FileText className="h-3.5 w-3.5 shrink-0" aria-hidden="true" />
              <span className="max-w-[150px] truncate">{scopedDoc.title}</span>
              <button onClick={clearScope} aria-label="Use all documents" className="hover:text-primary/70">
                <X className="h-3.5 w-3.5" />
              </button>
            </div>
          ) : (
            <div className="hidden text-sm text-muted-foreground sm:block">
              {documents.length > 0 ? t('chat.documentsAvailable', { count: documents.length }) : t('chat.noDocuments')}
            </div>
          )}

          {loadError && (
            <p role="alert" className="w-full text-xs text-destructive">
              {loadError}
            </p>
          )}

          {showHistory && (
            <div className="absolute left-3 right-3 top-full z-20 mt-2 max-h-80 overflow-y-auto rounded-lg border bg-card p-2 shadow-lg">
              {conversations.length === 0 ? (
                <p className="px-2 py-6 text-center text-sm text-muted-foreground">{t('chat.noHistory')}</p>
              ) : (
                conversations.map((c) => (
                  <div
                    key={c.id}
                    onClick={() => loadConversation(c.id)}
                    className="group flex cursor-pointer items-center gap-2 rounded-md px-2 py-2 transition hover:bg-accent"
                  >
                    <div className="min-w-0 flex-1">
                      <div className="truncate text-sm font-medium text-foreground">
                        {c.title || t('chat.untitled')}
                      </div>
                      <div className="text-xs text-muted-foreground">
                        {formatDate(c.updated_at)} · {c.message_count}
                      </div>
                    </div>
                    <button
                      onClick={(e) => removeConversation(c.id, e)}
                      aria-label="Delete conversation"
                      className="rounded-md p-1.5 text-muted-foreground opacity-0 transition hover:bg-destructive/10 hover:text-destructive group-hover:opacity-100"
                    >
                      <Trash2 className="h-4 w-4" />
                    </button>
                  </div>
                ))
              )}
            </div>
          )}
        </Card>

        {/* Messages */}
        <div
          className="min-h-0 flex-1 space-y-4 overflow-y-auto"
          role="log"
          aria-label="Conversation"
        >
          {messages.length === 0 && (
            <div className="mt-8 flex flex-col items-center text-center text-muted-foreground sm:mt-14">
              <AnimatedLogo size={104} />
              <p className="mt-6 text-2xl font-semibold tracking-tight text-foreground">{t('chat.askTitle')}</p>
              <p className="mt-2 max-w-md text-sm leading-6">
                {t('chat.askHint')}
              </p>
            </div>
          )}
          {messages.map((msg, i) => (
            <div key={i} className={`flex ${msg.role === 'user' ? 'justify-end' : 'justify-start'}`}>
              <div className={`${
                msg.role === 'user' ? 'max-w-[85%]' : 'max-w-[85%] lg:max-w-[42rem]'
              } rounded-xl p-4 ${
                msg.role === 'user'
                  ? 'bg-primary text-primary-foreground'
                  : 'border bg-card text-card-foreground shadow-sm'
              }`}>
                {msg.role === 'assistant' ? (
                  <MarkdownMessage content={msg.content} />
                ) : (
                  <>
                    {msg.voice && (
                      <p className="mb-1 flex items-center gap-1 text-xs text-primary-foreground/70">
                        <Mic className="h-3 w-3" aria-hidden="true" /> Voice message
                      </p>
                    )}
                    <p className="whitespace-pre-wrap">{msg.content}</p>
                  </>
                )}
                {msg.citations && msg.citations.length > 0 && (
                  <div className="mt-3 border-t pt-3">
                    <p className="mb-1.5 text-xs font-medium text-muted-foreground">{t('chat.sources')}</p>
                    <div className="flex flex-wrap gap-1.5">
                      {msg.citations.map((c, j) => (
                        <span
                          key={j}
                          className="inline-flex items-center gap-1 rounded-full bg-primary/10 px-2.5 py-1 text-xs font-medium text-primary"
                        >
                          <span className="opacity-70">[{j + 1}]</span>
                          {c.document_title}
                          {c.page_number ? ` · p.${c.page_number}` : ''}
                        </span>
                      ))}
                    </div>
                  </div>
                )}
                {msg.role === 'assistant' && msg.content && !(streaming && i === messages.length - 1) && (
                  <div className="mt-2 flex justify-end gap-1">
                    {messages[i - 1]?.role === 'user' && (
                      <Link
                        href={`/quizzes/generate?topic=${encodeURIComponent(
                          messages[i - 1].content.slice(0, 100)
                        )}`}
                        title="Turn this into a quiz"
                        className="inline-flex items-center gap-1 rounded-md px-2 py-1 text-xs font-medium text-muted-foreground transition hover:bg-accent hover:text-foreground"
                      >
                        <BookOpenCheck className="h-3.5 w-3.5" aria-hidden="true" /> {t('chat.quizThis')}
                      </Link>
                    )}
                    <button
                      onClick={() => copyMessage(msg.content, i)}
                      title="Copy answer"
                      className="inline-flex items-center gap-1 rounded-md px-2 py-1 text-xs font-medium text-muted-foreground transition hover:bg-accent hover:text-foreground"
                    >
                      {copiedIndex === i ? (
                        <>
                          <Check className="h-3.5 w-3.5" aria-hidden="true" /> {t('chat.copied')}
                        </>
                      ) : (
                        <>
                          <Copy className="h-3.5 w-3.5" aria-hidden="true" /> {t('chat.copy')}
                        </>
                      )}
                    </button>
                  </div>
                )}
              </div>
            </div>
          ))}
          {loading && (
            <div className="flex justify-start">
              <div
                className="rounded-xl border bg-card p-4 shadow-sm"
                role="status"
                aria-label="AI Companion is thinking"
              >
                <div className="flex space-x-2" aria-hidden="true">
                  <div className="h-2 w-2 animate-bounce rounded-full bg-muted-foreground/60" />
                  <div className="h-2 w-2 animate-bounce rounded-full bg-muted-foreground/60" style={{ animationDelay: '0.1s' }} />
                  <div className="h-2 w-2 animate-bounce rounded-full bg-muted-foreground/60" style={{ animationDelay: '0.2s' }} />
                </div>
              </div>
            </div>
          )}
          <div ref={messagesEndRef} />
        </div>

        {/* Input */}
        <Card className="p-3 sm:p-4">
          {voiceError && (
            <p className="mb-2 text-xs text-destructive">{voiceError}</p>
          )}
          <input
            ref={fileInputRef}
            type="file"
            accept=".pdf,.docx,.txt,.md"
            className="hidden"
            onChange={handleUpload}
          />
          <div className="flex items-center gap-2">
            <button
              onClick={() => fileInputRef.current?.click()}
              disabled={streaming || uploading || recording || transcribing}
              title={t('chat.attach')}
              className="flex h-12 w-12 shrink-0 items-center justify-center rounded-lg bg-muted text-muted-foreground transition-colors hover:bg-muted/80 hover:text-foreground disabled:opacity-50"
            >
              {uploading ? (
                <Loader2 className="h-5 w-5 animate-spin" aria-label="Uploading file" />
              ) : (
                <Paperclip className="h-5 w-5" aria-label="Attach a file" />
              )}
            </button>
            {recording ? (
              <div className="flex flex-1 items-center gap-3 rounded-lg border border-destructive/40 bg-destructive/10 px-4 py-3">
                <span className="h-3 w-3 animate-pulse rounded-full bg-destructive" />
                <span className="text-sm font-medium text-destructive">
                  {t('chat.recording')} {formatDuration(recordSeconds)}
                </span>
                <div className="flex-1" />
                <button
                  onClick={() => stopRecording(true)}
                  className="px-3 py-1 text-sm text-muted-foreground hover:text-foreground"
                  title="Cancel recording"
                >
                  {t('chat.cancel')}
                </button>
              </div>
            ) : (
              <input
                type="text"
                value={input}
                onChange={(e) => setInput(e.target.value)}
                onKeyDown={(e) => e.key === 'Enter' && handleSend()}
                placeholder={
                  uploading
                    ? t('chat.processing')
                    : transcribing
                    ? t('chat.transcribing')
                    : scopedDoc
                    ? `Ask about ${scopedDoc.title}…`
                    : t('chat.placeholder')
                }
                disabled={transcribing || uploading}
                className="h-12 flex-1 rounded-lg border bg-background px-4 text-sm outline-none ring-primary/40 focus:ring-2 disabled:opacity-60"
              />
            )}
            <button
              onClick={recording ? () => stopRecording() : startRecording}
              disabled={streaming || transcribing}
              title={recording ? 'Stop and send' : 'Record a voice message'}
              className={`flex h-12 w-12 shrink-0 items-center justify-center rounded-lg transition-colors disabled:opacity-50 ${
                recording
                  ? 'bg-destructive text-destructive-foreground hover:bg-destructive/90'
                  : 'bg-muted text-muted-foreground hover:bg-muted/80 hover:text-foreground'
              }`}
            >
              {recording ? (
                <svg className="h-5 w-5" fill="currentColor" viewBox="0 0 20 20" aria-label="Stop recording">
                  <rect x="5" y="5" width="10" height="10" rx="1.5" />
                </svg>
              ) : transcribing ? (
                <svg className="h-5 w-5 animate-spin" fill="none" viewBox="0 0 24 24" aria-label="Transcribing">
                  <circle className="opacity-25" cx="12" cy="12" r="10" stroke="currentColor" strokeWidth="4" />
                  <path className="opacity-75" fill="currentColor" d="M4 12a8 8 0 018-8V0C5.373 0 0 5.373 0 12h4z" />
                </svg>
              ) : (
                <svg className="h-5 w-5" fill="currentColor" viewBox="0 0 20 20" aria-label="Record voice message">
                  <path d="M10 12a3 3 0 003-3V5a3 3 0 10-6 0v4a3 3 0 003 3z" />
                  <path d="M5 9a1 1 0 10-2 0 7 7 0 006 6.93V18H7a1 1 0 100 2h6a1 1 0 100-2h-2v-2.07A7 7 0 0017 9a1 1 0 10-2 0 5 5 0 01-10 0z" />
                </svg>
              )}
            </button>
            {streaming ? (
              <button
                onClick={stopGenerating}
                title="Stop generating"
                className="inline-flex h-12 items-center justify-center gap-1.5 rounded-lg border bg-card px-5 text-sm font-medium text-foreground shadow-sm transition hover:bg-accent"
              >
                <Square className="h-3.5 w-3.5 fill-current" aria-hidden="true" />
                {t('chat.stop')}
              </button>
            ) : (
              <button
                onClick={handleSend}
                disabled={recording || transcribing || !input.trim()}
                className="inline-flex h-12 items-center justify-center rounded-lg bg-primary px-6 text-sm font-medium text-primary-foreground shadow-sm transition hover:bg-primary/90 disabled:cursor-not-allowed disabled:opacity-50"
              >
                {t('chat.send')}
              </button>
            )}
          </div>
        </Card>
      </div>
    </AppShell>
  );
}
