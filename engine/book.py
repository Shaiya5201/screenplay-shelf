# -*- coding: utf-8 -*-
"""一本书：读入、切集切场、建索引、查询。

数据模型：
  lines   每一行 (原文, 文件名, 文件内行号)，全局行号从 1 起
  eps     集列表：{no, title, chars, start, end, scenes}
  scenes  场列表：{no, place, time, inout, start, end, chars}
  chars   人物 → 出场记录 [{ep, scene, line, via}]
  places  场景地点 → [{ep, scene}]
"""
import os
import re
import zipfile
import xml.etree.ElementTree as ET

from . import parse

_W = '{http://schemas.openxmlformats.org/wordprocessingml/2006/main}'
_TABLE_HEADERS = {'角色', '人物', '台词', '对白', '内容', '动作', '场景', '镜头', '备注', '序号', '时间'}


def _docx_para_text(p):
    return ''.join(t.text or '' for t in p.iter(_W + 't'))


def _read_docx(path):
    with zipfile.ZipFile(path) as z:
        xml = z.read('word/document.xml')
    root = ET.fromstring(xml)
    body = root.find(_W + 'body')
    out = []

    def walk(el):
        for child in el:
            if child.tag == _W + 'p':
                out.append(_docx_para_text(child))
            elif child.tag == _W + 'tbl':
                for tr in child.findall(_W + 'tr'):
                    cells = []
                    for tc in tr.findall(_W + 'tc'):
                        ps = [_docx_para_text(p) for p in tc.findall('.//' + _W + 'p')]
                        cells.append(' '.join(x.strip() for x in ps if x.strip()))
                    if not any(cells):
                        continue
                    if len(cells) >= 2 and cells[0] and cells[1]:
                        if cells[0].strip() in _TABLE_HEADERS:
                            out.append(' '.join(c for c in cells if c))
                        else:
                            rest = ' '.join(c for c in cells[2:] if c)
                            out.append(cells[0] + '：' + cells[1] + ((' ' + rest) if rest else ''))
                    else:
                        out.append(' '.join(c for c in cells if c))
            elif child.tag in (_W + 'sdt', _W + 'sdtContent'):
                walk(child)

    if body is not None:
        walk(body)
    return out


def _split_text(text):
    lines = text.replace('\r\n', '\n').replace('\r', '\n').split('\n')
    if lines and lines[-1] == '':
        lines.pop()
    return lines


def _read_text(path):
    raw = open(path, 'rb').read()
    if raw.startswith((b'\xff\xfe', b'\xfe\xff')):
        return _split_text(raw.decode('utf-16'))
    for enc in ('utf-8-sig', 'utf-8', 'gb18030'):
        try:
            return _split_text(raw.decode(enc))
        except UnicodeDecodeError:
            continue
    return _split_text(raw.decode('utf-8', 'ignore'))


def _natkey(name):
    stem = os.path.splitext(name)[0]
    if stem.isdigit():
        return (0, int(stem), '')
    return (1, 0, name)


TEXT_EXTS = ('.md', '.txt', '.docx')


def _islink(path):
    return os.path.islink(path)


class Book:
    def __init__(self, key, path):
        self.key = key
        self.path = path
        self.lines = []          # [(text, file, lineno)]
        self.eps = []
        self.chars = {}
        self.places = {}
        self.n_lines = 0
        self._loc = []           # 每行 → (ep_no, scene_no)
        self._load()
        self._build()

    # ---------- 读入 ----------
    def _load(self):
        if os.path.isdir(self.path):
            files = [os.path.join(self.path, f) for f in sorted(os.listdir(self.path), key=_natkey)
                     if os.path.splitext(f)[1].lower() in TEXT_EXTS
                     and not _islink(os.path.join(self.path, f))
                     and os.path.isfile(os.path.join(self.path, f))]
        else:
            files = [self.path]
        for fp in files:
            ext = os.path.splitext(fp)[1].lower()
            rows = _read_docx(fp) if ext == '.docx' else _read_text(fp)
            base = os.path.basename(fp)
            for i, t in enumerate(rows):
                self.lines.append((t, base, i + 1))
        self.n_lines = len(self.lines)

    # ---------- 切集切场 ----------
    _NON_CHAR = {'场景', '人物', '字幕', '旁白', '画外音', 'VO', 'OS', '注', 'BGM', '音效', '镜头'}

    def _add_char(self, name, ep_no, sc_no, idx):
        if not name:
            return
        self.chars.setdefault(name, []).append(
            {'ep': ep_no, 'scene': sc_no, 'line': idx + 1})

    def _build(self):
        cur_ep = None
        cur_sc = None
        locs = [None] * self.n_lines
        filenames = {fname for _, fname, _ in self.lines}
        multi_file = len(filenames) > 1
        numbered_files = set()
        ep_header_files = set()
        scene_ep_files = set()
        for raw, fname, _ in self.lines:
            c = parse.classify(raw)
            if c['kind'] == 'ep':
                ep_header_files.add(fname)
            if c['kind'] == 'scene_no' and c.get('ep') is not None:
                scene_ep_files.add(fname)
            if c['kind'] == 'scene_no' and c.get('no') and not c.get('place'):
                numbered_files.add(fname)
        fallback_block = set(ep_header_files)
        if not multi_file:
            fallback_block |= scene_ep_files
        numbered = False
        auto = 0

        def ensure_ep(i):
            nonlocal cur_ep
            if cur_ep is None:
                fname = self.lines[i][1] if i < len(self.lines) else ''
                stem = os.path.splitext(fname)[0].strip()
                if fname in fallback_block:
                    # Explicit 第N集/第N章 headings in this file win: lines
                    # before the first heading stay unnumbered and searchable.
                    cur_ep = {'no': None, 'unit': '集', 'title': '', 'start': i, 'end': None,
                              'scenes': [], 'chars': []}
                else:
                    no = int(stem) if stem.isdigit() else None
                    cur_ep = {'no': no, 'unit': '集', 'title': '' if no is not None else fname,
                              'start': i, 'end': None, 'scenes': [], 'chars': []}
                self.eps.append(cur_ep)
            return cur_ep

        def close_sc(i):
            nonlocal cur_sc
            if cur_sc is None:
                return
            if cur_sc['end'] is None:
                cur_sc['end'] = i
            src = cur_sc['_list'] if cur_sc['_list'] else cur_sc['_talk']
            if cur_sc['_list']:
                for nm, ln in cur_sc['_vo'].items():
                    if nm not in src and nm in cur_sc['_talk']:
                        src[nm] = cur_sc['_talk'][nm]
            cur_sc['chars'] = list(src.keys())
            for nm, ln in src.items():
                self._add_char(nm, cur_sc['_ep'], cur_sc['no'], ln)
            for pl, (ln, fname, fline) in cur_sc['_places'].items():
                occ = self.places.setdefault(pl, [])
                key = (fname, cur_sc['_ep'], cur_sc['no'])
                if not any((o.get('file'), o.get('ep'), o.get('scene')) == key for o in occ):
                    occ.append({'ep': cur_sc['_ep'], 'scene': cur_sc['no'], 'line': ln + 1,
                                'file': fname, 'fline': fline})
            cur_sc = None

        def close_ep(i):
            nonlocal cur_ep
            if cur_ep is not None:
                close_sc(i)
                if cur_ep['end'] is None:
                    cur_ep['end'] = i
            cur_ep = None

        def open_sc(i, no, ep_no, fname, fline):
            nonlocal cur_sc, auto
            close_sc(i)
            ep = ensure_ep(i)
            auto += 1
            scno = no or auto
            cur_sc = {'no': scno, 'place': '', 'time': '', 'inout': '',
                      'start': i, 'end': None, 'chars': [],
                      '_list': {}, '_talk': {}, '_vo': {}, '_places': {}, '_chars': [],
                      '_ep': ep_no, '_file': fname, '_body': False}
            ep['scenes'].append(cur_sc)

        def add_place(place, time='', inout='', line=0, fname='', fline=None):
            if not place or cur_sc is None:
                return
            if not cur_sc['place']:
                cur_sc['place'] = place
                cur_sc['time'] = time
                cur_sc['inout'] = inout
            elif place not in cur_sc['place'].split('&'):
                cur_sc['place'] += '&' + place
            if place not in cur_sc['_places']:
                cur_sc['_places'][place] = (line, fname, fline)

        prev_file = None
        for i, (raw, fname, fline) in enumerate(self.lines):
            if fname != prev_file:
                close_ep(i)
                auto = 0
                prev_file = fname
                numbered = fname in numbered_files
            c = parse.classify(raw)
            k = c['kind']
            is_scene_ep = (k == 'scene_no' and c.get('ep') is not None)
            if k not in ('blank', 'ep') and cur_ep is None and fname not in fallback_block and not is_scene_ep:
                # Files with plain content but no episode/scene header still
                # make one episode (numbered from the filename when possible),
                # so toc/read can reach them; explicit 第N集 headers still win.
                ep = ensure_ep(i)
            if k == 'ep':
                close_ep(i)
                cur_ep = {'no': c['no'], 'unit': c.get('unit') or '集', 'title': c['title'],
                          'start': i, 'end': None, 'scenes': [], 'chars': []}
                self.eps.append(cur_ep)
                auto = 0
                locs[i] = (cur_ep['no'], None)
                continue
            if k == 'scene_no':
                ep_field = c.get('ep')
                # A numbered scene header (e.g. 1-1) may split episodes only in
                # a single-file script without explicit 第N集 headings. In a
                # per-episode folder each file is an episode, and scene numbers
                # like 1-1 restart in every file; explicit headings also win.
                allow_switch = (not multi_file) and (fname not in ep_header_files)
                if allow_switch and ep_field is not None and (cur_ep is None or cur_ep['no'] != ep_field):
                    close_ep(i)
                    cur_ep = {'no': ep_field, 'unit': '集', 'title': '', 'start': i, 'end': None,
                              'scenes': [], 'chars': []}
                    self.eps.append(cur_ep)
                    auto = 0
                ep = ensure_ep(i)
                open_sc(i, c['no'], ep['no'], fname, fline)
                if c.get('place'):
                    add_place(c['place'], c.get('time') or '', c.get('inout') or '', i, fname, fline)
                locs[i] = (ep['no'], cur_sc['no'])
                continue
            if k == 'scene_info':
                ep = ensure_ep(i)
                new_block = (cur_sc is None) or (not numbered) or bool(cur_sc.get('_body'))
                if not new_block and numbered:
                    j = i - 1
                    while j >= 0 and not self.lines[j][0].strip():
                        j -= 1
                    if j < 0 or parse.classify(self.lines[j][0])['kind'] == 'ep':
                        new_block = True
                if new_block:
                    open_sc(i, None, ep['no'], fname, fline)
                add_place(c.get('place') or '', c.get('time') or '', c.get('inout') or '', i, fname, fline)
                locs[i] = (ep['no'], cur_sc['no'])
                continue
            if k == 'charlist':
                ep = ensure_ep(i)
                if cur_sc is None:
                    open_sc(i, None, ep['no'], fname, fline)
                for raw_name in c.get('names', []):
                    nm = str(raw_name or '').strip()
                    if not nm:
                        continue
                    base = re.sub(r'[（(][^）)]*[）)]', '', nm).strip()
                    annos = re.findall(r'[（(]([^）)]*)[）)]', nm)
                    if not base or base in self._NON_CHAR:
                        continue
                    # Cast-list VO/OS rule:
                    # NON_CHAR names are filtered first; if every annotation is a
                    # VO/OS-style tag the person is voice-only (counts only when
                    # they actually speak). Other parenthetical text is an
                    # annotation on the person outside; it never becomes a second
                    # character or a searchable alias.
                    only_vo = False
                    has_other = False
                    for a in annos:
                        a = a.strip()
                        if not a or a == base:
                            continue
                        # Check VO/OS before the NON_CHAR filter so VO/vo/OS/os behave the same.
                        if a.upper() in ('VO', 'OS'):
                            only_vo = True
                        elif a in self._NON_CHAR:
                            continue
                        else:
                            has_other = True
                    if only_vo and not has_other:
                        if base not in cur_sc['_vo']:
                            cur_sc['_vo'][base] = i
                        if base not in cur_sc['_chars']:
                            cur_sc['_chars'].append(base)
                    else:
                        if base not in cur_sc['_list']:
                            cur_sc['_list'][base] = i
                        if base not in cur_sc['_chars']:
                            cur_sc['_chars'].append(base)
                locs[i] = (ep['no'], cur_sc['no'])
                continue
            if k == 'dialogue':
                ep = ensure_ep(i)
                if cur_sc is None:
                    open_sc(i, None, ep['no'], fname, fline)
                cur_sc['_body'] = True
                nm = str(c.get('name') or '').strip()
                nm = re.sub(r'[（(][^）)]*[）)]', '', nm).strip()
                if nm and nm not in self._NON_CHAR:
                    if nm not in cur_sc['_talk']:
                        cur_sc['_talk'][nm] = i
                locs[i] = (ep['no'], cur_sc['no'])
                continue
            if k in parse.BODY_KINDS and cur_sc is not None:
                cur_sc['_body'] = True
            if cur_sc is not None:
                locs[i] = (cur_sc['_ep'], cur_sc['no'])
            elif cur_ep is not None:
                locs[i] = (cur_ep['no'], None)
            else:
                locs[i] = (None, None)

        close_ep(self.n_lines)
        self._loc = locs
        for ep in self.eps:
            seen = []
            for sc in ep['scenes']:
                for n in sc['chars']:
                    if n not in seen:
                        seen.append(n)
                for key in ('_list', '_talk', '_vo', '_places', '_chars', '_ep', '_file', '_body'):
                    sc.pop(key, None)
            ep['chars'] = seen

    # ---------- 查询 ----------
    @property
    def unit(self):
        """这本书按什么切：集 / 章 / 回 / 节。看不出就用「集」。"""
        for e in self.eps:
            if e['no'] is not None and e.get('unit'):
                return e['unit']
        return '集'

    def _label(self, e):
        if e.get('no') is None:
            return e.get('title') or '未编号'
        return ('EP%s' % e['no']) if e.get('unit', '集') == '集' else '%s%s' % (
            e.get('unit', ''), e['no'])

    def episode_count(self):
        """Displayable episodes: numbered ones plus titled filename fallbacks (not untitled placeholders)."""
        return len([e for e in self.eps if e['no'] is not None or e.get('title')])

    _NORMPAT = re.compile(r'[\s（）()【】\[\]·・、，,。！!？?"“”‘’]')

    @classmethod
    def _norm(cls, s):
        return cls._NORMPAT.sub('', (s or '')).lower()

    def find(self, query, kind='any', limit=40):
        raw = str(query or '').strip()
        if not raw:
            self.last_find_total = 0
            return []
        q = self._norm(raw)
        ql = raw.lower()
        hits = []
        if kind in ('any', 'char') and q:
            matched = set()
            for name in self.chars:
                if q in self._norm(name):
                    matched.add(name)
            for name in matched:
                for o in self.chars[name]:
                    t, fn, fline = self.lines[o['line'] - 1]
                    hits.append({'type': 'char', 'ep': o['ep'], 'scene': o['scene'],
                                 'line': o['line'], 'file': fn, 'fline': fline,
                                 'name': name, 'text': t.strip()})
        if kind in ('any', 'place') and q:
            for place, occ in self.places.items():
                if q in self._norm(place):
                    for o in occ:
                        hits.append({'type': 'place', 'ep': o.get('ep'), 'scene': o.get('scene'),
                                     'line': o.get('line'), 'file': o.get('file') or '',
                                     'fline': o.get('fline'), 'name': place, 'text': place})
        if kind in ('any', 'text'):
            # Full-text search: trim the query, ignore case, keep internal spaces
            # and punctuation, match a whole line.
            for i, (t, fn, fline) in enumerate(self.lines):
                if ql in t.lower():
                    ep, sc = self._loc[i] if i < len(self._loc) else (None, None)
                    hits.append({'type': 'text', 'ep': ep, 'scene': sc,
                                 'line': i + 1, 'file': fn, 'fline': fline,
                                 'name': '', 'text': t.strip()})
        # 同一行同一来源去重
        seen = set()
        uniq = []
        for h in hits:
            k = (h['type'], h.get('file'), h['ep'], h['scene'], h['line'], h['name'])
            if k in seen:
                continue
            seen.add(k)
            uniq.append(h)
        uniq.sort(key=lambda h: (h['ep'] if h['ep'] is not None else 9999,
                                 h['line'] if h['line'] else 0))
        self.last_find_total = len(uniq)
        return uniq[:limit]

    def read(self, ep_no, scene_no=None, start=None, end=None):
        if start is not None:
            lo = max(1, int(start))
            hi = min(self.n_lines, int(end) if end else lo + 40)
            return '\n'.join('%d| %s' % (i, self.lines[i - 1][0])
                             for i in range(lo, hi + 1) if self.lines[i - 1][0].strip())
        if ep_no is None:
            return '需要指定 ep，或者用 start/end 按全书行号读。'
        ep = next((e for e in self.eps if e['no'] == ep_no), None)
        if ep is None:
            return '找不到第%s%s。' % (ep_no, self.unit)
        if scene_no is None:
            lo, hi = ep['start'] + 1, ep['end']
        else:
            sc = next((s for s in ep['scenes'] if s['no'] == scene_no), None)
            if sc is None:
                return '%s没有场%s。' % (self._label(ep), scene_no)
            lo, hi = sc['start'] + 1, sc['end']
        # hi is the 0-based index of the next header (or n_lines); the last
        # line in this range is line number hi, so include it.
        return '\n'.join('%d| %s' % (i, self.lines[i - 1][0])
                         for i in range(lo, hi + 1) if self.lines[i - 1][0].strip())

    def toc(self, ep_no=None):
        if ep_no is None:
            rows = []
            for e in self.eps:
                if e['no'] is None and not e.get('title'):
                    continue
                rows.append('%s | %d场 | 行%d–%d | 人物：%s' % (
                    self._label(e), len(e['scenes']), e['start'] + 1, e['end'],
                    '、'.join(e['chars'])))
            return '\n'.join(rows)
        ep = next((e for e in self.eps if e['no'] == ep_no), None)
        if ep is None:
            return '找不到第%s%s。' % (ep_no, self.unit)
        rows = ['%s | 行%d–%d | 人物：%s' % (ep['title'] or self._label(ep),
                                          ep['start'] + 1, ep['end'],
                                          '、'.join(ep['chars']))]
        for sc in ep['scenes']:
            meta = ' '.join(x for x in (sc['place'], sc['time'], sc['inout']) if x)
            rows.append('  场%s | %s | 行%d–%d | 人物：%s' % (
                sc['no'] if sc['no'] is not None else '-', meta,
                sc['start'] + 1, sc['end'], '、'.join(sc['chars'])))
        return '\n'.join(rows)

    def stats(self):
        return '《%s》%d%s %d行 %d人物 %d场景地点' % (
            self.key, self.episode_count(), self.unit,
            self.n_lines, len(self.chars), len(self.places))
