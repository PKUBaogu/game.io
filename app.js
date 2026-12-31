'use strict';
const get = selector => document.querySelector(selector);
const grid = get('.grid');
const cards = [...grid.querySelectorAll('.card')];
const viewer = get('#viewer');
const player = viewer.querySelector('video');
const guide = get('#guide');
const filter = get('#filter');
const search = get('#search');
const sort = get('#sort');
const nav = [...document.querySelectorAll('nav a.nav-link')];
const normalize = text => text.normalize('NFKC').toLowerCase();
const searchable = new Map(cards.map(card => [card, normalize([
  card.querySelector('h3').textContent,
  card.querySelector('time').textContent,
  card.querySelector('.info').textContent,
  card.dataset.keywords || '',
  ...[...card.querySelectorAll('.links a')].map(a => a.title + ' ' + a.textContent)
].join(' '))]));
let current = null;

function stopPreview() {
  if (!current) return;
  const video = current.querySelector('video');
  current.classList.remove('playing');
  video.pause();
  if (video.readyState) video.currentTime = 0;
  current = null;
}

function playPreview(card) {
  if (current === card || document.hidden || viewer.open || guide.open) return;
  stopPreview();
  current = card;
  const video = card.querySelector('video');
  if (!video.hasAttribute('src')) video.src = video.dataset.src;
  video.muted = true;
  video.play().then(() => {
    if (current === card && !video.paused) card.classList.add('playing');
  }).catch(() => {
    // A fast pointer exit can cancel the initial media request.
    if (current === card && video.paused) stopPreview();
  });
}

function showVersion(card, watch) {
  stopPreview();
  const version = card.dataset.version;
  const info = card.querySelector('.info');
  const title = watch ? info.querySelector('h4').firstChild.textContent.trim() : '选择下载方式';
  viewer.querySelector('h2').textContent = 'V' + version + ' · ' + title;
  viewer.classList.toggle('wide', watch);
  const body = viewer.querySelector('.dialog-body');
  body.replaceChildren();
  if (!watch) {
    const intro = document.createElement('p');
    intro.textContent = '含 19 名自定义球员，无预置存档。Windows 请完整解压到新目录，双击 BigHeadV' + version + '.exe。代码版使用 Python 3.11。';
    body.append(intro);
    const notes = info.querySelector('.release-link');
    if (notes) {
      const link = notes.cloneNode(true);
      link.firstChild.textContent = '从 V' + cards[cards.indexOf(card) + 1].dataset.version + ' 升级 · 迁移存档与设置 ';
      body.append(link);
    }
  }
  const web = card.querySelector('.webplay');
  if (web) body.append(web.cloneNode(true));
  body.append(card.querySelector('.links').cloneNode(true));
  if (card.querySelector('.mac')) {
    const help = guide.querySelector('.mac-help').cloneNode(true);
    help.querySelector('code').textContent = '~/Library/Application Support/BigHeadV' + version + (version === '7.0' ? '/' : '/Resources');
    if (watch) {
      const link = info.querySelector('.release-link').cloneNode(true);
      link.firstChild.textContent = '安装与迁移说明 ';
      link.removeAttribute('aria-label');
      help.replaceChildren('Mac 版未经 Apple 公证。', link);
    }
    body.append(help);
  }
  player.hidden = !watch;
  if (watch) {
    player.poster = card.querySelector('.preview img').src;
    player.src = card.querySelector('video').dataset.src;
    player.setAttribute('aria-label', '大头足球 V' + version + ' 对战实录');
  }
  viewer.showModal();
  viewer.scrollTop = 0;
  if (watch) player.play().catch(() => { /* Native controls remain available. */ });
}

const viewport = new IntersectionObserver(entries => {
  for (const entry of entries) {
    if (entry.isIntersecting) continue;
    const card = entry.target;
    if (current === card) stopPreview();
    const video = card.querySelector('video');
    // Release off-screen decoders on long visits, keeping the poster visible.
    if (video.hasAttribute('src')) {
      video.removeAttribute('src');
      video.load();
    }
  }
});
for (const card of cards) {
  const preview = card.querySelector('.preview');
  card.addEventListener('pointerenter', e => {
    if (e.pointerType !== 'touch') playPreview(card);
  });
  card.addEventListener('pointerleave', () => {
    if (current === card) stopPreview();
  });
  preview.addEventListener('focus', () => {
    if (preview.matches(':focus-visible')) playPreview(card);
  });
  preview.addEventListener('blur', () => {
    if (current === card && !card.matches(':hover')) stopPreview();
  });
  preview.addEventListener('click', () => showVersion(card, true));
  viewport.observe(card);
}

get('#watch').addEventListener('click', () => showVersion(cards[0], true));
get('#get-latest').addEventListener('click', e => {
  if (e.metaKey || e.ctrlKey || e.shiftKey || e.altKey) return;
  e.preventDefault();
  showVersion(cards[0], false);
});
get('#help').addEventListener('click', () => {
  stopPreview();
  guide.showModal();
  guide.scrollTop = 0;
});
for (const dialog of [viewer, guide]) {
  dialog.querySelector('.close').addEventListener('click', () => dialog.close());
  dialog.addEventListener('click', e => {
    if (e.target !== dialog) return;
    const box = dialog.getBoundingClientRect();
    if (e.clientX < box.left || e.clientX > box.right || e.clientY < box.top || e.clientY > box.bottom) dialog.close();
  });
}
viewer.addEventListener('close', () => {
  player.pause();
  player.removeAttribute('src');
  player.removeAttribute('poster');
  player.load();
});
function updateCards(event) {
  // A preview may already be playing when the last eager image finishes loading.
  if (event?.type !== 'pageshow') stopPreview();
  const items = sort.value === 'asc' ? [...cards].reverse() : cards;
  const terms = normalize(search.value.trim()).split(/\s+/);
  let count = 0;
  for (const card of items) {
    const inSeries = filter.value === 'all' || card.dataset.version.split('.')[0] === filter.value;
    card.hidden = !inSeries || !terms.every(term => searchable.get(card).includes(term));
    if (!card.hidden) count++;
  }
  if (current && current.hidden) stopPreview();
  if (grid.firstElementChild !== items[0]) grid.replaceChildren(...items);
  get('.count').textContent = count;
  get('.empty').hidden = count !== 0;
}
search.addEventListener('input', updateCards);
get('#reset-filter').addEventListener('click', () => {
  search.value = '';
  filter.value = 'all';
  updateCards();
  search.focus();
});
filter.addEventListener('change', updateCards);
sort.addEventListener('change', updateCards);
window.addEventListener('pageshow', updateCards);
function updateNav() {
  const inCatalog = get('#versions').getBoundingClientRect().top <= innerHeight * .35;
  nav[0].classList.toggle('active', !inCatalog);
  nav[1].classList.toggle('active', inCatalog);
}
window.addEventListener('scroll', updateNav, {passive:true});
updateNav();
document.addEventListener('visibilitychange', () => {
  if (document.hidden) {
    stopPreview();
    player.pause();
  } else if (current === null) {
    const hovered = cards.find(c => c.matches(':hover') && matchMedia('(hover:hover)').matches);
    if (hovered) playPreview(hovered);
  }
});

if (location.protocol === 'file:') {
  for (const button of document.querySelectorAll('a[href="play/"]')) button.href = 'play/index.html';
}
