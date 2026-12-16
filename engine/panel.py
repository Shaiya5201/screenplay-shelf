# -*- coding: utf-8 -*-
"""剧本库管理页：上传、书单、删除。单页，无外部依赖。

只绑定本机回环地址；API 需要页面里自带的管理凭据并校验 Host/Origin。
"""
import base64
from datetime import datetime
import hmac
import os
import shutil

from starlette.applications import Starlette
from starlette.responses import HTMLResponse, JSONResponse
from starlette.routing import Route

from .library import validate_book

MAX_UPLOAD = 200 * 1024 * 1024


def _book_updated(path):
    """返回书目最后修改时间（本地 YYYY-MM-DD HH:MM）。目录书取内部文件最大 mtime。"""
    try:
        if os.path.isdir(path):
            latest = 0.0
            for root, _dirs, files in os.walk(path):
                for fn in files:
                    fp = os.path.join(root, fn)
                    if os.path.islink(fp):
                        continue
                    try:
                        mt = os.path.getmtime(fp)
                        if mt > latest:
                            latest = mt
                    except OSError:
                        pass
            if latest <= 0.0:
                latest = os.path.getmtime(path)
        else:
            latest = os.path.getmtime(path)
        return datetime.fromtimestamp(latest).strftime('%Y-%m-%d %H:%M')
    except OSError:
        return ''


def _valid_new_name(raw):
    """校验重命名输入：拒绝空、相对路径、路径分隔符、隐藏名及非法字符。"""
    if not isinstance(raw, str):
        return None
    s = raw.strip()
    if not s or s in ('.', '..') or s.startswith('.'):
        return None
    if '/' in s or '\\' in s or '\x00' in s:
        return None
    if os.path.basename(s) != s:
        return None
    if any(c in '<>:"|?*' or ord(c) < 32 for c in s):
        return None
    if s.endswith('.'):
        return None
    return s

PAGE = """<!doctype html>
<html lang="zh">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<link rel="icon" href="data:,">
<title>Screenplay Shelf</title>
<style>
  /* Telegram-style dark palette, three text levels: primary #e9eef4 / secondary #8fa0b0 / tertiary #5f7183 */
  :root {
    color-scheme: dark;
    --bg: #17212b;
    --panel: #1e2a38;
    --panel-hover: #233142;
    --tx: #e9eef4;
    --tx2: #8fa0b0;
    --tx3: #5f7183;
    --line: rgba(255,255,255,.07);
    --line-strong: rgba(255,255,255,.13);
    --accent: #3390ec;
    --accent-soft: rgba(51,144,236,.14);
    --danger: #e06c75;
    --danger-line: rgba(224,108,117,.42);
    --danger-bg: rgba(224,108,117,.10);
    --tip-bg: #0e151d;
    --tip-line: rgba(255,255,255,.11);
  }
  * { box-sizing: border-box; }
  html, body { margin: 0; min-height: 100%; }
  body {
    background: var(--bg);
    color: var(--tx);
    -webkit-font-smoothing: antialiased;
    font: 15px/1.65 -apple-system, "Segoe UI", Roboto, "Microsoft YaHei", sans-serif;
  }
  button { font: inherit; color: inherit; }
  :focus-visible { outline: 2px solid var(--accent); outline-offset: 2px; border-radius: 6px; }

  .wrap { max-width: 760px; margin: 0 auto; padding: 32px 24px 64px; }

  /* 顶栏 */
  .head {
    display: flex;
    align-items: flex-end;
    justify-content: space-between;
    gap: 16px;
    padding-bottom: 18px;
    border-bottom: 1px solid var(--line);
  }
  .brand h1 {
    margin: 0;
    font-size: 21px;
    font-weight: 600;
    letter-spacing: -.01em;
    color: var(--tx);
    line-height: 1.25;
  }
  .brand .sub {
    margin-top: 4px;
    font-size: 13px;
    color: var(--tx2);
  }
  .status-bar {
    display: flex;
    align-items: center;
    gap: 10px;
    flex-shrink: 0;
  }
  .badge {
    display: inline-flex;
    align-items: center;
    gap: 6px;
    padding: 4px 10px;
    border-radius: 999px;
    background: var(--panel);
    border: 1px solid var(--line);
    font-size: 12px;
    color: var(--tx2);
    cursor: default;
    white-space: nowrap;
  }
  .badge .dot {
    width: 6px;
    height: 6px;
    border-radius: 50%;
    background: var(--accent);
    flex: none;
  }
  .count-tag {
    font-size: 12px;
    color: var(--tx3);
    font-variant-numeric: tabular-nums;
    padding: 4px 6px;
    border-bottom: 1px dashed rgba(95,113,131,.45);
    cursor: help;
    white-space: nowrap;
  }

  /* 上传区 */
  .drop {
    margin-top: 22px;
    display: flex;
    align-items: center;
    justify-content: space-between;
    gap: 16px;
    padding: 18px 20px;
    background: var(--panel);
    border: 1.5px dashed var(--line-strong);
    border-radius: 12px;
    cursor: pointer;
    transition: border-color .15s ease, background-color .15s ease;
  }
  .drop:hover, .drop.on {
    border-color: var(--accent);
    background: var(--panel-hover);
  }
  .drop-main {
    display: flex;
    align-items: center;
    gap: 14px;
    min-width: 0;
  }
  .drop-ico {
    width: 38px;
    height: 38px;
    border-radius: 10px;
    background: var(--accent-soft);
    color: var(--accent);
    display: grid;
    place-items: center;
    flex: none;
  }
  .drop-copy { min-width: 0; }
  .drop-title {
    font-size: 14.5px;
    font-weight: 500;
    color: var(--tx);
    line-height: 1.35;
  }
  .drop-hint {
    margin-top: 2px;
    font-size: 12.5px;
    color: var(--tx3);
  }
  .drop-btn {
    flex: none;
    padding: 7px 14px;
    border-radius: 8px;
    border: 1px solid var(--line-strong);
    background: rgba(255,255,255,.03);
    color: var(--tx);
    font-size: 13px;
    font-weight: 500;
    cursor: pointer;
    transition: border-color .15s ease, background-color .15s ease, color .15s ease;
  }
  .drop:hover .drop-btn, .drop.on .drop-btn {
    border-color: var(--accent);
    color: var(--accent);
  }
  .drop.busy { opacity: .65; pointer-events: none; }
  input[type=file] { display: none; }

  /* 书单面板 */
  .shelf-section { margin-top: 26px; }
  .section-head {
    display: flex;
    align-items: baseline;
    justify-content: space-between;
    margin-bottom: 10px;
    padding: 0 2px;
  }
  .section-title {
    font-size: 12.5px;
    font-weight: 500;
    letter-spacing: .04em;
    color: var(--tx3);
  }
  .section-note {
    font-size: 12px;
    color: var(--tx3);
  }
  .list-card {
    background: var(--panel);
    border: 1px solid var(--line);
    border-radius: 12px;
    overflow: hidden;
  }
  .row {
    display: flex;
    align-items: center;
    gap: 14px;
    padding: 14px 16px;
    border-bottom: 1px solid var(--line);
    transition: background-color .14s ease;
  }
  .row:last-child { border-bottom: none; }
  .row:hover { background: var(--panel-hover); }
  .row-ico {
    width: 32px;
    height: 32px;
    border-radius: 8px;
    background: rgba(255,255,255,.04);
    color: var(--tx2);
    display: grid;
    place-items: center;
    flex: none;
  }
  .row-info { flex: 1; min-width: 0; }
  .row .name {
    display: block;
    font-size: 14.5px;
    font-weight: 500;
    color: var(--tx);
    overflow: hidden;
    text-overflow: ellipsis;
    white-space: nowrap;
  }
  .row-meta-line {
    display: flex;
    flex-wrap: wrap;
    align-items: center;
    gap: 2px 10px;
    margin-top: 2px;
  }
  .row .meta, .row .updated {
    color: var(--tx2);
    font-size: 12.5px;
    font-variant-numeric: tabular-nums;
  }
  .row .updated { cursor: help; }
  .row .meta .sep { color: var(--tx3); margin: 0 5px; }
  .row-actions {
    display: flex;
    align-items: center;
    gap: 6px;
    flex: none;
  }
  .row .act {
    flex: none;
    background: none;
    border: 1px solid var(--line-strong);
    color: var(--tx2);
    border-radius: 8px;
    padding: 5px 11px;
    font-size: 12.5px;
    cursor: pointer;
    transition: border-color .15s ease, color .15s ease, background-color .15s ease;
  }
  .row .act.ren:hover {
    border-color: var(--accent);
    background: var(--accent-soft);
    color: var(--tx);
  }
  .row .act.del:hover {
    border-color: var(--danger-line);
    background: var(--danger-bg);
    color: var(--danger);
  }
  .row .act.save {
    border-color: var(--accent);
    background: var(--accent);
    color: #fff;
  }
  .row .act.save:hover { filter: brightness(1.09); }
  .row .act.cancel:hover { border-color: var(--tx2); color: var(--tx); }
  .ren-wrap {
    display: flex;
    align-items: center;
    gap: 6px;
    min-width: 0;
  }
  .ren-input {
    flex: 1;
    min-width: 0;
    background: var(--bg);
    border: 1px solid var(--accent);
    border-radius: 7px;
    padding: 5px 10px;
    color: var(--tx);
    font: 14px/1.4 inherit;
  }
  .ren-input:focus { outline: none; box-shadow: 0 0 0 2px var(--accent-soft); }
  .ren-ext {
    flex: none;
    font-size: 12.5px;
    color: var(--tx3);
    font-family: Consolas, monospace;
  }

  /* Empty state: grayscale illustration, short message, primary action button */
  .empty {
    display: flex;
    flex-direction: column;
    align-items: center;
    justify-content: center;
    text-align: center;
    padding: 60px 24px;
  }
  .empty > svg { margin-bottom: 20px; }
  .empty-title {
    margin: 0 0 8px;
    font-size: 17px;
    font-weight: 600;
    color: var(--tx);
    letter-spacing: .01em;
  }
  .empty-desc {
    margin: 0 0 24px;
    font-size: 13.5px;
    color: var(--tx2);
    max-width: 46ch;
    text-wrap: balance;
  }
  .empty-btn {
    display: inline-flex;
    align-items: center;
    gap: 7px;
    padding: 10px 22px;
    border: none;
    border-radius: 999px;
    background: var(--accent);
    color: #fff;
    font-size: 13.5px;
    font-weight: 500;
    cursor: pointer;
    transition: filter .15s ease, transform .12s ease;
  }
  .empty-btn:hover { filter: brightness(1.09); }
  .empty-btn:active { transform: scale(.98); }

  /* 错误态（与空态区分） */
  .err-state {
    display: flex;
    align-items: center;
    justify-content: space-between;
    gap: 14px;
    padding: 18px 20px;
    color: var(--tx2);
    font-size: 13.5px;
  }
  .err-state .err-msg { color: var(--danger); }
  .err-retry {
    flex: none;
    padding: 6px 12px;
    border-radius: 8px;
    border: 1px solid var(--line-strong);
    background: none;
    color: var(--tx);
    font-size: 12.5px;
    cursor: pointer;
  }
  .err-retry:hover { border-color: var(--accent); color: var(--accent); }

  /* Radix-style tooltip */
  .tip-pop {
    position: fixed;
    z-index: 60;
    left: 0;
    top: 0;
    max-width: 280px;
    padding: 6px 10px;
    border-radius: 7px;
    background: var(--tip-bg);
    border: 1px solid var(--tip-line);
    color: var(--tx);
    font-size: 12.5px;
    line-height: 1.5;
    box-shadow: 0 8px 24px rgba(0,0,0,.42);
    pointer-events: none;
    opacity: 0;
    visibility: hidden;
    transform: translateY(4px);
    transition: opacity .12s ease, transform .12s ease, visibility 0s linear .12s;
  }
  .tip-pop[data-side="bottom"] { transform: translateY(-4px); }
  .tip-pop.on {
    opacity: 1;
    visibility: visible;
    transform: translateY(0);
    transition: opacity .12s ease, transform .12s ease, visibility 0s linear 0s;
  }
  .tip-arrow {
    position: absolute;
    width: 8px;
    height: 8px;
    background: var(--tip-bg);
    border-right: 1px solid var(--tip-line);
    border-bottom: 1px solid var(--tip-line);
    left: 50%;
    bottom: -5px;
    transform: translateX(-50%) rotate(45deg);
  }
  .tip-pop[data-side="bottom"] .tip-arrow {
    bottom: auto;
    top: -5px;
    transform: translateX(-50%) rotate(225deg);
  }

  /* 底部轻提示 */
  .toast {
    position: fixed;
    left: 50%;
    bottom: 28px;
    transform: translateX(-50%) translateY(6px);
    background: var(--panel);
    border: 1px solid var(--line-strong);
    color: var(--tx);
    padding: 9px 16px;
    border-radius: 9px;
    font-size: 13px;
    box-shadow: 0 10px 28px rgba(0,0,0,.38);
    opacity: 0;
    visibility: hidden;
    transition: opacity .2s ease, transform .2s ease, visibility 0s linear .2s;
    pointer-events: none;
    z-index: 70;
    display: inline-flex;
    align-items: center;
    gap: 8px;
  }
  .toast::before {
    content: "";
    width: 7px;
    height: 7px;
    border-radius: 50%;
    background: var(--accent);
    flex: none;
  }
  .toast.err::before { background: var(--danger); }
  .toast.on {
    opacity: 1;
    visibility: visible;
    transform: translateX(-50%) translateY(0);
    transition: opacity .2s ease, transform .2s ease, visibility 0s linear 0s;
  }

  @media (max-width: 620px) {
    .wrap { padding: 22px 16px 48px; }
    .head { flex-direction: column; align-items: flex-start; gap: 12px; }
    .drop { flex-direction: column; align-items: flex-start; }
    .drop-btn { width: 100%; text-align: center; }
    .row { padding: 12px 14px; flex-wrap: wrap; }
    .row-actions { width: 100%; justify-content: flex-end; padding-left: 46px; }
  }
</style>
</head>
<body>
<div class="wrap">
  <header class="head">
    <div class="brand">
      <h1>Screenplay Shelf</h1>
      <div class="sub">本地服务，不会将您的剧本上传至公共网络。</div>
    </div>
    <div class="status-bar">
      <span class="badge" tabindex="0" data-tip="仅在本机运行，剧本文件保存在本地目录，不会上传至公共网络"><span class="dot"></span>本机运行</span>
      <span class="count-tag" id="countTag" tabindex="0" data-tip="当前书架中已收录的剧本数量">0 本</span>
    </div>
  </header>

  <div class="drop" id="drop" role="button" tabindex="0" aria-label="拖入或点击选择剧本文件"
       data-tip="支持多选或拖拽 .md / .txt / .docx；同名文件会先询问再覆盖">
    <div class="drop-main">
      <div class="drop-ico" aria-hidden="true">
        <svg width="20" height="20" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.9" stroke-linecap="round" stroke-linejoin="round">
          <path d="M12 16V4"/>
          <path d="M7.5 8.5L12 4l4.5 4.5"/>
          <path d="M4 17v1a2 2 0 0 0 2 2h12a2 2 0 0 0 2-2v-1"/>
        </svg>
      </div>
      <div class="drop-copy">
        <div class="drop-title" id="dropTitle">拖入剧本文件到此处</div>
        <div class="drop-hint">支持 .md / .txt / .docx · 同名替换前先校通格式</div>
      </div>
    </div>
    <span class="drop-btn" aria-hidden="true">选择文件</span>
  </div>
  <input type="file" id="pick" multiple accept=".md,.txt,.docx">

  <section class="shelf-section" aria-label="书单">
    <div class="section-head">
      <span class="section-title">已入库剧本</span>
      <span class="section-note" id="sectionNote"></span>
    </div>
    <div class="list-card" id="list"></div>
  </section>
</div>

<div class="tip-pop" id="tip" role="tooltip" aria-hidden="true">
  <span class="tip-text" id="tipText"></span>
  <span class="tip-arrow" id="tipArrow" aria-hidden="true"></span>
</div>
<div class="toast" id="toast" role="status" aria-live="polite"></div>

<script>
const TOKEN = "__TOKEN__";
const $ = id => document.getElementById(id);

let toastT;
function toast(msg, isErr) {
  const t = $('toast');
  t.textContent = msg;
  t.classList.toggle('err', !!isErr);
  t.classList.add('on');
  clearTimeout(toastT);
  toastT = setTimeout(() => t.classList.remove('on'), 2600);
}

function esc(s) {
  return String(s).replace(/[&<>"]/g, c => ({'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;'}[c]));
}

/* Radix-style tooltip: 450ms first delay, instant while moving within 300ms, keyboard focus shows, Esc/blur hides */
const tipEl = $('tip');
const tipText = $('tipText');
const tipArrow = $('tipArrow');
let tipTimer = null;
let tipActive = null;
let tipClosedAt = 0;

function placeTip(target) {
  const tr = target.getBoundingClientRect();
  const pr = tipEl.getBoundingClientRect();
  const margin = 10;
  const gap = 9;
  const centerX = tr.left + tr.width / 2;
  let left = centerX - pr.width / 2;
  left = Math.max(margin, Math.min(left, window.innerWidth - pr.width - margin));
  let top = tr.top - pr.height - gap;
  let side = 'top';
  if (top < margin) {
    top = tr.bottom + gap;
    side = 'bottom';
  }
  tipEl.dataset.side = side;
  tipEl.style.left = Math.round(left) + 'px';
  tipEl.style.top = Math.round(top) + 'px';
  const arrowX = Math.max(12, Math.min(pr.width - 12, centerX - left));
  tipArrow.style.left = Math.round(arrowX) + 'px';
}

function showTip(target, immediate) {
  const text = target && target.getAttribute('data-tip');
  if (!text) return;
  clearTimeout(tipTimer);
  const skip = immediate || (Date.now() - tipClosedAt < 300);
  const open = () => {
    if (!target.isConnected) return;
    if (tipActive && tipActive !== target) tipActive.removeAttribute('aria-describedby');
    tipActive = target;
    tipText.textContent = text;
    tipEl.setAttribute('aria-hidden', 'false');
    target.setAttribute('aria-describedby', 'tip');
    placeTip(target);
    tipEl.classList.add('on');
  };
  if (skip) open();
  else tipTimer = setTimeout(open, 450);
}

function hideTip() {
  clearTimeout(tipTimer);
  if (tipActive) {
    tipActive.removeAttribute('aria-describedby');
    tipActive = null;
    tipClosedAt = Date.now();
  }
  tipEl.classList.remove('on');
  tipEl.setAttribute('aria-hidden', 'true');
}

document.addEventListener('pointerover', e => {
  if (e.pointerType === 'touch') return;
  const t = e.target.closest('[data-tip]');
  if (!t) return;
  if (t === tipActive) return;
  showTip(t, false);
});
document.addEventListener('pointerout', e => {
  const t = e.target.closest('[data-tip]');
  if (!t) return;
  const rel = e.relatedTarget;
  if (rel && t.contains(rel)) return;
  if (tipActive === t) hideTip();
  else clearTimeout(tipTimer);
});
document.addEventListener('focusin', e => {
  const t = e.target.closest('[data-tip]');
  if (t) showTip(t, true);
});
document.addEventListener('focusout', e => {
  const t = e.target.closest('[data-tip]');
  if (t && tipActive === t) hideTip();
});
document.addEventListener('keydown', e => {
  if (e.key === 'Escape') hideTip();
});
window.addEventListener('scroll', hideTip, true);
window.addEventListener('resize', () => {
  if (tipActive && tipEl.classList.contains('on')) placeTip(tipActive);
});

async function post(path, body) {
  const r = await fetch(path, {
    method: 'POST',
    headers: {'Content-Type': 'application/json', 'X-Shelf-Token': TOKEN},
    body: JSON.stringify(body)
  });
  try { return await r.json(); } catch (e) { return {ok: false, msg: '服务器返回异常'}; }
}

function renderEmpty() {
  return (
    '<div class="empty">' +
      '<svg width="92" height="78" viewBox="0 0 92 78" fill="none" aria-hidden="true">' +
        '<rect x="14" y="10" width="64" height="58" rx="8" stroke="#5f7183" stroke-width="1.8"/>' +
        '<line x1="14" y1="30" x2="78" y2="30" stroke="rgba(255,255,255,.10)" stroke-width="1.4"/>' +
        '<line x1="14" y1="49" x2="78" y2="49" stroke="rgba(255,255,255,.10)" stroke-width="1.4"/>' +
        '<rect x="24" y="16" width="14" height="10" rx="2" stroke="#5f7183" stroke-width="1.4" stroke-dasharray="3 2.5"/>' +
        '<line x1="25" y1="39.5" x2="51" y2="39.5" stroke="#5f7183" stroke-width="1.6" stroke-linecap="round" opacity=".65"/>' +
        '<line x1="25" y1="58.5" x2="43" y2="58.5" stroke="#5f7183" stroke-width="1.6" stroke-linecap="round" opacity=".45"/>' +
      '</svg>' +
      '<h2 class="empty-title">还没有剧本</h2>' +
      '<p class="empty-desc">选一份 .md、.txt 或 .docx 文件放进来即可。</p>' +
      '<button type="button" class="empty-btn" id="emptyPick" data-tip="从本机选择一个或多个剧本文件入库">' +
        '<svg width="15" height="15" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2.1" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"><path d="M12 5v14"/><path d="M5 12h14"/></svg>' +
        '选择剧本文件' +
      '</button>' +
    '</div>'
  );
}

async function refresh() {
  hideTip();
  let d;
  try {
    const r = await fetch('/api/books', {cache: 'no-store', headers: {'X-Shelf-Token': TOKEN}});
    d = await r.json();
  } catch (e) { d = {ok: false, msg: '读取书单失败'}; }
  const box = $('list');
  const countTag = $('countTag');
  const note = $('sectionNote');
  if (!d.ok) {
    countTag.textContent = '—';
    note.textContent = '';
    box.innerHTML =
      '<div class="err-state">' +
        '<span class="err-msg">' + esc(d.msg || '读取书单失败') + '</span>' +
        '<button type="button" class="err-retry" id="retryBtn">重试</button>' +
      '</div>';
    const rb = $('retryBtn');
    if (rb) rb.onclick = refresh;
    return;
  }
  const n = d.books.length;
  countTag.textContent = n + ' 本';
  if (!n) {
    note.textContent = '';
    box.innerHTML = renderEmpty();
    const eb = $('emptyPick');
    if (eb) eb.onclick = () => { hideTip(); $('pick').click(); };
    return;
  }
  const totalEps = d.books.reduce((s, b) => s + (b.eps || 0), 0);
  const unitOf = b => b.unit || '集';
  const allUnits = Array.from(new Set(d.books.map(unitOf)));
  note.textContent = totalEps ? ('共 ' + totalEps + ' ' + (allUnits.length === 1 ? allUnits[0] : '集')) : '';
  box.innerHTML = d.books.map(b => {
    const upd = b.updated
      ? '<span class="updated" tabindex="0" data-tip="该剧本在本地书库中的最后修改时间">更新于 ' + esc(b.updated) + '</span>'
      : '';
    return (
      '<div class="row" data-name="' + esc(b.name) + '" data-dir="' + (b.is_dir ? '1' : '0') + '">' +
        '<div class="row-ico" aria-hidden="true">' +
          '<svg width="16" height="16" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round">' +
            '<path d="M4 19.5v-15A2.5 2.5 0 0 1 6.5 2H20v20H6.5a2.5 2.5 0 0 1 0-5H20"/>' +
          '</svg>' +
        '</div>' +
        '<div class="row-info">' +
          '<span class="name" tabindex="0" data-tip="' + esc(b.name) + '">' + esc(b.name) + '</span>' +
          '<div class="row-meta-line">' +
            '<span class="meta" tabindex="0" data-tip="已解析的集数、总行数与人物数">' +
              b.eps + ' ' + esc(unitOf(b)) + '<span class="sep">·</span>' + b.lines + ' 行<span class="sep">·</span>' + b.chars + ' 人物' +
            '</span>' +
            upd +
          '</div>' +
        '</div>' +
        '<div class="row-actions">' +
          '<button type="button" class="act ren" data-name="' + esc(b.name) + '" data-tip="修改书名（文件书保留原扩展名）">重命名</button>' +
          '<button type="button" class="act del" data-name="' + esc(b.name) + '" data-tip="只删书架里的副本，不动原始文件">删除</button>' +
        '</div>' +
      '</div>'
    );
  }).join('');
  box.querySelectorAll('button.ren').forEach(btn => btn.onclick = () => {
    hideTip();
    startRename(btn.closest('.row'));
  });
  box.querySelectorAll('button.del').forEach(btn => btn.onclick = async () => {
    hideTip();
    if (!confirm('删除《' + btn.dataset.name + '》？只删剧本库里的副本，不动原文件。')) return;
    const res = await post('/api/delete', { name: btn.dataset.name });
    toast(res.ok ? '已删除' : ('删除失败：' + (res.msg || '未知错误')), !res.ok);
    refresh();
  });
}

function splitName(fullName, isDir) {
  if (isDir) return { stem: fullName, ext: '' };
  const idx = fullName.lastIndexOf('.');
  if (idx <= 0) return { stem: fullName, ext: '' };
  return { stem: fullName.slice(0, idx), ext: fullName.slice(idx) };
}

function startRename(row) {
  if (!row) return;
  if ($('list').querySelector('.ren-input')) {
    refresh().then(() => {
      const target = [...$('list').querySelectorAll('.row')].find(r => r.dataset.name === row.dataset.name);
      if (target) startRename(target);
    });
    return;
  }
  const oldName = row.dataset.name;
  const isDir = row.dataset.dir === '1';
  const parts = splitName(oldName, isDir);
  const info = row.querySelector('.row-info');
  const acts = row.querySelector('.row-actions');
  info.innerHTML =
    '<div class="ren-wrap">' +
      '<input type="text" class="ren-input" value="' + esc(parts.stem) + '" aria-label="输入新书名" autocomplete="off">' +
      (parts.ext ? '<span class="ren-ext">' + esc(parts.ext) + '</span>' : '') +
    '</div>';
  acts.innerHTML =
    '<button type="button" class="act save">保存</button>' +
    '<button type="button" class="act cancel">取消</button>';
  const inp = info.querySelector('.ren-input');
  const saveBtn = acts.querySelector('.save');
  const cancelBtn = acts.querySelector('.cancel');
  let busy = false;
  async function submit() {
    if (busy) return;
    const next = inp.value.trim();
    if (!next) { toast('新名称不能为空', true); inp.focus(); return; }
    if (next === parts.stem) { refresh(); return; }
    busy = true;
    saveBtn.disabled = true;
    const res = await post('/api/rename', { name: oldName, new_name: next });
    busy = false;
    saveBtn.disabled = false;
    if (res.ok) {
      toast('已重命名为《' + (res.name || next) + '》');
      refresh();
    } else {
      toast(res.msg || '重命名失败', true);
      inp.focus();
      inp.select();
    }
  }
  saveBtn.onclick = submit;
  cancelBtn.onclick = () => refresh();
  inp.onkeydown = e => {
    if (e.key === 'Enter') { e.preventDefault(); submit(); }
    if (e.key === 'Escape') { e.preventDefault(); e.stopPropagation(); refresh(); }
  };
  inp.focus();
  inp.select();
}

async function upload(files) {
  const list = [...files];
  if (!list.length) return;
  const drop = $('drop');
  const dropTitle = $('dropTitle');
  drop.classList.add('busy');
  try {
    for (let i = 0; i < list.length; i++) {
      const f = list[i];
      dropTitle.textContent = '正在入库（' + (i + 1) + '/' + list.length + '）：' + f.name;
      const b64 = await new Promise(res => {
        const r = new FileReader();
        r.onload = () => res(String(r.result || '').split(',')[1] || '');
        r.readAsDataURL(f);
      });
      let d = await post('/api/upload', { name: f.name, b64: b64 });
      if (!d.ok && d.exists && confirm('剧本库里已有同名《' + f.name + '》，覆盖？')) {
        d = await post('/api/upload', { name: f.name, b64: b64, overwrite: true });
      }
      toast(d.ok ? ('已入库：' + (d.msg || f.name)) : ('失败：' + (d.msg || '未知错误')), !d.ok);
      if (d.ok) await refresh();
    }
  } finally {
    drop.classList.remove('busy');
    dropTitle.textContent = '拖入剧本文件到此处';
  }
  refresh();
}

const dropEl = $('drop');
dropEl.onclick = () => { hideTip(); $('pick').click(); };
dropEl.onkeydown = e => {
  if (e.key === 'Enter' || e.key === ' ') {
    e.preventDefault();
    hideTip();
    $('pick').click();
  }
};
$('pick').onchange = e => { upload(e.target.files); e.target.value = ''; };
dropEl.ondragover = e => { e.preventDefault(); dropEl.classList.add('on'); };
dropEl.ondragleave = e => { if (!dropEl.contains(e.relatedTarget)) dropEl.classList.remove('on'); };
dropEl.ondrop = e => {
  e.preventDefault();
  dropEl.classList.remove('on');
  const all = [...e.dataTransfer.files];
  const valid = all.filter(f => /\\.(md|txt|docx)$/i.test(f.name));
  if (all.length && !valid.length) {
    toast('只收 .md / .txt / .docx 剧本文件', true);
    return;
  }
  upload(valid);
};
refresh();
</script>
</body>
</html>
"""


def make_panel_app(lib, books_dir, token, port):
    books_abs = os.path.abspath(books_dir)
    allowed_origins = {'http://127.0.0.1:%d' % port, 'http://localhost:%d' % port}

    def guard(request, need_token=True):
        host = (request.headers.get('host') or '').strip().lower()
        hostname = host.split(':')[0] if host else ''
        if hostname not in ('127.0.0.1', 'localhost'):
            return JSONResponse({'ok': False, 'msg': '拒绝'}, status_code=403)
        origin = request.headers.get('origin')
        if origin and origin not in allowed_origins:
            return JSONResponse({'ok': False, 'msg': '拒绝'}, status_code=403)
        if need_token:
            got = request.headers.get('x-shelf-token') or ''
            if not hmac.compare_digest(got, token):
                return JSONResponse({'ok': False, 'msg': '缺少或错误的管理凭据'}, status_code=401)
        return None

    async def index(request):
        return HTMLResponse(PAGE.replace('__TOKEN__', token))

    async def health(request):
        bad = guard(request, need_token=False)
        if bad:
            return bad
        return JSONResponse({'ok': True})

    async def books(request):
        bad = guard(request)
        if bad:
            return bad
        out = []
        for b in lib.books.values():
            out.append({'name': b.key,
                        'eps': b.episode_count(), 'unit': b.unit,
                        'lines': b.n_lines, 'chars': len(b.chars),
                        'updated': _book_updated(b.path),
                        'is_dir': os.path.isdir(b.path)})
        return JSONResponse({'ok': True, 'books': out, 'errors': lib.errors})

    async def upload(request):
        bad = guard(request)
        if bad:
            return bad
        if not (request.headers.get('content-type') or '').lower().startswith('application/json'):
            return JSONResponse({'ok': False, 'msg': '需要 application/json'}, status_code=415)
        tmp = None
        try:
            d = await request.json()
            name = os.path.basename(str(d.get('name') or '').strip())
            if not name or name.startswith('.') or not name.lower().endswith(('.md', '.txt', '.docx')):
                return JSONResponse({'ok': False, 'msg': '只收 .md / .txt / .docx'})
            b64 = d.get('b64')
            if not isinstance(b64, str):
                return JSONResponse({'ok': False, 'msg': '缺少文件内容'})
            data = base64.b64decode(b64)
            if len(data) > MAX_UPLOAD:
                return JSONResponse({'ok': False, 'msg': '文件太大'})
            dst = os.path.join(books_abs, name)
            if os.path.exists(dst):
                if os.path.isdir(dst):
                    return JSONResponse({'ok': False, 'msg': '同名文件夹已存在，不能覆盖'})
                if not d.get('overwrite'):
                    return JSONResponse({'ok': False, 'exists': True, 'msg': '同名已存在'})
            parent = os.path.dirname(books_abs) or '.'
            os.makedirs(parent, exist_ok=True)
            tmp = os.path.join(parent, '.shelf-upload-%d-%s' % (os.getpid(), name))
            with open(tmp, 'wb') as f:
                f.write(data)
            # 替换前先读通；坏文件直接拒绝，原有同名书原样保留
            validate_book(tmp, name)
            os.replace(tmp, dst)
            tmp = None
            lib.reload()
            b, _ = lib.resolve(name)
            return JSONResponse({'ok': True, 'msg': b.stats() if b else name})
        except Exception as e:
            return JSONResponse({'ok': False, 'msg': '%s: %s' % (type(e).__name__, e)})
        finally:
            if tmp and os.path.exists(tmp):
                try:
                    os.remove(tmp)
                except OSError:
                    pass

    async def delete(request):
        bad = guard(request)
        if bad:
            return bad
        if not (request.headers.get('content-type') or '').lower().startswith('application/json'):
            return JSONResponse({'ok': False, 'msg': '需要 application/json'}, status_code=415)
        try:
            d = await request.json()
            name = str(d.get('name') or '').strip()
            b = lib.books.get(name)
            if b is None:
                return JSONResponse({'ok': False, 'msg': '书目不存在'}, status_code=404)
            p = os.path.abspath(b.path)
            if p == books_abs or os.path.dirname(p) != books_abs:
                return JSONResponse({'ok': False, 'msg': '不在书库目录内'}, status_code=400)
            if os.path.islink(p):
                return JSONResponse({'ok': False, 'msg': '拒绝删除链接'}, status_code=400)
            if os.path.isdir(p):
                shutil.rmtree(p)
            elif os.path.isfile(p):
                os.remove(p)
            else:
                return JSONResponse({'ok': False, 'msg': '文件不存在'}, status_code=404)
            lib.reload()
            return JSONResponse({'ok': True})
        except Exception as e:
            return JSONResponse({'ok': False, 'msg': '%s: %s' % (type(e).__name__, e)})

    async def rename(request):
        bad = guard(request)
        if bad:
            return bad
        if not (request.headers.get('content-type') or '').lower().startswith('application/json'):
            return JSONResponse({'ok': False, 'msg': '需要 application/json'}, status_code=415)
        try:
            d = await request.json()
            if not isinstance(d, dict):
                return JSONResponse({'ok': False, 'msg': '参数格式错误'}, status_code=400)
            name = str(d.get('name') or '').strip()
            b = lib.books.get(name)
            if b is None:
                return JSONResponse({'ok': False, 'msg': '书目不存在'}, status_code=404)
            p = os.path.abspath(b.path)
            if p == books_abs or os.path.dirname(p) != books_abs:
                return JSONResponse({'ok': False, 'msg': '不在书库目录内'}, status_code=400)
            if os.path.islink(p):
                return JSONResponse({'ok': False, 'msg': '拒绝重命名链接'}, status_code=400)
            if not os.path.exists(p):
                return JSONResponse({'ok': False, 'msg': '文件不存在'}, status_code=404)
            clean = _valid_new_name(d.get('new_name'))
            if not clean:
                return JSONResponse({'ok': False, 'msg': '新名称不合法'}, status_code=400)
            if os.path.isdir(p):
                new_key = clean
            else:
                ext = os.path.splitext(os.path.basename(p))[1]
                stem = clean
                if ext and stem.lower().endswith(ext.lower()):
                    stem = stem[:-len(ext)].strip()
                stem = _valid_new_name(stem)
                if not stem:
                    return JSONResponse({'ok': False, 'msg': '新名称不合法'}, status_code=400)
                new_key = stem + ext
            dst = os.path.abspath(os.path.join(books_abs, new_key))
            if dst == books_abs or os.path.dirname(dst) != books_abs:
                return JSONResponse({'ok': False, 'msg': '新名称不合法'}, status_code=400)
            if os.path.normcase(dst) == os.path.normcase(p):
                if os.path.basename(dst) == os.path.basename(p):
                    return JSONResponse({'ok': False, 'msg': '名称未变化'}, status_code=400)
            elif os.path.exists(dst) or os.path.lexists(dst):
                return JSONResponse({'ok': False, 'msg': '目标名称已存在，不能覆盖'}, status_code=409)
            os.rename(p, dst)
            lib.reload()
            nb = lib.books.get(new_key)
            return JSONResponse({'ok': True, 'name': new_key,
                                 'updated': _book_updated(nb.path if nb else dst)})
        except FileExistsError:
            return JSONResponse({'ok': False, 'msg': '目标名称已存在，不能覆盖'}, status_code=409)
        except Exception as e:
            return JSONResponse({'ok': False, 'msg': '%s: %s' % (type(e).__name__, e)})

    return Starlette(routes=[
        Route('/', index),
        Route('/api/health', health),
        Route('/api/books', books),
        Route('/api/upload', upload, methods=['POST']),
        Route('/api/delete', delete, methods=['POST']),
        Route('/api/rename', rename, methods=['POST']),
    ])
