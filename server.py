# -*- coding: utf-8 -*-
"""shelf —— 给 AI 翻书的本地剧本库（MCP server）。

工具：list_books / toc / find / read / add_book / open_panel。
任意支持本机 stdio 或回环 HTTP 的 MCP 客户端（Claude Code、Codex CLI 及支持本地 HTTP MCP 的桌面端）都可以接入；
数据全在本机，不连外网。
"""
import argparse
import json
import os
import secrets
import shutil
import sys
import tempfile
import threading
import time
import webbrowser

# --windowed 打包后没有控制台，stdout/stderr 是 None，任何 logging 初始化一碰就死
if sys.stdout is None:
    sys.stdout = open(os.devnull, 'w', encoding='utf-8')
if sys.stderr is None:
    sys.stderr = sys.stdout

from mcp.server.mcpserver import MCPServer
from mcp.types import ToolAnnotations

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from engine.book import Book  # noqa: E402
from engine.library import Library, validate_book  # noqa: E402
from engine.panel import make_panel_app  # noqa: E402

if getattr(sys, 'frozen', False):
    ROOT = os.path.dirname(sys.executable)   # exe 版：剧本库在 exe 旁边
else:
    ROOT = os.path.dirname(os.path.abspath(__file__))
BOOKS = os.path.abspath(os.environ.get('SHELF_BOOKS') or os.path.join(ROOT, 'books'))
PANEL_PORT = 8788
PANEL_URL = 'http://127.0.0.1:%d/' % PANEL_PORT
PANEL_TOKEN = secrets.token_urlsafe(24)
MCP_PORT = 8787
ALLOWED_IMPORT_EXTS = ('.md', '.txt', '.docx')

os.makedirs(BOOKS, exist_ok=True)
lib = Library(BOOKS)

# 装在哪、有哪几本书：落一份状态给 AI 看。
# 新窗口/新会话里，AI 先读这个文件就知道「这台机器装过了、剧本库里有东西」；
# 没有这个文件，或者它说没有书，才当全新环境处理。
STATE_DIR = os.path.join(os.environ.get('LOCALAPPDATA') or os.path.expanduser('~'), 'shelf')
STATE_FILE = os.path.join(STATE_DIR, 'state.json')


def write_state():
    try:
        old = {}
        try:
            with open(STATE_FILE, encoding='utf-8') as f:
                old = json.load(f)
        except Exception:
            old = {}
        data = {
            'installed': True,
            'exe': sys.executable if getattr(sys, 'frozen', False) else os.path.abspath(__file__),
            'home': ROOT,
            'books_dir': BOOKS,
            'panel': PANEL_URL,
            'mcp': 'http://127.0.0.1:%d/mcp' % MCP_PORT,
            'books': [{'name': b.key, 'eps': b.episode_count(),
                       'lines': b.n_lines, 'chars': len(b.chars)} for b in lib.books.values()],
            'errors': lib.errors,
            'updated': time.strftime('%Y-%m-%d %H:%M:%S'),
        }
        # AI 自己填的字段（比如 connector 接上了没有）原样留着，别抹掉
        for k in ('connector', 'notes'):
            if k in old:
                data[k] = old[k]
        os.makedirs(STATE_DIR, exist_ok=True)
        with open(STATE_FILE, 'w', encoding='utf-8') as f:
            json.dump(data, f, ensure_ascii=False, indent=1)
        return data
    except Exception:
        return None


lib.on_reload = write_state


def start_panel():
    """管理页跑在独立线程，stdio 和 http 两种模式都有。"""
    import uvicorn
    app = make_panel_app(lib, BOOKS, PANEL_TOKEN, PANEL_PORT)

    def run():
        uvicorn.run(app, host='127.0.0.1', port=PANEL_PORT, log_level='warning')

    threading.Thread(target=run, daemon=True).start()


INSTRUCTIONS = """这是本机上的剧本库（shelf）。里面是剧本原文，工具只负责让你翻，不负责总结。

用法固定顺序：
0. open_panel —— 只在用户明确要求时调（「开一下剧本库」「上传页打开」「我要传东西」）。平时不要主动弹页面，用户不该被打扰。
0b. add_book —— 用户说「上传一下」「收纳一下」「把这本书收进来」，并且给了本机上的文件或文件夹路径，就调它把书收进剧本库（默认不覆盖同名）。
1. list_books —— 看剧本库里有哪几本。
2. toc —— 不懂结构就先要目录：不给 ep 是书目，给 ep 是那一集的场表（地点、时间、出场人物、行号范围）。
3. find —— 按人物、场景地点或原文词句定位，返回集/场/行号和原文；多文件书同时给出文件名、文件内行号和全书行号。
4. read —— 按定位读原文。给 ep+scene 读一场，只给 ep 读整集，给 start/end 按全书行号读区间（ep 可省）。

这台机器装在哪、剧本库里有哪几本，写在 %LOCALAPPDATA%\\shelf\\state.json（Windows）或 ~/shelf/state.json（macOS/Linux）里；换窗口、换会话都先看它。

规矩：
- 用户明确问到剧本内容（剧情、人物、某集/某场、原句）或正在聊库里某部剧本时，先 find 再 read，读到的原文才算数；不要凭印象或记忆复述剧情。
- 闲聊里顺口提一个名字、不是在问剧本的，不要检索；拿不准就先问一句。查的时候 find 用小的 limit（默认 3），read 只取需要的行（按全书行号读时传 book、start、end，ep 可省）。
- find 返回的行号（多文件书的「全书行」）直接喂给 read 的 start/end；多文件书按全书行读时 ep 可省。
- 找不到就换关键词再找，不猜；仍没有就写「暂未检索到」。
- 引用原文时带上集、场、行号。"""

srv = MCPServer('shelf', instructions=INSTRUCTIONS)


def _book(name):
    return lib.resolve(name)


def _inside(child, parent):
    try:
        return os.path.commonpath([os.path.abspath(child), os.path.abspath(parent)]) == os.path.abspath(parent)
    except ValueError:
        return False


# MCP 工具行为提示（annotations）：每个工具四个布尔值都显式写死，方便宿主客户端
# 在调用前提示用户。只读工具统一 readOnly=true / destructive=false / idempotent=true；
# 两个会动环境的工具单独标清楚。
READ_LOCAL = ToolAnnotations(read_only_hint=True, destructive_hint=False,
                             idempotent_hint=True, open_world_hint=False)


@srv.tool(annotations=ToolAnnotations(
    read_only_hint=False, destructive_hint=False, idempotent_hint=False,
    open_world_hint=False))
def open_panel() -> str:
    """把剧本库管理页弹到人眼前（上传、书单、删除）。只在用户明确要看的时候调，别主动开。"""
    webbrowser.open(PANEL_URL)
    return '已打开剧本库管理页：%s' % PANEL_URL


@srv.tool(annotations=ToolAnnotations(
    read_only_hint=False, destructive_hint=True, idempotent_hint=False,
    open_world_hint=False))
def add_book(path: str, overwrite: bool = False) -> str:
    """把本机上的一个剧本文件（.md/.txt/.docx）或一个整集文件夹收进剧本库：拷进 books/，立刻能翻。
    path 给绝对路径。同名已在剧本库里时默认不覆盖，要换版本才把 overwrite 设为 true。"""
    p = os.path.abspath(os.path.expanduser((path or '').strip().strip('"\'')))
    if not os.path.exists(p):
        return '没有这个路径：%s' % p
    if os.path.islink(p):
        return '不收链接路径，请给实际文件或文件夹。'
    books_abs = os.path.abspath(BOOKS)
    if _inside(p, books_abs) or _inside(books_abs, p):
        return '不能从剧本库自身导入（源路径与书库目录不能重叠）。'
    if os.path.dirname(p) == p:
        return '不能导入磁盘根目录。'
    name = os.path.basename(p.rstrip('\\/'))
    if not name or name.startswith('.'):
        return '文件名不合法。'
    src_is_dir = os.path.isdir(p)
    dst = os.path.join(books_abs, name)
    if os.path.exists(dst) and not overwrite:
        return '剧本库里已经有《%s》了。要换版本把 overwrite 设成 true，或者先把旧的删掉。' % name
    if os.path.exists(dst) and (os.path.isdir(dst) != src_is_dir):
        return '同名目标是%s，不能拿%s去覆盖。' % ('文件夹' if os.path.isdir(dst) else '文件',
                                                '文件夹' if src_is_dir else '文件')
    ext = '' if src_is_dir else os.path.splitext(name)[1].lower()
    parent = os.path.dirname(books_abs) or '.'
    os.makedirs(parent, exist_ok=True)
    tmp = backup = None
    try:
        if src_is_dir:
            files = []
            for f in sorted(os.listdir(p)):
                fp = os.path.join(p, f)
                if os.path.islink(fp) or not os.path.isfile(fp):
                    continue
                if os.path.splitext(f)[1].lower() in ALLOWED_IMPORT_EXTS:
                    files.append(f)
            if not files:
                return '这个文件夹里没有可导入的 .md / .txt / .docx 文件。'
            tmp = tempfile.mkdtemp(prefix='.shelf-import-', dir=parent)
            for f in files:
                shutil.copy2(os.path.join(p, f), os.path.join(tmp, f))
            validate_book(tmp, name)
        else:
            if ext not in ALLOWED_IMPORT_EXTS:
                return '只收 .md / .txt / .docx，收到的是 %s' % name
            # 临时文件必须带原扩展名，否则 Book 会把 .docx 当文本解析，坏文件也能混过校验
            fd, tmp = tempfile.mkstemp(prefix='.shelf-import-', suffix=ext, dir=parent)
            os.close(fd)
            shutil.copy2(p, tmp)
            validate_book(tmp, name)
        if os.path.exists(dst):
            backup = dst + '.shelf-backup-%d' % os.getpid()
            if os.path.exists(backup):
                backup = None
                return '同名备份路径已存在，先清理再试。'
            os.replace(dst, backup)
        try:
            os.replace(tmp, dst)
            tmp = None
        except Exception:
            if backup and os.path.exists(backup) and not os.path.exists(dst):
                os.replace(backup, dst)
                backup = None
            raise
        if backup and os.path.exists(backup):
            if os.path.isdir(backup):
                shutil.rmtree(backup)
            else:
                os.remove(backup)
        lib.reload()
        b, _ = lib.resolve(name)
        return '已入库：%s' % (b.stats() if b else name)
    except Exception as e:
        return '收不进来：%s: %s' % (type(e).__name__, e)
    finally:
        if tmp and os.path.exists(tmp):
            if os.path.isdir(tmp):
                shutil.rmtree(tmp, ignore_errors=True)
            else:
                try:
                    os.remove(tmp)
                except OSError:
                    pass


@srv.tool(annotations=READ_LOCAL)
def list_books() -> str:
    """列出剧本库里的所有书（书名、集数、行数、人物数）。先调这个，再决定问哪一本。"""
    if not lib.books:
        return '剧本库是空的。往 %s 里丢剧本文件或整集目录。' % BOOKS
    rows = [b.stats() for b in lib.books.values()]
    if lib.errors:
        rows.append('坏书：' + '；'.join('%s(%s)' % kv for kv in lib.errors.items()))
    return '\n'.join(rows)


@srv.tool(annotations=READ_LOCAL)
def toc(book: str, ep: int | None = None) -> str:
    """书的目录。不给 ep：书目，每集多少场、行号范围、出场人物。给 ep：那一集的场表（场号、地点、时间、内外、人物、行号范围）。"""
    b, err = _book(book)
    if err:
        return err
    return b.toc(ep)


@srv.tool(annotations=READ_LOCAL)
def find(book: str, query: str, kind: str = 'any', limit: int = 3) -> str:
    """在书里定位。kind=char 按括号外的人名找角色，place 找场景地点，text 找原文词句，any 全找。
    返回每条命中的类型、集、场、行号、原文。行号可以直接给 read 的 start/end。"""
    b, err = _book(book)
    if err:
        return err
    hits = b.find(query, kind=kind, limit=limit)
    total = getattr(b, 'last_find_total', len(hits))
    if not hits:
        return '暂未检索到「%s」。（kind=%s）' % (query, kind)
    multi = len({x[1] for x in b.lines}) > 1
    rows = []
    for h in hits:
        if multi:
            fname = h.get('file') or '-'
            fline = h.get('fline') if h.get('fline') is not None else '-'
            gline = h.get('line') if h.get('line') is not None else '-'
            filebit = '「%s」第%s行（全书行%s）' % (fname, fline, gline)
            if h.get('ep') is None:
                loc = filebit
            else:
                loc = 'EP%s 场%s %s' % (h['ep'], h['scene'] if h['scene'] is not None else '-', filebit)
        elif h.get('ep') is None:
            if h.get('file'):
                loc = '「%s」第%s行' % (h['file'], h.get('fline') if h.get('fline') is not None else '-')
            else:
                loc = '行%s' % (h['line'] if h.get('line') else '-')
        else:
            loc = 'EP%s 场%s 行%s' % (h['ep'], h['scene'] if h['scene'] is not None else '-',
                                      h['line'] if h['line'] else '-')
        tag = {'char': '人物', 'place': '场景', 'text': '原文'}[h['type']]
        t = h['text'][:120]
        rows.append('[%s] %s %s：%s' % (tag, loc, h['name'] or '', t))
    if total > len(hits):
        head = '「%s」共 %d 处（只显示前 %d 条）：\n' % (query, total, len(hits))
    else:
        head = '「%s」共 %d 处：\n' % (query, total)
    return head + '\n'.join(rows)


@srv.tool(annotations=READ_LOCAL)
def read(book: str, ep: int | None = None, scene: int | None = None, start: int | None = None,
         end: int | None = None) -> str:
    """读原文，原样返回、每行带行号。给 ep+scene 读一场；只给 ep 读整集；给 start/end 按全书行号读区间（find 返回的「全书行」直接喂进来，ep 可省）。"""
    b, err = _book(book)
    if err:
        return err
    return b.read(ep, scene_no=scene, start=start, end=end)


def open_browser_when_ready():
    import urllib.request
    for _ in range(150):
        try:
            urllib.request.urlopen(PANEL_URL + 'api/health', timeout=1).read()
            break
        except Exception:
            time.sleep(0.2)
    webbrowser.open(PANEL_URL)


def open_window():
    """主线程开小窗：等本地服务就绪后直接加载管理页。"""
    import urllib.request
    import webview
    for _ in range(150):
        try:
            urllib.request.urlopen(PANEL_URL + 'api/health', timeout=1).read()
            break
        except Exception:
            time.sleep(0.2)
    webview.create_window('Screenplay Shelf', PANEL_URL, width=480, height=720,
                          min_size=(400, 540), resizable=True)
    webview.start()


def main():
    global MCP_PORT, PANEL_PORT, PANEL_URL
    for stream in (sys.stdout, sys.stderr):
        try:
            stream.reconfigure(encoding='utf-8', errors='replace')
        except Exception:
            pass
    ap = argparse.ArgumentParser()
    ap.add_argument('--transport', default='http', choices=['stdio', 'http'],
                    help='http=填 URL（MCP HTTP 客户端），stdio=本地进程（Claude/Codex 等）')
    ap.add_argument('--port', type=int, default=8787)
    ap.add_argument('--panel-port', type=int, default=8788, help='管理页端口（默认 8788）')
    ap.add_argument('--no-window', action='store_true', help='只跑服务，不开小窗（默认）')
    ap.add_argument('--window', action='store_true', help='打开桌面小窗（需要安装 pywebview）')
    ap.add_argument('--open-browser', action='store_true', help='服务就绪后在浏览器打开管理页')
    a = ap.parse_args()
    MCP_PORT = a.port
    PANEL_PORT = a.panel_port
    PANEL_URL = 'http://127.0.0.1:%d/' % PANEL_PORT
    lib.on_reload = write_state
    write_state()
    if a.transport == 'stdio':
        start_panel()
        srv.run('stdio')
        return
    if a.open_browser:
        threading.Thread(target=open_browser_when_ready, daemon=True).start()
    if a.window and not a.no_window:
        import subprocess
        cmd = ([sys.executable, '--no-window'] if getattr(sys, 'frozen', False)
               else [sys.executable, os.path.abspath(__file__), '--transport', 'http'])
        cmd += ['--port', str(a.port), '--panel-port', str(a.panel_port), '--no-window']
        child = subprocess.Popen(cmd, cwd=ROOT)
        try:
            open_window()
        finally:
            child.terminate()
            try:
                child.wait(timeout=5)
            except subprocess.TimeoutExpired:
                child.kill()
        return
    start_panel()
    srv.run('streamable-http', host='127.0.0.1', port=a.port)


if __name__ == '__main__':
    main()
