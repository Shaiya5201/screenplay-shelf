# -*- coding: utf-8 -*-
"""Unit tests for add_book safety guards (no MCP/network). Uses an isolated temp library."""
import os
import shutil
import sys

for _s in (sys.stdout, sys.stderr):
    try:
        _s.reconfigure(encoding='utf-8', errors='replace')
    except Exception:
        pass
import tempfile
import zipfile

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)

STATE_DIR = tempfile.mkdtemp(prefix='shelf-state-')
LIB_DIR = tempfile.mkdtemp(prefix='shelf-books-')
os.environ['LOCALAPPDATA'] = STATE_DIR
os.environ['SHELF_BOOKS'] = LIB_DIR

import server  # noqa: E402


def make_docx(path, text='第1集 测试'):
    xml = ('<?xml version="1.0" encoding="UTF-8" standalone="yes"?>'
           '<w:document xmlns:w="http://schemas.openxmlformats.org/wordprocessingml/2006/main">'
           '<w:body><w:p><w:r><w:t>%s</w:t></w:r></w:p></w:body></w:document>' % text)
    with zipfile.ZipFile(path, 'w') as z:
        z.writestr('word/document.xml', xml)


def main():
    books = server.BOOKS
    assert os.path.abspath(books) == os.path.abspath(LIB_DIR), books
    outside = tempfile.mkdtemp(prefix='shelf-src-')
    name = 'import-demo.md'
    dst = os.path.join(books, name)
    try:
        src = os.path.join(outside, 'import-demo.md')
        with open(src, 'w', encoding='utf-8') as f:
            f.write('第1集 测试\n场景1\n场景：房间 日 内\n人物：甲\n△ 甲站着。\n')
        r = server.add_book(src)
        assert '已入库' in r, r
        assert os.path.isfile(os.path.join(books, name)), 'imported file missing'
        r = server.add_book(src)
        assert '已经有' in r, r
        r = server.add_book(src, overwrite=True)
        assert '已入库' in r, r

        bad = os.path.join(outside, 'bad.exe')
        with open(bad, 'wb') as f:
            f.write(b'x')
        r = server.add_book(bad)
        assert '只收' in r, r

        r = server.add_book(books)
        assert '不能从剧本库自身导入' in r, r
        r = server.add_book(os.path.dirname(books))
        assert '不能从剧本库自身导入' in r, r

        # broken DOCX with overwrite=True must not replace the good book
        good_docx = os.path.join(outside, 'book.docx')
        make_docx(good_docx)
        r = server.add_book(good_docx)
        assert '已入库' in r, r
        dst_docx = os.path.join(books, 'book.docx')
        before = open(dst_docx, 'rb').read()
        bad_dir = os.path.join(outside, 'broken')
        os.makedirs(bad_dir)
        bad_docx = os.path.join(bad_dir, 'book.docx')
        with open(bad_docx, 'wb') as f:
            f.write(b'this is not a zip file')
        r = server.add_book(bad_docx, overwrite=True)
        assert '已入库' not in r and '收不进来' in r, r
        assert open(dst_docx, 'rb').read() == before, 'broken docx overwrote good book'
        assert 'book.docx' in server.lib.books, server.lib.names()
        assert not server.lib.errors, server.lib.errors

        # directory import: only allowed flat files are copied
        d = os.path.join(outside, 'episodes')
        os.makedirs(d)
        for n in ('1.md', '2.txt', 'cover.jpg'):
            with open(os.path.join(d, n), 'w', encoding='utf-8') as f:
                f.write('第1集\n场景1\n场景：房间 日 内\n人物：甲\n△ 甲站着。\n')
        r = server.add_book(d, overwrite=True)
        assert '已入库' in r, r
        out_d = os.path.join(books, 'episodes')
        assert os.path.isdir(out_d)
        assert sorted(os.listdir(out_d)) == ['1.md', '2.txt'], os.listdir(out_d)
    finally:
        for p in (dst, os.path.join(books, 'episodes'), os.path.join(books, 'book.docx')):
            try:
                if os.path.isdir(p):
                    shutil.rmtree(p)
                elif os.path.exists(p):
                    os.remove(p)
            except OSError:
                pass
        shutil.rmtree(outside, ignore_errors=True)
        shutil.rmtree(LIB_DIR, ignore_errors=True)
        shutil.rmtree(STATE_DIR, ignore_errors=True)
    print('TEST_ADD_BOOK_OK')


if __name__ == '__main__':
    main()
