# Screenplay Shelf · 剧本书架

[English README](README.md)

Screenplay Shelf 是一套可以自由拆装的中文剧本检索工具集。你可以取用解析规则，把按集、场、行检索原文的能力接进自己的 Python 工程，也可以改写其中的 AI 查库规则，搭配自己的工具使用。仓库同时提供一个组装好的本地 MCP 服务，下载后即可按文档运行：剧本放进 `books/`，跟 AI 聊剧情、人物、台词时，AI 可以直接翻原文，回答带上集数、场次和行号，不用靠记忆现编。

针对中文剧本的常见写法，也收 `.txt` 和按章回写的小说；不解析 Final Draft `.fdx` 和 Fountain。

## 拆开用

按需要取用模块及其依赖：

| 这块 | 是什么 | 需要什么 |
| --- | --- | --- |
| `engine/parse.py` | 行类型裁判：一行是集头、场头、人物栏、动作、字幕、VO、台词还是普通文本，只由它判。 | 只用 Python 标准库，可以单独使用 |
| `engine/book.py` | 一本书：读 `.md` / `.txt` / `.docx`，切集切场，建索引，提供 `find` / `read` / `toc`。 | `parse.py`，保留 `engine` 包的目录结构；不用 MCP 也能用 |
| `engine/library.py` | 剧本库：扫 `books/`，校验、重载、书名解析。 | `book.py`（和 `parse.py`） |
| `engine/panel.py` | 本地上传和管理页。 | `library.py` 及以下、`starlette`（另需 `uvicorn` 这类 ASGI 服务器来跑）；书库实例、`books_dir`、令牌、端口由调用方给 |
| `server.py` | MCP 服务，把几个工具接起来并负责导入书本。 | `book.py`、`library.py`、`panel.py`、`mcp`、`uvicorn`；桌面窗口另需 `pywebview` |
| `plugin/skills/screenplay-library-lookup/` | `SKILL.md`：给 AI 的查库规则；`SETUP.md`：Shelf 自己的首次安装和接线说明。 | 查库规则可以改写成自己的；`SETUP.md` 写死了本项目的 `state.json`、工具名、参数、启动方式和面板地址 |

```python
from engine.book import Book

book = Book("demo", "examples/demo.md")
print(book.read(1, scene_no=1))
print(book.find("林夏", kind="char"))
```

这个例子只要 `engine/__init__.py`、`engine/parse.py`、`engine/book.py` 三个文件，再加一份剧本（示例用仓库里的 `examples/demo.md`，换成自己的路径也行），不用装 MCP 依赖。Python API 和 MCP 工具签名不同：`Book.find` 返回字典列表且默认 `limit=40`（MCP `find` 返回文本且默认 `3`）；`Book.toc(ep_no=None)` 和 `Book.read(ep_no, scene_no=None, start=None, end=None)` 不传 `book`，参数名为 `ep_no` / `scene_no`（按全书行号读时需显式传 `ep_no=None`，如 `book.read(None, start=1, end=5)`）。

## 有什么不一样

- **查行，不把整本剧本塞进上下文**：AI 需要原文时才查库，拿回带集数、场次、行号的命中行，回答可以直接引用。
- **客户端支持时自动查库**：支持自动选择 Skill 的客户端里，`SKILL.md` 的规则不用点名工具就能触发查库；某一问会不会触发看客户端和模型。
- **一个本地书架放多本剧本**：`.docx` 整本或按集文件夹都能加；本地管理页支持拖拽上传、重命名、查看更新时间、删除。
- **本地**：服务只绑 `127.0.0.1`，不连外网，不用 API key，不做遥测。
- **纯 MCP**：支持 stdio 或本机回环 HTTP MCP 的客户端都能接。

## 收什么、能查什么

- 文件格式：`.md`、`.txt`、`.docx`。可以单文件一本书，也可以一集一个文件放一个文件夹。
- 一集一个文件：`1.md`、`2.md` 这种文件名，文件里不写「第N集」也会拿文件名当集号；只有正文、没写场头的文件也能读。
- 能认的格式：
  - 中文剧本常见写法：集、场景、人物、`△` 动作、台词
  - `1-1 地点 日 内` 这种编号场头（不写「内/外」也认）
  - 视频还原稿的场头，比如 `第1场｜00:00–00:35｜内景·客厅｜日`
  - 按「第N章 / 回 / 节」写的小说
  - 其他行当普通文本处理，一样能搜到
- 搜索：全文搜索（`text`）保留标点和空格，不分大小写；按人物（`char`）和地点（`place`）搜时会忽略常见标点和空格。
- 多文件书会同时显示文件名、文件内行号和全书行号；人物按场统计，优先看「人物：」栏。

## 安装

Python 3.11 以上。在仓库目录装依赖：

```bash
pip install -r requirements.txt
```

主要在 Windows 上使用；CI 会在 Ubuntu 上跑全套测试，macOS 还没完整实测。

## 接进 AI

两种方式选一种，不要同时跑——都会占用 8788 端口的管理页。

### 方式 A：本地 CLI（Claude Code / Codex CLI，推荐）

1. 登记 stdio 服务。Python 写绝对路径；用了虚拟环境就填那个环境的 Python：
   - Claude Code：`claude mcp add --transport stdio shelf -- "<Python绝对路径>" "<绝对路径>/server.py" --transport stdio`
   - Codex CLI：`codex mcp add shelf -- "<Python绝对路径>" "<绝对路径>/server.py" --transport stdio`
   - 手改 Codex 配置的话是 TOML：`[mcp_servers.shelf]`，不是 JSON
2. 客户端开会话时会自己把服务拉起来。浏览器打开 `http://127.0.0.1:8788/`，把剧本拖进去；也可以先复制示例：`examples/demo.md` → `books/demo.md`（Windows：`copy examples\demo.md books\demo.md`）。手动往 `books/` 复制文件建议在启动服务前做；服务运行期间优先用管理页或 `add_book` 导入。
3. 想让支持自动选择 Skill 的客户端按规则触发查库，把 `plugin/skills/screenplay-library-lookup` 复制到客户端的 skills 目录（`~/.claude/skills/` 或 `~/.agents/skills/`）。会不会每次触发看客户端和模型。

### 方式 B：桌面客户端（支持本机 HTTP MCP）

1. 启动服务并保持开着：
   `python server.py --transport http --port 8787 --no-window --open-browser`
   Windows 也可以双击 `start.bat`。想要小窗模式的话，先装 `pywebview`，再把 `--no-window` 换成 `--window`。
2. 客户端里填 `http://127.0.0.1:8787/mcp`。要 JSON 配置参考 `plugin/mcp.json`；`type` 字段各家叫法不一样，按客户端自己的说明填。
3. 管理页 `http://127.0.0.1:8788/` 用来收剧本：拖拽支持单/多文件；多集文件夹直接放进 `books/`，或者用 `add_book` 导入。

只收远程地址的托管连接器（比如 ChatGPT 自定义连接器，或要求公网地址的平台）这一版连不上 `127.0.0.1`，不要把本机服务开到公网。

管理页默认 8788，可用 `--panel-port` 修改；MCP 端口跟 `--port` 走，默认 8787。`plugin/mcp.json` 是通用 MCP 配置，`plugin/plugin.json` 是插件元信息。目前只测过 stdio 和 streamable HTTP 两种接法。

## 示例

```
你：第 2 集结尾林夏说了什么？
AI → toc(book="demo", ep=2) → 场1 | 咖啡馆 夜 内 | 行12–16
AI → read(book="demo", ep=2, scene=1) → 15| △ 林夏翻开笔记本… / 16| 林夏（轻声）：原来是你写的。
AI：第 2 集结尾林夏说「原来是你写的。」（demo.md 第 2 集第 1 场第 16 行）
```

## 工具

| 工具 | 说明 |
| --- | --- |
| `list_books()` | 列出现有剧本（集数、行数、人物数）。 |
| `toc(book, ep=None)` | 书的目录，或某一集的场表。 |
| `find(book, query, kind="any", limit=3)` | 按人物（`char`）、地点（`place`）或原文（`text`）找，返回集/场/行位置；多文件书附带文件名、文件内行号和全书行号。`limit` 默认 3。 |
| `read(book, ep=None, scene=None, start=None, end=None)` | 按行读原文。`ep + scene` 读一场，只给 `ep` 读整集，`start + end` 按全书行号读区间（`ep` 可省）。 |
| `add_book(path, overwrite=False)` | 把本机的 `.md` / `.txt` / `.docx` 文件或文件夹复制进 `books/`。 |
| `open_panel()` | 打开本地上传/管理页。 |

## 数据与隐私

- 剧本放在 `books/`（和 `server.py` 同目录；打包版在 `shelf.exe` 旁边）。状态文件：Windows 在 `%LOCALAPPDATA%\shelf\state.json`，其他系统在 `~/shelf/state.json`。
- 服务和管理页只监听 `127.0.0.1`；管理页 API 每次启动随机生成 token，校验 Host 和 Origin，没有通配 CORS。
- 工具本身不联网，但你接的 AI 客户端仍可能把读到的原文发给它背后的模型服务；敏感剧本请先确认客户端的隐私条款。
- `add_book(path)` 能复制服务进程有权限读取的 `.md` / `.txt` / `.docx` 路径，只在信任的客户端里用。
- `books/` 已写进 `.gitignore`，未授权的剧本不要提交。

## 测试

```bash
python tests/test_parse.py
python tests/test_tool_annotations.py
python tests/test_add_book.py
python tests/test_library.py
python tests/test_panel.py
python tests/test_retrieval_regression.py
cp examples/demo.md books/demo.md
python tests/smoke_stdio.py
# 先起 HTTP 服务：python server.py --transport http --port 8787 --no-window
python tests/smoke_http.py
```

换书或换地址测：设 `SHELF_BOOK` / `SHELF_URL`。

## 打包（可选）

仓库里有 PyInstaller 的 `shelf.spec`，可以打 Windows 的 `shelf.exe`（小窗模式需要 `pywebview`）。日常使用不需要装这些：

```bash
pip install pyinstaller pywebview
python -m PyInstaller --noconfirm shelf.spec
```

## 许可

[MIT](LICENSE)
