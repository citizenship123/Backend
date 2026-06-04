'use client';

import { useState, useEffect } from 'react';
import { useRouter } from 'next/navigation';
import Link from 'next/link';

export default function GenerateLearningPlanPage() {
  const router = useRouter();
  const [documents, setDocuments] = useState<Array<{ id: number; title: string }>>([]);
  const [selectedDocIds, setSelectedDocIds] = useState<number[]>([]);
  const [totalDays, setTotalDays] = useState(30);
  const [hoursPerDay, setHoursPerDay] = useState(2);
  const [title, setTitle] = useState('');
  const [description, setDescription] = useState('');
  const [focusAreas, setFocusAreas] = useState('');
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState('');
  const [success, setSuccess] = useState(false);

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
      if (res.ok) setDocuments(await res.json());
    } catch {}
  };

  const toggleDoc = (id: number) => {
    setSelectedDocIds(prev => prev.includes(id) ? prev.filter(i => i !== id) : [...prev, id]);
  };

  const handleGenerate = async () => {
    setLoading(true);
    setError('');
    const token = localStorage.getItem('access_token');
    const apiUrl = process.env.NEXT_PUBLIC_API_URL || 'http://localhost:8000/api/v1';

    try {
      const body: any = { total_days: totalDays, hours_per_day: hoursPerDay };
      if (title) body.title = title;
      if (description) body.description = description;
      if (selectedDocIds.length > 0) body.document_ids = selectedDocIds;
      if (focusAreas) body.focus_areas = focusAreas.split(',').map(s => s.trim());

      const res = await fetch(`${apiUrl}/learning/plans/generate`, {
        method: 'POST',
        headers: { 'Content-Type': 'application/json', Authorization: `Bearer ${token}` },
        body: JSON.stringify(body),
      });
      if (!res.ok) throw new Error((await res.json()).detail || 'Failed');
      setSuccess(true);
      setTimeout(() => router.push('/dashboard'), 2000);
    } catch (err) {
      setError(err instanceof Error ? err.message : 'Failed to generate plan');
    } finally {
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
        <h1 className="text-2xl font-bold text-gray-900 dark:text-white mb-8">Generate Learning Plan</h1>
        <div className="bg-white dark:bg-gray-800 rounded-lg shadow p-6 space-y-6">
          {error && <div className="p-3 text-sm text-red-600 bg-red-50 dark:bg-red-900/20 rounded-lg">{error}</div>}
          {success && <div className="p-3 text-sm text-green-600 bg-green-50 dark:bg-green-900/20 rounded-lg">Plan created! Redirecting...</div>}

          <div>
            <label className="block text-sm font-medium text-gray-700 dark:text-gray-300 mb-2">Title</label>
            <input type="text" value={title} onChange={e => setTitle(e.target.value)} placeholder="Plan title"
              className="w-full px-3 py-2 border rounded-md dark:bg-gray-700 dark:text-white" />
          </div>
          <div>
            <label className="block text-sm font-medium text-gray-700 dark:text-gray-300 mb-2">Description</label>
            <textarea value={description} onChange={e => setDescription(e.target.value)} placeholder="What do you want to learn?"
              rows={3} className="w-full px-3 py-2 border rounded-md dark:bg-gray-700 dark:text-white" />
          </div>
          <div>
            <label className="block text-sm font-medium text-gray-700 dark:text-gray-300 mb-2">Total Days: {totalDays}</label>
            <input type="range" min={7} max={90} value={totalDays} onChange={e => setTotalDays(Number(e.target.value))} className="w-full" />
          </div>
          <div>
            <label className="block text-sm font-medium text-gray-700 dark:text-gray-300 mb-2">Hours Per Day: {hoursPerDay}</label>
            <input type="range" min={1} max={8} step={0.5} value={hoursPerDay} onChange={e => setHoursPerDay(Number(e.target.value))} className="w-full" />
          </div>
          <div>
            <label className="block text-sm font-medium text-gray-700 dark:text-gray-300 mb-2">Document Sources</label>
            {documents.length === 0 ? (
              <p className="text-sm text-gray-500">No documents available.</p>
            ) : (
              <div className="space-y-2 max-h-48 overflow-y-auto">
                {documents.map(doc => (
                  <label key={doc.id} className="flex items-center space-x-3 p-2 hover:bg-gray-50 dark:hover:bg-gray-700 rounded">
                    <input type="checkbox" checked={selectedDocIds.includes(doc.id)} onChange={() => toggleDoc(doc.id)} className="rounded" />
                    <span className="text-sm text-gray-700 dark:text-gray-300">{doc.title}</span>
                  </label>
                ))}
              </div>
            )}
          </div>
          <div>
            <label className="block text-sm font-medium text-gray-700 dark:text-gray-300 mb-2">Focus Areas (comma-separated)</label>
            <input type="text" value={focusAreas} onChange={e => setFocusAreas(e.target.value)}
              placeholder="e.g. chapter 1, formulas, review"
              className="w-full px-3 py-2 border rounded-md dark:bg-gray-700 dark:text-white" />
          </div>
          <button onClick={handleGenerate} disabled={loading}
            className="w-full py-3 px-4 bg-purple-600 text-white rounded-lg hover:bg-purple-700 disabled:opacity-50 transition-colors">
            {loading ? 'Generating Plan...' : 'Generate Learning Plan'}
          </button>
        </div>
      </main>
    </div>
  );
}