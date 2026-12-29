'use strict';

(() => {
  const previous = document.querySelector('.game-switch [aria-keyshortcuts="ArrowLeft"]');
  const next = document.querySelector('.game-switch [aria-keyshortcuts="ArrowRight"]');
  if (!previous || !next) return;
  const pagePath = url => url && new URL(url).pathname.replace(/\/$/, '/index.html');
  const before = pagePath(previous.href);
  const after = pagePath(next.href);
  window.addEventListener('pageswap', event => {
    const to = pagePath(event.activation?.entry?.url);
    if (to !== before && to !== after) event.viewTransition?.skipTransition();
  });
  const setDirection = () => {
    const from = pagePath(window.navigation?.activation?.from?.url);
    document.documentElement.dataset.slide = from === after ? 'back' : 'forward';
  };
  setDirection();
  window.addEventListener('pagereveal', setDirection);
  const busy = target => document.querySelector('dialog[open]') ||
    target.closest('input,select,textarea,video,[contenteditable],dialog');

  document.addEventListener('keydown', event => {
    if (!['ArrowLeft', 'ArrowRight'].includes(event.key) || event.defaultPrevented || event.repeat || event.altKey ||
        event.ctrlKey || event.metaKey || event.shiftKey || busy(event.target)) return;
    event.preventDefault();
    (event.key === 'ArrowLeft' ? previous : next).click();
  });

  // The browser handles vertical scrolling and pinch zoom. Switch only after
  // a deliberate horizontal swipe, or a mouse drag across the banner.
  let start = null;
  document.addEventListener('pointerdown', event => {
    start = null;
    if (!event.isPrimary || event.button !== 0 || busy(event.target)) return;
    if (event.pointerType === 'mouse' &&
        (!event.target.closest('.hero,.lab-hero,.metro-hero') || event.target.closest('button,a:not(.lab-art,.metro-art)'))) return;
    start = event;
  });
  document.addEventListener('pointercancel', () => { start = null });
  document.addEventListener('pointerup', event => {
    const origin = start;
    start = null;
    if (!origin || event.pointerId !== origin.pointerId || busy(event.target)) return;
    const dx = event.clientX - origin.clientX;
    const dy = Math.abs(event.clientY - origin.clientY);
    if (Math.abs(dx) < Math.min(95, innerWidth * .18) || Math.abs(dx) < dy * 1.65) return;
    // A native click can follow the swipe over a download or play link.
    const cancel = e => {
      e.preventDefault();
      e.stopImmediatePropagation();
    };
    document.addEventListener('click', cancel, {capture:true, once:true});
    setTimeout(() => document.removeEventListener('click', cancel, true), 400);
    location.assign(dx < 0 ? next.href : previous.href);
  });
})();
