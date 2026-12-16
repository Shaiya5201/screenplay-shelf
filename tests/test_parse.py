# -*- coding: utf-8 -*-
"""Pure unit tests for the line classifier (no MCP / no network)."""
import os
import sys

for _s in (sys.stdout, sys.stderr):
    try:
        _s.reconfigure(encoding='utf-8', errors='replace')
    except Exception:
        pass

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)

from engine import parse  # noqa: E402


def test_episode_headers():
    assert parse.classify('第1集 初次见面')['kind'] == 'ep'
    assert parse.classify('第1集 初次见面')['no'] == 1
    assert parse.classify('第12章')['unit'] == '章'


def test_scene_headers():
    for line in ('场景1', '场景 2', '第1场'):
        assert parse.classify(line)['kind'] == 'scene_no', line
    assert parse.classify('第1场')['no'] == 1
    assert parse.classify('场景 2')['no'] == 2
    c = parse.classify('1-1 山谷-吊桥 清晨 外')
    assert c['kind'] == 'scene_no' and c['no'] == 1 and c['ep'] == 1 and c['place'] == '山谷-吊桥' and c['time'] == '清晨' and c['inout'] == '外'


def test_scene_info_and_cast():
    c = parse.classify('场景：咖啡馆 日 内')
    assert c['kind'] == 'scene_info' and c['place'] == '咖啡馆'
    assert c['time'] == '日' and c['inout'] == '内'
    assert parse.classify('人物：林夏、陆遥')['names'] == ['林夏', '陆遥']


def test_action_and_dialogue():
    assert parse.classify('△ 林夏坐在窗边')['kind'] == 'action'
    d = parse.classify('陆遥（微笑）：你好')
    assert d['kind'] == 'dialogue' and d['name'] == '陆遥' and d['text'] == '你好'


def test_cn2int():
    assert parse.cn2int('十二') == 12
    assert parse.cn2int('二十三') == 23
    assert parse.cn2int('一百零五') == 105
    assert parse.cn2int('12') == 12
    assert parse.cn2int('') == 0


def test_reconstructed_headers():
    c = parse.classify('### 第1场｜00:00–00:35｜内景·客厅｜日')
    assert c['kind'] == 'scene_no' and c['no'] == 1
    assert c['place'] == '客厅' and c['time'] == '日' and c['inout'] == '内景'
    assert parse.strip_md('### 第1场') == '第1场'


def test_vo_caption_and_parentheses():
    assert parse.classify('【闪回】')['kind'] == 'caption'
    c = parse.classify('VO：你好')
    assert c['kind'] == 'vo' and c['text'] == '你好'
    assert parse.split_names('小A（监控画面、回忆）、小B') == ['小A（监控画面、回忆）', '小B']
    assert parse.split_names('小A（回忆,笑）、小B') == ['小A（回忆,笑）', '小B']


def test_scene_without_inout():
    c = parse.classify('1-1 咖啡馆 日')
    assert c['kind'] == 'scene_no' and c['no'] == 1
    assert c['place'] == '咖啡馆' and c['time'] == '日' and c['inout'] == ''


def test_scene_header_space_info():
    c = parse.classify('场景1 内景 客厅 日')
    assert c['kind'] == 'scene_no' and c['no'] == 1
    assert c['place'] == '客厅' and c['time'] == '日' and c['inout'] == '内景'
    c = parse.classify('第1场 内景 厨房 日')
    assert c['kind'] == 'scene_no' and c['place'] == '厨房' and c['time'] == '日' and c['inout'] == '内景'
    c = parse.classify('1-1 内景 客厅 夜')
    assert c['kind'] == 'scene_no' and c['place'] == '客厅' and c['time'] == '夜' and c['inout'] == '内景'
    c = parse.classify('场景1｜内景·客厅｜日')
    assert c['kind'] == 'scene_no' and c['place'] == '客厅' and c['time'] == '日' and c['inout'] == '内景'
    assert parse.classify('第1次见面')['kind'] == 'text'


def test_colon_heading_and_cast_labels():
    c = parse.classify('第1集：归来')
    assert c['kind'] == 'ep' and c['no'] == 1
    assert parse.classify('角色：苏晚')['kind'] == 'charlist'
    assert parse.classify('角色：苏晚')['names'] == ['苏晚']
    assert parse.classify('出场人物：苏晚、李四')['names'] == ['苏晚', '李四']
    d = parse.classify('苏晚(冷声)：你好')
    assert d['kind'] == 'dialogue' and d['name'] == '苏晚' and d['mood'] == '冷声' and d['text'] == '你好'
    d = parse.classify('甲：第一集')
    assert d['kind'] == 'dialogue' and d['name'] == '甲' and d['text'] == '第一集'


if __name__ == '__main__':
    for name, fn in list(globals().items()):
        if name.startswith('test_') and callable(fn):
            fn()
            print('PASS', name)
