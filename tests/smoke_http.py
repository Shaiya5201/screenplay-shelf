# -*- coding: utf-8 -*-
"""HTTP 冒烟：连已经跑起来的 server.py --transport http。做内容断言。
先把 examples/demo.md 复制进 books/demo.md（或用 SHELF_BOOK / SHELF_URL 指定）。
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
from mcp.client.streamable_http import streamable_http_client

URL = os.environ.get('SHELF_URL', 'http://127.0.0.1:8787/mcp')
BOOK = os.environ.get('SHELF_BOOK', 'demo.md')


def text(res):
    return '\n'.join(getattr(c, 'text', '') for c in res.content if getattr(c, 'text', None))


def expect(cond, msg):
    if not cond:
        raise AssertionError(msg)


async def main():
    async with streamable_http_client(URL) as (r, w):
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
            print(out)
            expect('《%s》' % BOOK in out, 'list_books missing book %s' % BOOK)

            out = text(await s.call_tool('toc', {'book': BOOK, 'ep': 1}))
            expect('第1集' in out and '咖啡馆' in out, 'toc(ep=1) did not return episode/scene info')

            out = text(await s.call_tool('find', {'book': BOOK, 'query': '林夏', 'kind': 'char', 'limit': 5}))
            print(out)
            expect('共 ' in out and '林夏' in out, 'find(char) did not return hits')

            out = text(await s.call_tool('read', {'book': BOOK, 'ep': 1, 'scene': 1}))
            expect('咖啡馆' in out and '林夏' in out, 'read(ep=1 scene=1) missing scene text')

            out = text(await s.call_tool('toc', {'book': '__no_such_book__', 'ep': 1}))
            expect('没有' in out, 'missing book should report an error message')


if __name__ == '__main__':
    try:
        anyio.run(main)
    except AssertionError as e:
        print('FAIL:', e, file=sys.stderr)
        sys.exit(1)
    print('SMOKE_HTTP_OK')
