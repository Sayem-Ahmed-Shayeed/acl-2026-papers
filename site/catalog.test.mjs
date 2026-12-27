import test from 'node:test';
import assert from 'node:assert/strict';
import { filterPapers, paginatePapers } from './catalog.mjs';

const papers = [
  { title: 'A Language Model Paper', track: 'long' },
  { title: 'Short Notes on Parsing', track: 'short' },
  { title: 'Another Long Study', track: 'long' },
];

test('track filter keeps only the selected paper type', () => {
  assert.deepEqual(filterPapers(papers, { track: 'short' }), [papers[1]]);
});

test('empty filters show every paper', () => {
  assert.deepEqual(filterPapers(papers), papers);
});

test('pagination returns only the requested slice', () => {
  const records = Array.from({ length: 55 }, (_, index) => ({ id: index + 1 }));
  assert.deepEqual(paginatePapers(records, 1, 50), records.slice(0, 50));
  assert.deepEqual(paginatePapers(records, 2, 50), records.slice(50));
});
