import assert from 'node:assert/strict';
import test from 'node:test';
import { parseCitations } from './citations.ts';

test('keeps only valid source titles from live and saved messages', () => {
  const source = [{ document_title: 'Notes', page_number: 2 }, { bad: true }, null];
  assert.deepEqual(parseCitations(source), [{ document_title: 'Notes', page_number: 2 }]);
  assert.deepEqual(parseCitations(JSON.stringify(source)), [{ document_title: 'Notes', page_number: 2 }]);
  assert.deepEqual(parseCitations('{broken'), []);
});
