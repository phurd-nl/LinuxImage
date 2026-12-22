'use strict';
const DEFAULTS = { width: 600, height: 500, remember: false }; // keep in step with content.js
const $ = (id) => document.getElementById(id);

function show(v) {
  $('width').value = v.width;
  $('height').value = v.height;
  $('remember').checked = v.remember;
}

async function save(v) {
  // Clearing the last size makes a newly saved size apply to the next window.
  await chrome.storage.local.set({ ...v, last: null });
  $('status').textContent = 'Saved. New pop-outs will use this size.';
}

chrome.storage.local.get(DEFAULTS).then(show);
$('form').addEventListener('input', () => { $('status').textContent = ''; });
$('form').addEventListener('submit', (e) => {
  e.preventDefault();
  save({ width: $('width').valueAsNumber, height: $('height').valueAsNumber, remember: $('remember').checked });
});
$('reset').addEventListener('click', () => { show(DEFAULTS); save(DEFAULTS); });
