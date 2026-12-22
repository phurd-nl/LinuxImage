// Teams Chat Pop-out
// Opens a Teams chat in its own compact window: hover a chat and click the
// arrow, or double-click it. Runs only on the Teams web addresses listed in
// manifest.json. Makes no network requests of its own; it stores only the window
// size settings, in this extension's own storage.
(function () {
  'use strict';

  const DEFAULTS = { width: 600, height: 500, remember: false, last: null };
  let settings = { ...DEFAULTS };
  chrome.storage.local.get(DEFAULTS).then((v) => { settings = v; });
  chrome.storage.onChanged.addListener((changes, area) => {
    if (area !== 'local') return;
    for (const [k, c] of Object.entries(changes)) settings[k] = c.newValue ?? DEFAULTS[k];
  });

  // Inside a pop-out: match the title bar to the page and, if turned on, remember the size.
  if (location.pathname.startsWith('/embed-client')) {
    if (window.top !== window) return;
    const paint = () => {
      let color = '';
      for (const el of [document.elementFromPoint(innerWidth / 2, 4), document.body, document.documentElement]) {
        for (let n = el; n && !color; n = n.parentElement) {
          const c = getComputedStyle(n).backgroundColor;
          if (/^rgb\(/.test(c)) color = c;
        }
        if (color) break;
      }
      if (!color) return;
      let metas = document.querySelectorAll('meta[name="theme-color"]');
      if (!metas.length) {
        const m = document.createElement('meta');
        m.name = 'theme-color';
        document.head.appendChild(m);
        metas = [m];
      }
      for (const m of metas) {
        if (m.media) m.removeAttribute('media');
        if (m.content !== color) m.content = color;
      }
    };
    paint();
    setInterval(paint, 2000); // follows Teams' light/dark setting
    let timer;
    addEventListener('resize', () => {
      clearTimeout(timer);
      timer = setTimeout(() => {
        if (!settings.remember || !chrome.runtime?.id) return;
        chrome.storage.local.set({ last: [innerWidth, innerHeight] });
      }, 500);
    });
    return;
  }

  const ID = /19:[A-Za-z0-9_.-]+@(?:unq\.gbl\.spaces|thread\.(?:v2|skype))/;
  const ROW = '[role="treeitem"],[role="listitem"],[role="option"],[id*="chat-list-item"]';

  function popOutSize() {
    const { width, height, remember, last } = settings;
    return remember && last && last[0] >= 300 && last[1] >= 300 ? last : [width, height];
  }

  function idIn(el) {
    for (const a of el.attributes) {
      let v = a.value;
      if (v.includes('%')) { try { v = decodeURIComponent(v); } catch (e) { /* keep raw */ } }
      const m = v.match(ID);
      if (m) return m[0];
    }
    return null;
  }

  // The chat row under an element, or null. Tall elements are folders or messages.
  function findRow(node) {
    let el = node instanceof Element ? node.closest(ROW) : null;
    while (el) {
      const h = el.getBoundingClientRect().height;
      if (h > 0 && h <= 110) {
        let id = idIn(el);
        if (!id) for (const c of el.querySelectorAll('*')) if ((id = idIn(c))) break;
        if (id) return { el, id };
      }
      el = el.parentElement && el.parentElement.closest(ROW);
    }
    return null;
  }

  function popOut(id) {
    const [width, height] = popOutSize();
    const url = location.origin + '/embed-client/chats/' + id + '/view?layout=singlePane';
    const w = window.open(url, 'chat_' + id.replace(/\W/g, '_'),
      'popup=yes,width=' + width + ',height=' + height);
    if (w) w.focus();
    else alert('Chrome blocked the chat window. Allow pop-ups for Teams and try again.');
  }

  const btn = document.createElement('button');
  btn.id = 'teams-popout-button';
  btn.type = 'button';
  btn.textContent = '\u2197';
  btn.title = 'Open chat in its own window';
  btn.setAttribute('aria-label', btn.title);
  Object.assign(btn.style, {
    position: 'fixed', display: 'none', zIndex: '2147483647', width: '24px', height: '24px',
    padding: '0', border: '0', borderRadius: '6px', background: '#5b5fc7', color: '#fff',
    font: '16px/24px sans-serif', textAlign: 'center', cursor: 'pointer',
  });
  let current = null;
  const hide = () => { btn.style.display = 'none'; current = null; };

  document.addEventListener('mouseover', (e) => {
    if (e.target === btn) return;
    const row = findRow(e.target);
    if (!row) return hide();
    current = row.id;
    const r = row.el.getBoundingClientRect();
    btn.style.left = Math.max(0, r.left + 2) + 'px';
    btn.style.top = r.top + (r.height - 24) / 2 + 'px';
    btn.style.display = 'block';
    if (!btn.isConnected) document.body.appendChild(btn);
  }, true);
  document.addEventListener('scroll', hide, true);
  document.addEventListener('mouseleave', hide);

  btn.addEventListener('click', (e) => {
    e.preventDefault();
    e.stopPropagation();
    if (current) popOut(current);
  });
  document.addEventListener('dblclick', (e) => {
    if (e.target === btn) return;
    const row = findRow(e.target);
    if (row) popOut(row.id);
  }, true);
})();
