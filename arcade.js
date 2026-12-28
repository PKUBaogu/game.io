'use strict';

(() => {
  const next = document.querySelector('.game-switch a:not([aria-current])');
  const onLab = document.documentElement.dataset.game === 'lab';
  const key = onLab ? 'ArrowLeft' : 'ArrowRight';
  window.addEventListener('pageswap', event => {
    if (event.viewTransition && event.activation?.entry.url !== next.href) {
      event.viewTransition.skipTransition();
    }
  });
  const busy = target => document.querySelector('dialog[open]') ||
    target.closest('input,select,textarea,video,[contenteditable],dialog');

  document.addEventListener('keydown', event => {
    if (event.key !== key || event.defaultPrevented || event.repeat || event.altKey ||
        event.ctrlKey || event.metaKey || event.shiftKey || busy(event.target)) return;
    event.preventDefault();
    next.click();
  });

  // The browser handles vertical scrolling and pinch zoom. Switch only after
  // a deliberate horizontal swipe, or a mouse drag across the banner.
  let start = null;
  document.addEventListener('pointerdown', event => {
    start = null;
    if (!event.isPrimary || event.button !== 0 || busy(event.target)) return;
    if (event.pointerType === 'mouse' &&
        (!event.target.closest('.hero,.lab-hero') || event.target.closest('button,a:not(.lab-art)'))) return;
    start = event;
  });
  document.addEventListener('pointercancel', () => { start = null });
  document.addEventListener('pointerup', event => {
    const origin = start;
    start = null;
    if (!origin || event.pointerId !== origin.pointerId || busy(event.target)) return;
    const dx = (event.clientX - origin.clientX) * (onLab ? 1 : -1);
    const dy = Math.abs(event.clientY - origin.clientY);
    if (dx < Math.min(95, innerWidth * .18) || dx < dy * 1.65) return;
    // A native click can follow the swipe over a download or play link.
    const cancel = e => {
      e.preventDefault();
      e.stopImmediatePropagation();
    };
    document.addEventListener('click', cancel, {capture:true, once:true});
    setTimeout(() => document.removeEventListener('click', cancel, true), 400);
    location.assign(next.href);
  });
})();
