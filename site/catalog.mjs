export function filterPapers(papers, { track = 'all' } = {}) {
  return track === 'all' ? papers : papers.filter((paper) => paper.track === track);
}

export function paginatePapers(papers, page, pageSize = 40) {
  const start = (Math.max(1, page) - 1) * pageSize;
  return papers.slice(start, start + pageSize);
}
