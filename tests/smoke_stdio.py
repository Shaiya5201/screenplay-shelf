# -*- coding: utf-8 -*-
"""stdio 冒烟：起 server.py，握手、列工具、调工具并做内容断言。
先把 examples/demo.md 复制进 books/demo.md（或用 SHELF_BOOK 指定库里已有的书）。
"""
import os
import sys

for _s in (sys.stdout, sys.stderr):
    try:
        _s.reconfigure(encoding='utf-8', errors='replace')
    except Exception:
        pass

import anyio
from mcp import ClientSession
from mcp.client.stdio import StdioServerParameters, stdio_client

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
BOOK = os.environ.get('SHELF_BOOK', 'demo.md')


def text(res):
    parts = []
    for c in res.content:
        t = getattr(c, 'text', None)
        if t:
            parts.append(t)
    return '\n'.join(parts)


def expect(cond, msg):
    if not cond:
        raise AssertionError(msg)


async def main():
    params = StdioServerParameters(command=sys.executable,
                                   args=['server.py', '--transport', 'stdio'], cwd=ROOT)
    async with stdio_client(params) as (r, w):
        async with ClientSession(r, w) as s:
            await s.initialize()
            tools = await s.list_tools()
            names = [t.name for t in tools.tools]
            expect(set(names) == {'open_panel', 'add_book', 'list_books', 'toc', 'find', 'read'},
                   'unexpected tools: %r' % names)
            by_name = {t.name: t for t in tools.tools}
            for name, t in by_name.items():
                expect(t.annotations is not None, '%s missing annotations' % name)
                a = t.annotations
                expect(isinstance(a.read_only_hint, bool) and isinstance(a.destructive_hint, bool)
                       and isinstance(a.idempotent_hint, bool) and isinstance(a.open_world_hint, bool),
                       '%s annotations not all explicit booleans: %r' % (name, a))
            expect(by_name['list_books'].annotations.read_only_hint is True, 'list_books should be read-only')
            expect(by_name['add_book'].annotations.destructive_hint is True, 'add_book should be destructive')
            print('TOOLS:', names)

            out = text(await s.call_tool('list_books', {}))
            print('--- list_books ---\n' + out)
            expect('《%s》' % BOOK in out, 'list_books missing book %s' % BOOK)

            out = text(await s.call_tool('toc', {'book': BOOK, 'ep': 1}))
            print('--- toc(ep=1) ---\n' + out)
            expect('第1集' in out and '咖啡馆' in out, 'toc(ep=1) did not return episode/scene info')

            out = text(await s.call_tool('find', {'book': BOOK, 'query': '笔记本', 'limit': 3}))
            print('--- find(笔记本) ---\n' + out)
            expect('共 ' in out and '笔记本' in out, 'find did not return hits')

            out = text(await s.call_tool('read', {'book': BOOK, 'ep': 1, 'scene': 1}))
            print('--- read(ep=1 scene=1) ---\n' + out[:500])
            expect('咖啡馆' in out and '林夏' in out, 'read(ep=1 scene=1) missing scene text')

            out = text(await s.call_tool('read', {'book': BOOK, 'ep': 1, 'start': 3, 'end': 3}))
            print('--- read(start=3 end=3) ---\n' + out)
            expect(out.startswith('3| '), 'read(start,end) missing line number')

            out = text(await s.call_tool('toc', {'book': '__no_such_book__', 'ep': 1}))
            expect('没有' in out, 'missing book should report an error message')
            print('MISSING BOOK ->', out[:80])


if __name__ == '__main__':
    try:
        anyio.run(main)
    except AssertionError as e:
        print('FAIL:', e, file=sys.stderr)
        sys.exit(1)
    print('SMOKE_STDIO_OK')
