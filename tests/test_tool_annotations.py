# -*- coding: utf-8 -*-
"""MCP tool annotations: all six tools must declare all four behaviour hints explicitly.

Hosts use these hints to warn users before invoking a tool; M8ven and OpenAI's directory
require all four booleans on every tool. Keep this list in sync with server.py.
"""
import asyncio
import os
import sys

for _s in (sys.stdout, sys.stderr):
    try:
        _s.reconfigure(encoding='utf-8', errors='replace')
    except Exception:
        pass

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)

import tempfile

os.environ['LOCALAPPDATA'] = tempfile.mkdtemp(prefix='shelf-ann-state-')
os.environ['SHELF_BOOKS'] = tempfile.mkdtemp(prefix='shelf-ann-books-')

import server  # noqa: E402

EXPECTED = {
    # name: (readOnlyHint, destructiveHint, idempotentHint, openWorldHint)
    'open_panel': (False, False, False, False),
    'add_book': (False, True, False, False),
    'list_books': (True, False, True, False),
    'toc': (True, False, True, False),
    'find': (True, False, True, False),
    'read': (True, False, True, False),
}
ALIASES = ('readOnlyHint', 'destructiveHint', 'idempotentHint', 'openWorldHint')


def main():
    tools = asyncio.run(server.srv.list_tools())
    names = {t.name for t in tools}
    assert names == set(EXPECTED), 'unexpected tools: %r' % names
    for t in tools:
        assert t.annotations is not None, '%s has no annotations' % t.name
        dumped = t.annotations.model_dump(by_alias=True)
        for key in ALIASES:
            assert key in dumped, '%s missing %s' % (t.name, key)
            assert isinstance(dumped[key], bool), '%s.%s is not bool: %r' % (t.name, key, dumped[key])
        got = tuple(dumped[k] for k in ALIASES)
        assert got == EXPECTED[t.name], '%s annotations %r != %r' % (t.name, got, EXPECTED[t.name])
        if dumped['readOnlyHint']:
            assert dumped['destructiveHint'] is False, '%s is read-only but destructive' % t.name
    print('TOOL_ANNOTATIONS_OK: %d tools' % len(tools))


if __name__ == '__main__':
    main()
