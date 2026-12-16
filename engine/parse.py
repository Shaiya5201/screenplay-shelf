# -*- coding: utf-8 -*-
"""行类型裁判。

一行的身份由这里唯一决定，别的地方不再发明第二条判断。

能认三种书的骨架：
  - 标准剧本：第N集 / 场景N / 场景：地点 时间 内 / 人物：A、B
  - 小说原文：第N章 / 第N回 / 第N节
  - 原片还原稿（markdown）：## 《剧名》第 N 集 / ### 第 N 场｜起–止｜内/外景·地点｜日夜

行类型：
  unit        集/章/回/节 级标题（kind 仍叫 ep，unit 记是哪个字）
  scene_no    场景N / 第N场（可带 ｜分隔的场景信息）
  scene_info  场景：地点 时间 内外
  charlist    人物：A、B、C
  action      △ / ▲
  caption     【字幕】【卡点】【闪回】…
  vo          VO：/ -VO-
  dialogue    名：  / 名（情绪，情绪）：台词
  text        其余
"""
import re

_CN = {'零': 0, '〇': 0, '一': 1, '二': 2, '两': 2, '三': 3, '四': 4,
       '五': 5, '六': 6, '七': 7, '八': 8, '九': 9}

_NUM = r'([0-9]+|[一二三四五六七八九十百零两]+)'
_UNITS = '集章回节'


def cn2int(s):
    """中文/阿拉伯数字转 int；解析不了给 0。"""
    s = (s or '').strip()
    if not s:
        return 0
    if s.isdigit():
        return int(s)
    if '百' in s:
        a, _, b = s.partition('百')
        return (cn2int(a) if a else 1) * 100 + (cn2int(b) if b else 0)
    if '十' in s:
        a, _, b = s.partition('十')
        return (cn2int(a) if a else 1) * 10 + (cn2int(b) if b else 0)
    if len(s) == 1:
        return _CN.get(s, 0)
    v = 0
    for ch in s:
        v = v * 10 + _CN.get(ch, 0)
    return v


# 集/章/回/节：整行够短，「第N集」后面要么没了、要么先有分隔符
RE_UNIT = re.compile(r'^(?P<pre>[^。！？，、；：:]{0,30}?)第\s*' + _NUM +
                     r'\s*(?P<unit>[' + _UNITS + r'])(?P<tail>.*)$')
# 场：场景N / 第N场，后面可以接 ｜起–止｜内外景·地点｜日夜
RE_SCNO = re.compile(r'^(?P<head>场景|第)\s*' + _NUM + r'(?P<chang>\s*场)?(?P<tail>.*)$')
RE_SCENE_PAIR = re.compile(r'^(?P<ep>\d{1,3})\s*[-－]\s*(?P<sc>\d{1,3})(?:\s+|$)(?P<rest>.*)$')
RE_SCINFO = re.compile(r'^场景[：:]\s*(.*)$')
RE_CHARLIST = re.compile(r'^(?:人物|角色|出场人物)[：:]\s*(.*)$')
RE_VO = re.compile(r'^-?\s*VO\s*[-—：:]\s*(.*)$', re.I)
RE_CAP = re.compile(r'^【')
RE_ACT = re.compile(r'^[△▲]')
RE_DIA = re.compile(r'^([^\s：:（）()△▲【]{1,10})(?:[（(]([^）)]{0,40})[）)])?[：:](.*)$')

_SEP_HEAD = ' \t　:：·-—（(｜|'
_INOUT = ('内景', '外景', '内', '外')
_TIMEWORD = ('日', '夜', '晨', '清晨', '傍晚', '黄昏', '白天', '深夜', '午', '中午', '早')
_TC = re.compile(r'^\d{1,2}:\d{2}')


def strip_md(t):
    """去掉行首的 markdown 记号（#、-、> 和空格），判断身份时用原文仍保留。"""
    return re.sub(r'^[\s#>*]+', '', t or '')


def split_sceneinfo(info):
    """「咖啡馆 日 内」「内景 客厅 日」→ (地点, 时间, 内外)。"""
    info = (info or '').strip()
    parts = info.split()
    if not parts:
        return '', '', ''
    inout = ''
    if len(parts) >= 2 and parts[0] in ('内景', '外景', '内', '外'):
        inout = parts.pop(0)
    if len(parts) >= 2 and parts[-1] in ('内', '外'):
        tail_inout = parts.pop()
        if not inout:
            inout = tail_inout
    time = ''
    if len(parts) >= 2 and parts[-1] in _TIMEWORD:
        time = parts.pop()
    place = ' '.join(parts)
    return place, time, inout


def split_meta(tail):
    """还原稿的场信息：`｜00:30–02:10｜外景·街道｜日` → (地点, 时间, 内外)。"""
    fields = [x.strip() for x in re.split(r'[｜|]', tail or '') if x.strip()]
    place = time = inout = ''
    for f in fields:
        if _TC.match(f):
            continue
        if f in _INOUT:
            inout = f
            continue
        if '·' in f or '・' in f:
            a, _, b = re.split(r'([·・])', f, maxsplit=1)
            if a in _INOUT:
                inout, place = a, b
                continue
        if f in _TIMEWORD:
            time = f
            continue
        if f.endswith(('景',)) and '·' in f:
            continue
        if not place:
            place = f
        elif not time:
            time = f
    return place, time, inout


def split_names(s):
    """Split a cast list on separators outside parentheses."""
    out, buf, depth = [], [], 0
    for ch in str(s or ''):
        if ch in '（(【[':
            depth += 1
            buf.append(ch)
        elif ch in '）)】]':
            if depth:
                depth -= 1
            buf.append(ch)
        elif ch in '、，,;；/／' and depth == 0:
            item = ''.join(buf).strip()
            if item:
                out.append(item)
            buf = []
        else:
            buf.append(ch)
    item = ''.join(buf).strip()
    if item:
        out.append(item)
    return out


def classify(line):
    t = (line or '').strip()
    if not t:
        return {'kind': 'blank'}
    j = strip_md(t)
    if not j:
        return {'kind': 'blank'}

    m = RE_UNIT.match(j)
    if m:
        tail = m.group('tail')
        # 真正的单位标题：整行够短，且单位字后面要么没有东西、要么先有分隔符
        if (len(j) <= 46 and not re.search(r'[。！？，、；]', j)
                and (not tail or (tail[0] in _SEP_HEAD and len(tail.strip()) <= 24))):
            return {'kind': 'ep', 'no': cn2int(m.group(2)), 'unit': m.group('unit'),
                    'title': j}

    m = RE_SCNO.match(j)
    if m:
        tail = m.group('tail')
        if not tail or tail[0].isspace() or tail[0] in _SEP_HEAD:
            info = tail.strip()
            if '｜' in info or '|' in info:
                place, time, inout = split_meta(info)
            else:
                place, time, inout = split_sceneinfo(info)
            return {'kind': 'scene_no', 'no': cn2int(m.group(2)),
                    'place': place, 'time': time, 'inout': inout}
    m = RE_SCENE_PAIR.match(j)
    if m:
        rest = m.group('rest').strip()
        place, time, inout = split_sceneinfo(rest)
        return {'kind': 'scene_no', 'no': int(m.group('sc')), 'place': place,
                'time': time, 'inout': inout, 'ep': int(m.group('ep'))}
    m = RE_SCINFO.match(j)
    if m:
        place, time, inout = split_sceneinfo(m.group(1))
        return {'kind': 'scene_info', 'place': place, 'time': time, 'inout': inout}
    m = RE_CHARLIST.match(j)
    if m:
        return {'kind': 'charlist', 'names': split_names(m.group(1))}
    if RE_ACT.match(j):
        return {'kind': 'action', 'text': j[1:].strip()}
    if RE_CAP.match(j):
        return {'kind': 'caption', 'text': j}
    m = RE_VO.match(j)
    if m:
        return {'kind': 'vo', 'text': m.group(1).strip()}
    m = RE_DIA.match(j)
    if m:
        return {'kind': 'dialogue', 'name': m.group(1), 'mood': m.group(2) or '',
                'text': m.group(3).strip()}
    return {'kind': 'text', 'text': j}


BODY_KINDS = ('action', 'caption', 'vo', 'dialogue', 'text')
