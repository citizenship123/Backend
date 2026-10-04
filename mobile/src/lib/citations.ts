export type Citation = { document_title: string; page_number?: number };

export function parseCitations(value: unknown): Citation[] {
  if (typeof value === 'string') {
    try { value = JSON.parse(value); }
    catch { return []; }
  }
  if (!Array.isArray(value)) return [];
  return value.filter((item): item is Citation =>
    item !== null && typeof item === 'object' && typeof item.document_title === 'string'
  ).map((item) => ({
    document_title: item.document_title,
    ...(typeof item.page_number === 'number' ? { page_number: item.page_number } : {}),
  }));
}
