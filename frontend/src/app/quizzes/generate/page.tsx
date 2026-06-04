'use client';

import { useState, useEffect } from 'react';
import { useRouter } from 'next/navigation';
import Link from 'next/link';

interface Document {
  id: number;
  title: string;
  status: string;
}

export default function GenerateQuizPage() {
  const router = useRouter();
  const [documents, setDocuments] = useState<Document[]>([]);
  const [selectedDocIds, setSelectedDocIds] = useState<number[]>([]);
  const [numQuestions, setNumQuestions] = useState(5);
  const [difficulty, setDifficulty] = useState('medium');
  const [language, setLanguage] = useState('en');
  const [questionTypes, setQuestionTypes] = useState<string[]>(['mcq', 'short_answer']);
  const [topic, setTopic] = useState('');
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState('');

  useEffect(() => {
    const token = localStorage.getItem('access_token');
    if (!token) { router.push('/login'); return; }
    fetchDocuments();
  }, [router]);

  const fetchDocuments = async () => {
    const token = localStorage.getItem('access_token');
    const apiUrl = process.env.NEXT_PUBLIC_API_URL || 'http://localhost:8000/api/v1';
    try {
      const res = await fetch(`${apiUrl}/documents?limit=100`, { headers: { Authorization: `Bearer ${token}` } });
      if (res.ok) setDocuments((await res.json()).filter((d: Document) => d.status === 'completed'));
    } catch {}
  };

  const toggleDoc = (id: number) => {
    setSelectedDocIds(prev => prev.includes(id) ? prev.filter(i => i !== id) : [...prev, id]);
  };

  const toggleQuestionType = (type: string) => {
    setQuestionTypes(prev => prev.includes(type) ? prev.filter(t => t !== type) : [...prev, type]);
  };

  const handleGenerate = async () => {
    if (selectedDocIds.length === 0) { setError('Select at least one document'); return; }
    if (questionTypes.length === 0) { setError('Select at least one question type'); return; }

    setLoading(true);
    setError('');
    const token = localStorage.getItem('access_token');
    const apiUrl = process.env.NEXT_PUBLIC_API_URL || 'http://localhost:8000/api/v1';

    try {
      const res = await fetch(`${apiUrl}/quizzes/generate`, {
        method: 'POST',
        headers: { 'Content-Type': 'application/json', Authorization: `Bearer ${token}` },
        body: JSON.stringify({
          document_ids: selectedDocIds,
          num_questions: numQuestions,
          difficulty,
          question_types: questionTypes,
          topic: topic || undefined,
          language,
        }),
      });
      if (!res.ok) {
        const data = await res.json();
        throw new Error(data.detail || 'Failed to generate quiz');
      }
      const data = await res.json();
      router.push(`/dashboard`);
    } catch (err) {
      setError(err instanceof Error ? err.message : 'Failed to generate quiz');
      setLoading(false);
    }
  };

  return (
    <div className="min-h-screen bg-gray-50 dark:bg-gray-900">
      <header className="bg-white dark:bg-gray-800 shadow">
        <div className="max-w-7xl mx-auto px-4 sm:px-6 lg:px-8 flex justify-between h-16 items-center">
          <Link href="/" className="text-2xl font-bold text-blue-600">Ilm AI</Link>
          <Link href="/dashboard" className="text-sm text-gray-500">Dashboard</Link>
        </div>
      </header>
      <main className="max-w-2xl mx-auto px-4 py-12">
        <h1 className="text-2xl font-bold text-gray-900 dark:text-white mb-8">Generate Quiz</h1>
        <div className="bg-white dark:bg-gray-800 rounded-lg shadow p-6 space-y-6">
          {error && <div className="p-3 text-sm text-red-600 bg-red-50 dark:bg-red-900/20 rounded-lg">{error}</div>}

          {/* Document Selection */}
          <div>
            <label className="block text-sm font-medium text-gray-700 dark:text-gray-300 mb-2">Select Documents</label>
            {documents.length === 0 ? (
              <p className="text-sm text-gray-500">No processed documents available. Upload documents first.</p>
            ) : (
              <div className="space-y-2 max-h-48 overflow-y-auto">
                {documents.map(doc => (
                  <label key={doc.id} className="flex items-center space-x-3 p-2 hover:bg-gray-50 dark:hover:bg-gray-700 rounded">
                    <input
                      type="checkbox"
                      checked={selectedDocIds.includes(doc.id)}
                      onChange={() => toggleDoc(doc.id)}
                      className="rounded"
                    />
                    <span className="text-sm text-gray-700 dark:text-gray-300">{doc.title}</span>
                  </label>
                ))}
              </div>
            )}
          </div>

          {/* Number of Questions */}
          <div>
            <label className="block text-sm font-medium text-gray-700 dark:text-gray-300 mb-2">Number of Questions</label>
            <input type="range" min={1} max={20} value={numQuestions} onChange={e => setNumQuestions(Number(e.target.value))}
              className="w-full" />
            <span className="text-sm text-gray-500">{numQuestions} questions</span>
          </div>

          {/* Difficulty */}
          <div>
            <label className="block text-sm font-medium text-gray-700 dark:text-gray-300 mb-2">Difficulty</label>
            <div className="flex gap-3">
              {['easy', 'medium', 'hard'].map(d => (
                <button key={d} onClick={() => setDifficulty(d)}
                  className={`px-4 py-2 rounded-lg capitalize ${difficulty === d ? 'bg-blue-600 text-white' : 'bg-gray-100 dark:bg-gray-700'}`}>
                  {d}
                </button>
              ))}
            </div>
          </div>

          {/* Question Types */}
          <div>
            <label className="block text-sm font-medium text-gray-700 dark:text-gray-300 mb-2">Question Types</label>
            <div className="flex flex-wrap gap-2">
              {[
                { value: 'mcq', label: 'Multiple Choice' },
                { value: 'short_answer', label: 'Short Answer' },
                { value: 'true_false', label: 'True/False' },
                { value: 'fill_blank', label: 'Fill in Blank' },
              ].map(t => (
                <button key={t.value} onClick={() => toggleQuestionType(t.value)}
                  className={`px-3 py-1 rounded-lg text-sm ${questionTypes.includes(t.value) ? 'bg-green-600 text-white' : 'bg-gray-100 dark:bg-gray-700'}`}>
                  {t.label}
                </button>
              ))}
            </div>
          </div>

          {/* Language */}
          <div>
            <label className="block text-sm font-medium text-gray-700 dark:text-gray-300 mb-2">Language</label>
            <select value={language} onChange={e => setLanguage(e.target.value)}
              className="px-3 py-2 border rounded-md dark:bg-gray-700 dark:text-white">
              <option value="en">English</option>
              <option value="uz">O'zbekcha</option>
              <option value="ru">Русский</option>
            </select>
          </div>

          {/* Topic */}
          <div>
            <label className="block text-sm font-medium text-gray-700 dark:text-gray-300 mb-2">Topic (optional)</label>
            <input type="text" value={topic} onChange={e => setTopic(e.target.value)}
              placeholder="Focus on specific topic"
              className="w-full px-3 py-2 border border-gray-300 dark:border-gray-600 rounded-md dark:bg-gray-700 dark:text-white" />
          </div>

          <button onClick={handleGenerate} disabled={loading}
            className="w-full py-3 px-4 bg-green-600 text-white rounded-lg hover:bg-green-700 disabled:opacity-50 transition-colors">
            {loading ? 'Generating...' : 'Generate Quiz'}
          </button>
        </div>
      </main>
    </div>
  );
}