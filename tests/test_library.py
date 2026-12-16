# -*- coding: utf-8 -*-
"""Library: full filename is the stable id; short stems resolve only when unambiguous."""
import os
import sys

for _s in (sys.stdout, sys.stderr):
    try:
        _s.reconfigure(encoding='utf-8', errors='replace')
    except Exception:
        pass
import tempfile

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)

from engine.library import Library, validate_book  # noqa: E402
from engine.book import _natkey  # noqa: E402

DEMO = '第1集 测试\n场景1\n场景：房间 日 内\n人物：甲\n△ 甲站着。\n'


def main():
    d = tempfile.mkdtemp(prefix='shelf-lib-')
    with open(os.path.join(d, 'twin.txt'), 'w', encoding='utf-8') as f:
        f.write(DEMO)
    lib = Library(d)
    assert lib.names() == ['twin.txt'], lib.names()
    b, err = lib.resolve('twin')
    assert err is None and b is lib.books['twin.txt'], (err, b)
    assert lib.get('twin') is lib.books['twin.txt']

    # 同名的另一个扩展名进来：旧书的标识不换指向，短名变成歧义并列候选
    with open(os.path.join(d, 'twin.md'), 'w', encoding='utf-8') as f:
        f.write(DEMO)
    lib.reload()
    assert set(lib.books) == {'twin.md', 'twin.txt'}, lib.names()
    assert os.path.basename(lib.books['twin.txt'].path) == 'twin.txt'
    assert os.path.basename(lib.books['twin.md'].path) == 'twin.md'
    b, err = lib.resolve('twin')
    assert b is None and err and 'twin.md' in err and 'twin.txt' in err, (b, err)
    assert lib.get('twin') is None
    assert lib.resolve('twin.txt')[0] is lib.books['twin.txt']
    assert lib.resolve('twin.md')[0] is lib.books['twin.md']

    # 自然排序：数字文件名按数字，其他按名字
    assert sorted(['10.txt', '2.txt', 'a.txt'], key=_natkey) == ['2.txt', '10.txt', 'a.txt']

    # validate_book：空目录、空文件拒绝；正常文件和目录通过
    empty_dir = os.path.join(d, 'empty_dir')
    os.makedirs(empty_dir)
    try:
        validate_book(empty_dir, 'empty_dir')
        raise AssertionError('empty dir should be rejected')
    except ValueError:
        pass
    empty_txt = os.path.join(d, 'empty.txt')
    with open(empty_txt, 'w', encoding='utf-8') as f:
        pass
    try:
        validate_book(empty_txt, 'empty.txt')
        raise AssertionError('empty file should be rejected')
    except ValueError:
        pass
    good_txt = os.path.join(d, 'good.txt')
    with open(good_txt, 'w', encoding='utf-8') as f:
        f.write(DEMO)
    assert validate_book(good_txt, 'good.txt').n_lines > 0

    # 目录书含符号链接时忽略链接文件
    link_dir = os.path.join(d, 'linkdir')
    os.makedirs(link_dir)
    with open(os.path.join(link_dir, 'real.txt'), 'w', encoding='utf-8') as f:
        f.write(DEMO)
    link_path = os.path.join(link_dir, 'link.txt')
    with open(link_path, 'w', encoding='utf-8') as f:
        f.write(DEMO)
    from unittest.mock import patch
    import engine.book as book_mod
    with patch.object(book_mod, '_islink', side_effect=lambda p: os.path.abspath(p) == os.path.abspath(link_path)):
        b = book_mod.Book('linkdir', link_dir)
    assert set(x[1] for x in b.lines) == {'real.txt'}, [x[1] for x in b.lines]
    print('TEST_LIBRARY_OK')


if __name__ == '__main__':
    main()
