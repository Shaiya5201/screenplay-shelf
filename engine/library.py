# -*- coding: utf-8 -*-
"""剧本库：扫 books 目录，一个文件或一个目录算一本书。"""
import os

from .book import Book, _natkey, TEXT_EXTS


def validate_book(path, name):
    """把待入库的文件或目录试读成一本书，读不成抛异常。

    MCP add_book 和面板上传共用这一道校验：先读通，才允许落到正式位置。
    """
    if os.path.isdir(path):
        allowed = []
        for f in sorted(os.listdir(path), key=_natkey):
            fp = os.path.join(path, f)
            if os.path.islink(fp) or not os.path.isfile(fp):
                continue
            if os.path.splitext(f)[1].lower() in TEXT_EXTS:
                allowed.append(f)
        if not allowed:
            raise ValueError('这个文件夹里没有可导入的 .md / .txt / .docx 文件。')
        book = Book(name, path)
    else:
        if os.path.splitext(name)[1].lower() not in TEXT_EXTS:
            raise ValueError('只收 .md / .txt / .docx，收到的是 %s' % name)
        book = Book(name, path)
    if book.n_lines == 0 or not any(t.strip() for t, _, _ in book.lines):
        raise ValueError('文件里没有可读的内容')
    return book


class Library:
    def __init__(self, root):
        self.root = root
        self.books = {}
        self.errors = {}
        self.on_reload = None       # 库变了以后回调（server 用来落状态文件）
        self.reload()

    def reload(self):
        self.books = {}
        self.errors = {}
        if not os.path.isdir(self.root):
            return
        for name in sorted(os.listdir(self.root), key=_natkey):
            p = os.path.join(self.root, name)
            if os.path.isdir(p):
                key = name
            elif os.path.isfile(p) and os.path.splitext(name)[1].lower() in TEXT_EXTS:
                key = name          # 完整文件名做稳定标识：同名的另一个扩展名进来也不换指向
            else:
                continue
            try:
                self.books[key] = Book(key, p)
            except Exception as e:  # 一本坏书不拖垮整库
                self.errors[key] = '%s: %s' % (type(e).__name__, e)
        if self.on_reload:
            try:
                self.on_reload()
            except Exception:
                pass

    def resolve(self, name):
        """书名解析，返回 (book, err)。

        完整文件名／目录名精确命中；短名（去掉扩展名）只在唯一命中时解析，
        同名的多个扩展名（twin.md / twin.txt）并存时列候选，不猜。
        """
        if not name:
            return None, '没有指定书名。'
        if name in self.books:
            return self.books[name], None
        q = Book._norm(name)
        if q:
            exact = [k for k in self.books
                     if Book._norm(k) == q or Book._norm(os.path.splitext(k)[0]) == q]
            if len(exact) == 1:
                return self.books[exact[0]], None
            if len(exact) > 1:
                return None, '《%s》对应多本书：%s。请写完整文件名。' % (name, '、'.join(exact))
            fuzzy = [k for k in self.books if q in Book._norm(k)]
            if len(fuzzy) == 1:
                return self.books[fuzzy[0]], None
            if len(fuzzy) > 1:
                return None, '《%s》匹配到多本书：%s。请写全一点。' % (name, '、'.join(fuzzy))
        return None, '剧本库里没有《%s》。现有：%s' % (name, '、'.join(self.names()) or '（空）')

    def get(self, name):
        b, _ = self.resolve(name)
        return b

    def names(self):
        return list(self.books.keys())
