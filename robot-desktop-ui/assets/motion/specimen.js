'use strict';

// This UI sample uses the Studio renderer for interruptible springs and native disclosure behavior
const root = document.documentElement;
const workspace = document.querySelector('#workspace');
const content = document.querySelector('#content');
const draft = document.querySelector('#draft');
const historyView = document.querySelector('#history-template').content.firstElementChild.cloneNode(true);
const angle = document.querySelector('#angle');
const note = document.querySelector('#note');
const tabs = [...workspace.querySelectorAll('[data-view]')];
const motion = window.serialArmStudio;
const views = {draft, history: historyView};
let activeView = 'draft';
const samples = [{angle: 15, note: '初始位置'}];

function renderHistory() {
  const list = historyView.querySelector('tbody');
  list.replaceChildren();
  for (let index = samples.length - 1; index >= 0; index--) {
    const row = list.insertRow();
    const sample = samples[index];
    for (const value of [String(index + 1).padStart(2, '0'), sample.angle.toFixed(1) + '°', sample.note || '—']) {
      row.insertCell().textContent = value;
    }
  }
}

for (const tab of tabs) {
  tab.addEventListener('click', () => {
    const view = tab.dataset.view;
    if (view === activeView) return;
    motion.prepareContentChange(workspace, view, activeView);
    if (view === 'history') renderHistory();
    content.replaceChildren(views[view]);
    content.setAttribute('aria-labelledby', tab.id);
    for (const item of tabs) {
      if (item === tab) item.setAttribute('aria-current', 'page');
      else item.removeAttribute('aria-current');
    }
    activeView = view;
    motion.finishContentChange(workspace, view);
  });
}
motion.finishContentChange(workspace, activeView);

angle.addEventListener('input', () => {
  document.querySelector('#readout').value = Number(angle.value).toFixed(1) + '°';
  angle.style.setProperty('--fill', ((Number(angle.value) + 90) / 180 * 100) + '%');
});

document.querySelector('#save').addEventListener('click', () => {
  samples.push({angle: Number(angle.value), note: note.value.trim()});
  document.querySelector('#saved').textContent = '已记录样本 ' + String(samples.length).padStart(2, '0');
});

const reduction = document.querySelector('#reduce');
const systemReduction = matchMedia('(prefers-reduced-motion: reduce)');
let reduceByChoice = false;
function syncReduction() {
  reduction.checked = systemReduction.matches || reduceByChoice;
  reduction.disabled = systemReduction.matches;
  root.dataset.reduceMotion = String(reduceByChoice);
}
reduction.addEventListener('change', () => {
  reduceByChoice = reduction.checked;
  syncReduction();
});
systemReduction.addEventListener('change', syncReduction);
syncReduction();
document.querySelector('#dark').addEventListener('change', event => {
  root.dataset.theme = event.currentTarget.checked ? 'dark' : 'light';
});
