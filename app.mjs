import { filterPapers, paginatePapers } from './catalog.mjs';

const list = document.querySelector('#paper-list');
const count = document.querySelector('#result-count');
const empty = document.querySelector('#empty-state');
const error = document.querySelector('#load-error');
const pagination = document.querySelector('#pagination');
const pageLabel = document.querySelector('#page-label');
const previous = document.querySelector('#previous-page');
const next = document.querySelector('#next-page');
const filterButtons = [...document.querySelectorAll('[data-track]')];
const pageSize = 40;
let papers = [];
let track = 'all';
let page = 1;

function link(label, href) {
  const anchor = document.createElement('a');
  anchor.textContent = label;
  anchor.href = href;
  anchor.target = '_blank';
  anchor.rel = 'noopener noreferrer';
  return anchor;
}

function render() {
  const matches = filterPapers(papers, { track });
  const pageCount = Math.ceil(matches.length / pageSize);
  page = Math.min(page, Math.max(1, pageCount));
  const visible = paginatePapers(matches, page, pageSize);
  const rows = document.createDocumentFragment();

  for (const paper of visible) {
    const item = document.createElement('li');
    item.className = 'paper-row';

    const details = document.createElement('div');
    details.className = 'paper-details';
    details.append(link(paper.title, `https://aclanthology.org/${paper.id}/`));

    const metadata = document.createElement('p');
    metadata.className = 'paper-meta';
    metadata.textContent = `${paper.track === 'long' ? 'Long paper' : 'Short paper'}  /  ${paper.id}`;
    details.append(metadata);

    const actions = document.createElement('div');
    actions.className = 'paper-actions';
    actions.append(
      link('PDF', `https://aclanthology.org/${paper.id}.pdf`),
      link('DOI', `https://doi.org/10.18653/v1/${paper.id}`),
    );

    item.append(details, actions);
    rows.append(item);
  }

  list.replaceChildren(rows);
  empty.hidden = matches.length !== 0;
  pagination.hidden = pageCount <= 1;
  previous.disabled = page <= 1;
  next.disabled = page >= pageCount;
  pageLabel.textContent = `Page ${page} of ${pageCount}`;
  const first = matches.length ? (page - 1) * pageSize + 1 : 0;
  count.textContent = `Showing ${first.toLocaleString()}–${Math.min(page * pageSize, matches.length).toLocaleString()} of ${matches.length.toLocaleString()} papers`;
}

for (const [button, offset] of [[previous, -1], [next, 1]]) {
  button.addEventListener('click', () => {
    page += offset;
    render();
    document.querySelector('#catalog-heading').focus();
  });
}
for (const button of filterButtons) {
  button.addEventListener('click', () => {
    track = button.dataset.track;
    page = 1;
    for (const choice of filterButtons) choice.setAttribute('aria-pressed', String(choice === button));
    render();
  });
}

try {
  const response = await fetch('./papers.json');
  if (!response.ok) throw new Error(`Catalog request failed: ${response.status}`);
  papers = await response.json();
  render();
} catch {
  count.hidden = true;
  pagination.hidden = true;
  error.hidden = false;
}
