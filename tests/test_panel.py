# -*- coding: utf-8 -*-
"""Tests for the local management panel: auth, origin check, upload/overwrite, delete.

Runs against an isolated temp library and a free panel port, so it never touches
the user's books/ or a running instance.
"""
import base64
import io
import json
import os
import re
import shutil
import socket
import subprocess
import sys

for _s in (sys.stdout, sys.stderr):
    try:
        _s.reconfigure(encoding='utf-8', errors='replace')
    except Exception:
        pass
import tempfile
import time
import urllib.error
import urllib.request
import zipfile

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
os.chdir(ROOT)


def free_port():
    s = socket.socket()
    s.bind(('127.0.0.1', 0))
    p = s.getsockname()[1]
    s.close()
    return p


def make_docx_bytes(text='第1集 测试'):
    xml = ('<?xml version="1.0" encoding="UTF-8" standalone="yes"?>'
           '<w:document xmlns:w="http://schemas.openxmlformats.org/wordprocessingml/2006/main">'
           '<w:body><w:p><w:r><w:t>%s</w:t></w:r></w:p></w:body></w:document>' % text)
    buf = io.BytesIO()
    with zipfile.ZipFile(buf, 'w') as z:
        z.writestr('word/document.xml', xml)
    return buf.getvalue()


def req(method, url, data=None, headers=None):
    h = dict(headers or {})
    body = None
    if data is not None:
        body = json.dumps(data).encode('utf-8')
        h.setdefault('Content-Type', 'application/json')
    r = urllib.request.Request(url, data=body, headers=h, method=method)
    try:
        with urllib.request.urlopen(r, timeout=5) as resp:
            return resp.status, resp.read().decode('utf-8', 'replace')
    except urllib.error.HTTPError as e:
        return e.code, e.read().decode('utf-8', 'replace')


def main():
    demo = 'examples/demo.md'
    books_dir = tempfile.mkdtemp(prefix='shelf-books-')
    book_dst = os.path.join(books_dir, '_panel_test.md')
    shutil.copy2(demo, book_dst)
    plain_dir = os.path.join(books_dir, '_panel_plain')
    os.makedirs(plain_dir)
    with open(os.path.join(plain_dir, '1.txt'), 'w', encoding='utf-8') as f:
        f.write('甲：你好')
    with open(os.path.join(plain_dir, '2.txt'), 'w', encoding='utf-8') as f:
        f.write('乙：好')
    with open(os.path.join(books_dir, '_panel_novel.md'), 'w', encoding='utf-8') as f:
        f.write('第1章 标题\n正文')
    state_dir = tempfile.mkdtemp(prefix='shelf-state-')
    env = dict(os.environ, LOCALAPPDATA=state_dir, SHELF_BOOKS=books_dir)
    port = free_port()
    panel_port = free_port()
    p = subprocess.Popen([sys.executable, 'server.py', '--transport', 'http', '--port', str(port),
                          '--panel-port', str(panel_port), '--no-window'],
                         env=env, stdout=subprocess.PIPE, stderr=subprocess.PIPE)
    base = 'http://127.0.0.1:%d' % panel_port
    try:
        for _ in range(80):
            try:
                st, _ = req('GET', base + '/api/health')
                if st == 200:
                    break
            except Exception:
                pass
            time.sleep(0.25)
        else:
            raise AssertionError('panel did not start')

        st, html = req('GET', base + '/')
        assert st == 200 and 'Screenplay Shelf' in html
        m = re.search(r'const TOKEN = "([^"]+)"', html)
        assert m, 'token missing from page'
        tok = m.group(1)
        auth = {'X-Shelf-Token': tok}

        st, _ = req('GET', base + '/api/books')
        assert st == 401, st
        st, _ = req('GET', base + '/api/books', headers={'X-Shelf-Token': 'wrong'})
        assert st == 401, st
        st, body = req('GET', base + '/api/books', headers=auth)
        assert st == 200 and '_panel_test.md' in body, (st, body)
        dd0 = json.loads(body)
        b0 = next(b for b in dd0['books'] if b['name'] == '_panel_test.md')
        assert re.fullmatch(r'\d{4}-\d{2}-\d{2} \d{2}:\d{2}', b0.get('updated') or ''), b0
        pb = next(b for b in dd0['books'] if b['name'] == '_panel_plain')
        assert pb['eps'] == 2 and pb['unit'] == '集', pb
        nb = next(b for b in dd0['books'] if b['name'] == '_panel_novel.md')
        assert nb['eps'] == 1 and nb['unit'] == '章', nb

        st, _ = req('POST', base + '/api/delete', {'name': '_panel_test.md'},
                    headers={**auth, 'Origin': 'http://evil.example'})
        assert st == 403, st
        st, _ = req('POST', base + '/api/delete', {'name': '_panel_test.md'},
                    headers={'X-Shelf-Token': 'wrong', 'Origin': base})
        assert st == 401, st
        st, body = req('POST', base + '/api/delete', {'name': 'no-such-book'}, headers={**auth, 'Origin': base})
        assert st == 404, (st, body)

        b64 = base64.b64encode(open(demo, 'rb').read()).decode()
        st, body = req('POST', base + '/api/upload', {'name': '_panel_test.md', 'b64': b64},
                       headers={**auth, 'Origin': base})
        d = json.loads(body)
        assert st == 200 and not d.get('ok') and d.get('exists') is True, (st, d)
        st, body = req('POST', base + '/api/upload', {'name': '_panel_test.md', 'b64': b64, 'overwrite': True},
                       headers={**auth, 'Origin': base})
        assert st == 200 and json.loads(body).get('ok'), (st, body)
        st, body = req('POST', base + '/api/upload', {'name': 'bad.exe', 'b64': b64},
                       headers={**auth, 'Origin': base})
        assert st == 200 and not json.loads(body).get('ok'), (st, body)
        blank = base64.b64encode(b'  \n\n').decode()
        st, body = req('POST', base + '/api/upload', {'name': '_blank.md', 'b64': blank},
                       headers={**auth, 'Origin': base})
        assert st == 200 and not json.loads(body).get('ok'), (st, body)
        assert not os.path.exists(os.path.join(books_dir, '_blank.md'))

        # broken DOCX overwrite via panel: rejected, good book bytes unchanged
        st, body = req('POST', base + '/api/upload',
                       {'name': '_panel_test.docx', 'b64': base64.b64encode(make_docx_bytes()).decode()},
                       headers={**auth, 'Origin': base})
        assert st == 200 and json.loads(body).get('ok'), (st, body)
        docx_dst = os.path.join(books_dir, '_panel_test.docx')
        before = open(docx_dst, 'rb').read()
        st, body = req('POST', base + '/api/upload',
                       {'name': '_panel_test.docx', 'b64': base64.b64encode(b'not a zip').decode(),
                        'overwrite': True},
                       headers={**auth, 'Origin': base})
        d = json.loads(body)
        assert st == 200 and not d.get('ok'), (st, d)
        assert open(docx_dst, 'rb').read() == before, 'broken docx overwrote good upload'
        st, body = req('GET', base + '/api/books', headers=auth)
        dd = json.loads(body)
        assert any(b['name'] == '_panel_test.docx' for b in dd['books']) and not dd['errors'], dd

        # rename auth & validation
        st, _ = req('POST', base + '/api/rename', {'name': '_panel_test.md', 'new_name': 'nope'},
                    headers={'Origin': base})
        assert st == 401, st
        st, _ = req('POST', base + '/api/rename', {'name': '_panel_test.md', 'new_name': 'nope'},
                    headers={'X-Shelf-Token': 'wrong', 'Origin': base})
        assert st == 401, st
        st, _ = req('POST', base + '/api/rename', {'name': '_panel_test.md', 'new_name': 'nope'},
                    headers={**auth, 'Origin': 'http://evil.example'})
        assert st == 403, st
        for bad_name in ('', '   ', '.', '..', '.hidden', 'a/b', 'a\\b', '../escape', 'bad:name'):
            st, body = req('POST', base + '/api/rename',
                           {'name': '_panel_test.md', 'new_name': bad_name},
                           headers={**auth, 'Origin': base})
            assert st == 400 and not json.loads(body).get('ok'), (bad_name, st, body)

        # rename target exists -> rejected without overwriting
        st, body = req('POST', base + '/api/upload', {'name': '_existing.md', 'b64': b64},
                       headers={**auth, 'Origin': base})
        assert st == 200 and json.loads(body).get('ok'), (st, body)
        st, body = req('POST', base + '/api/rename',
                       {'name': '_panel_test.md', 'new_name': '_existing'},
                       headers={**auth, 'Origin': base})
        assert st == 409 and not json.loads(body).get('ok'), (st, body)
        assert os.path.exists(book_dst) and os.path.exists(os.path.join(books_dir, '_existing.md'))

        # rename file book succeeds and preserves extension
        st, body = req('POST', base + '/api/rename',
                       {'name': '_panel_test.md', 'new_name': '_renamed_book'},
                       headers={**auth, 'Origin': base})
        d = json.loads(body)
        assert st == 200 and d.get('ok') and d.get('name') == '_renamed_book.md', (st, d)
        assert re.fullmatch(r'\d{4}-\d{2}-\d{2} \d{2}:\d{2}', d.get('updated') or ''), d
        renamed_dst = os.path.join(books_dir, '_renamed_book.md')
        assert not os.path.exists(book_dst) and os.path.exists(renamed_dst)
        st, body = req('GET', base + '/api/books', headers=auth)
        dd = json.loads(body)
        rb = next((b for b in dd['books'] if b['name'] == '_renamed_book.md'), None)
        assert rb and re.fullmatch(r'\d{4}-\d{2}-\d{2} \d{2}:\d{2}', rb.get('updated') or ''), dd

        # folder book updated (max inner mtime) and rename directly without adding extension
        folder_old = os.path.join(books_dir, '_folder_old')
        os.makedirs(folder_old)
        shutil.copy2(demo, os.path.join(folder_old, 'ep1.md'))
        st, body = req('POST', base + '/api/delete', {'name': '_existing.md'}, headers={**auth, 'Origin': base})
        assert st == 200 and json.loads(body).get('ok'), (st, body)
        st, body = req('GET', base + '/api/books', headers=auth)
        fb = next((b for b in json.loads(body)['books'] if b['name'] == '_folder_old'), None)
        assert fb and re.fullmatch(r'\d{4}-\d{2}-\d{2} \d{2}:\d{2}', fb.get('updated') or ''), body
        st, body = req('POST', base + '/api/rename',
                       {'name': '_folder_old', 'new_name': '_folder_new'},
                       headers={**auth, 'Origin': base})
        d = json.loads(body)
        assert st == 200 and d.get('ok') and d.get('name') == '_folder_new', (st, d)
        assert not os.path.exists(folder_old) and os.path.isdir(os.path.join(books_dir, '_folder_new'))

        st, body = req('POST', base + '/api/delete', {'name': '_renamed_book.md'}, headers={**auth, 'Origin': base})
        assert st == 200 and json.loads(body).get('ok'), (st, body)
        assert not os.path.exists(renamed_dst), 'book file was not deleted'

        state = json.load(open(os.path.join(state_dir, 'shelf', 'state.json'), encoding='utf-8'))
        assert state['mcp'] == 'http://127.0.0.1:%d/mcp' % port, state['mcp']
        assert state['panel'] == base + '/', state['panel']
        print('TEST_PANEL_OK (port', port, 'panel', panel_port, ')')
    finally:
        p.terminate()
        try:
            p.wait(timeout=5)
        except subprocess.TimeoutExpired:
            p.kill()
        shutil.rmtree(books_dir, ignore_errors=True)
        shutil.rmtree(state_dir, ignore_errors=True)


if __name__ == '__main__':
    main()
