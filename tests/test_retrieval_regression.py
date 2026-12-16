import os, sys, tempfile, zipfile

for _s in (sys.stdout, sys.stderr):
    try:
        _s.reconfigure(encoding='utf-8', errors='replace')
    except Exception:
        pass
from pathlib import Path

root = Path(sys.argv[1] if len(sys.argv)>1 else Path(__file__).resolve().parent.parent).resolve()
sys.path.insert(0,str(root))
with tempfile.TemporaryDirectory() as d:
    os.environ.update(SHELF_BOOKS=d, LOCALAPPDATA=d)
    base=Path(d)
    (base/"demo.md").write_bytes((root/"examples/demo.md").read_bytes())
    (base/"edge.txt").write_text("第1集\n场景1\n甲：第一场收尾\n场景2\n甲：第一集收尾\n第2集\n场景1\n甲：全剧收尾",encoding="utf8")
    with zipfile.ZipFile(base/"tab.docx","w") as z:
        z.writestr("word/document.xml",'<w:document xmlns:w="http://schemas.openxmlformats.org/wordprocessingml/2006/main"><w:body><w:p><w:r><w:t>甲</w:t><w:tab/><w:t>乙</w:t></w:r></w:p></w:body></w:document>')
    (base/"literal.txt").write_text("第1集\n场景1\n甲：A，B\n乙：A B",encoding="utf8")
    (base/"multi").mkdir()
    for n in (1,2):
        (base/"multi"/f"{n}.txt").write_text(f"第{n}集\n场景1\n甲：定位{n}",encoding="utf8")
    (base/"unn.txt").write_text("第1集\n场景：咖啡馆 日 内\n甲：你好\n场景：咖啡馆 夜 内\n乙：晚安",encoding="utf8")
    (base/"alias.txt").write_text("第1集\n场景1\n人物：林夏（小夏）、陆遥\n林夏：你好",encoding="utf8")
    (base/"multi2").mkdir()
    (base/"multi2"/"1.txt").write_text("场景1\n甲：文件1独有",encoding="utf8")
    (base/"multi2"/"2.txt").write_text("场景1\n甲：文件2独有",encoding="utf8")
    (base/"paren.txt").write_text("第1集\n场景1\n人物：小A（监控画面、回忆）、小B（回忆）\n小A（监控画面）：你好\n小B（回忆）：嗯",encoding="utf8")
    (base/"paren2.txt").write_text("第1集\n场景1\n人物：小A（回忆）、小C（监控画面）",encoding="utf8")
    (base/"paren3.txt").write_text("第1集\n场景1\n人物：小V（VO）、小W（os）",encoding="utf8")
    (base/"paren4.txt").write_text("第1集\n场景1\n人物：小V（vo）、小W（OS）\n小V：你好\n小W：嗯",encoding="utf8")
    sub=base/"untitled"
    sub.mkdir()
    for n in (1,2):
        (sub/f"{n}.txt").write_text("场景1\n场景：咖啡馆 日 内\n甲：你好",encoding="utf8")
    plain=base/"plain"
    plain.mkdir()
    (plain/"甲篇.txt").write_text("场景1\n甲：无集标题甲",encoding="utf8")
    (plain/"乙篇.txt").write_text("场景1\n乙：无集标题乙",encoding="utf8")
    mixed=base/"mixed2"
    mixed.mkdir()
    (mixed/"1.txt").write_text("第1集\n场景1\n甲：一",encoding="utf8")
    (mixed/"2.txt").write_text("场景：咖啡馆 日 内\n甲：一\n场景：街道 夜 外\n乙：二",encoding="utf8")
    (base/"u16.txt").write_bytes("第1集\n场景1\n甲：编码测试".encode("utf-16"))
    no_struct=base/"nostruct"
    no_struct.mkdir()
    (no_struct/"1.txt").write_bytes("山谷里起雾了。".encode("utf-16"))
    (no_struct/"2.txt").write_bytes("△ 一只鸟掠过。".encode("utf-16"))
    (no_struct/"3.txt").write_bytes("场景1\n甲：再见。".encode("utf-16"))
    titles=base/"titles"
    titles.mkdir()
    (titles/"1.txt").write_text("第8集 正式标题\n场景1\n甲：正式",encoding="utf8")
    titles2=base/"titles2"
    titles2.mkdir()
    (titles2/"1.txt").write_text("《示例剧》\n第1集 正式标题\n场景1\n甲：再见。",encoding="utf8")
    (base/"epsplit.txt").write_text("1-1 咖啡馆 日 内\n甲：第一集\n2-1 街道 夜 外\n乙：第二集",encoding="utf8")
    (base/"gbk.txt").write_bytes("第1集\n场景1\n甲：中文编码".encode("gb18030"))
    numpair=base/"numpair"; numpair.mkdir()
    (numpair/"2.md").write_text("1-1 咖啡馆 日 内\n甲：前句\n2-1 街道 夜 外\n乙：后句",encoding="utf8")
    namedpair=base/"namedpair"; namedpair.mkdir()
    (namedpair/"custom.md").write_text("1-1 咖啡馆 日 内\n甲：前句\n2-1 街道 夜 外\n乙：后句",encoding="utf8")
    restart=base/"restart"; restart.mkdir()
    for n in (1,2,3):
        (restart/f"{n}.md").write_text(f"1-1 咖啡馆 日 内\n1-2 街道 夜 外\n甲：第{n}句",encoding="utf8")
    (base/"explicitmix.txt").write_text("第1集 标题\n1-1 咖啡馆 日 内\n甲：一\n2-1 街道 夜 外\n乙：二",encoding="utf8")
    (base/"spacehdr.txt").write_text("第1集\n场景1 内景 咖啡馆 日\n甲：一\n场景2 内景 街道 夜\n乙：二",encoding="utf8")
    (base/"colonhead.txt").write_text("第1集：归来\n场景1\n甲：一\n第2集：新的\n场景1\n乙：二",encoding="utf8")
    (base/"halfparen.txt").write_text("第1集\n场景1\n苏晚(冷声)：你好",encoding="utf8")
    (base/"mixedscene.txt").write_text("第1集\n场景1\n场景：咖啡馆 日 内\n人物：甲\n甲：一\n场景：街道 夜 外\n乙：二",encoding="utf8")
    (base/"castlabel.txt").write_text("第1集\n场景1\n角色：苏晚\n出场人物：李四\n苏晚(冷声)：你好",encoding="utf8")
    with zipfile.ZipFile(base/"table.docx","w") as z:
        z.writestr("word/document.xml",'<w:document xmlns:w="http://schemas.openxmlformats.org/wordprocessingml/2006/main"><w:body><w:p><w:r><w:t>第1集 表格</w:t></w:r></w:p><w:tbl><w:tr><w:tc><w:p><w:r><w:t>角色</w:t></w:r></w:p></w:tc><w:tc><w:p><w:r><w:t>台词</w:t></w:r></w:p></w:tc></w:tr><w:tr><w:tc><w:p><w:r><w:t>苏晚</w:t></w:r></w:p></w:tc><w:tc><w:p><w:r><w:t>你好</w:t></w:r></w:p></w:tc></w:tr></w:tbl></w:body></w:document>')
    import server as s
    tests=[
        ("无编号同地两场",len(s.lib.books["unn.txt"].find("咖啡馆","place"))==2),
        ("地点行号", [h["line"] for h in s.lib.books["demo.md"].find("咖啡馆","place")]==[3,13]),
        ("跨文件地点",all(f"{n}.txt" in s.find("untitled","咖啡馆","place") for n in (1,2))),
        ("无集标题的原文定位","EPNone" not in s.find("untitled","你好","text") and "2.txt" in s.find("untitled","你好","text")),
        ("括号不另生人物", len(s.lib.books["paren.txt"].find("小A","char"))==1 and len(s.lib.books["paren.txt"].find("小B","char"))==1 and not s.lib.books["paren.txt"].find("监控画面","char") and not s.lib.books["alias.txt"].find("小夏","char")),
        ("人物按场出场",[(h["ep"],h["scene"]) for h in s.lib.books["demo.md"].find("林夏","char")]==[(1,1),(2,1)]),
        ("跨集定位","EP1 场2 行5" in s.find("edge.txt","第一集收尾","text")),
        ("示例末句","EP2 场1 行16" in s.find("demo.md","原来是你写的","text")),
        ("按场读末行","第一场收尾" in s.read("edge.txt",1,1)),
        ("按集读末行","全剧收尾" in s.read("edge.txt",2)),
        ("重复地点","EP2" in s.find("demo.md","咖啡馆","place",20)),
        ("截断计数","共 3 处" not in s.find("demo.md","林夏","text",3)),
        ("Word 只拼接文字节点",s.lib.books["tab.docx"].lines[0][0]=="甲乙"),
        ("全文保留标点",not s.lib.books["literal.txt"].find("ab","text")),
        ("全文忽略大小写且保留空格",len(s.lib.books["literal.txt"].find("a b","text"))==1),
        ("分文件定位","2.txt" in s.find("multi","定位2","text")),
        ("多文件全书行号可读","全书行4" in s.find("multi2","文件2独有","text") and "2.txt" in s.find("multi2","文件2独有","text") and "文件2独有" in s.read("multi2", start=4, end=4)),
        ("无对白附注人物仍计出场", len(s.lib.books["paren2.txt"].find("小A","char"))==1 and len(s.lib.books["paren2.txt"].find("小C","char"))==1),
        ("VO大小写一致", not s.lib.books["paren3.txt"].find("小V","char") and not s.lib.books["paren3.txt"].find("小W","char") and len(s.lib.books["paren4.txt"].find("小V","char"))==1 and len(s.lib.books["paren4.txt"].find("小W","char"))==1),
        ("集场目录含人物", "林夏" in s.lib.books["demo.md"].toc(2) and all("林夏" in line for line in s.lib.books["demo.md"].toc(2).splitlines())),
        ("无集标题目录可读", "EP1" in s.lib.books["untitled"].toc() and "EP2" in s.lib.books["untitled"].toc() and "咖啡馆" in s.lib.books["untitled"].toc(1)),
        ("非数字文件名无标题目录", "甲篇.txt" in s.toc("plain") and "乙篇.txt" in s.toc("plain")),
        ("多文件场景风格互不影响", [(h["ep"], h["scene"]) for h in s.lib.books["mixed2"].find("咖啡馆", "place")] == [(2, 1)] and [(h["ep"], h["scene"]) for h in s.lib.books["mixed2"].find("街道", "place")] == [(2, 2)]),
        ("UTF-16 读入", "编码测试" in s.find("u16.txt", "编码测试", "text") and "共 1 处" in s.find("u16.txt", "编码测试", "text")),
        ("read 无 ep 提示", "需要指定 ep" in s.read("demo.md")),
        ("无结构文件目录", all(x in s.toc("nostruct") for x in ("EP1", "EP2", "EP3"))),
        ("无结构文件按集读", "山谷里起雾了。" in s.read("nostruct", 1) and "△ 一只鸟掠过。" in s.read("nostruct", 2) and "甲：再见。" in s.read("nostruct", 3)),
        ("无结构文件定位", "EP1" in s.find("nostruct", "起雾", "text") and "EP2" in s.find("nostruct", "掠过", "text")),
        ("显式标题优先", "EP8" in s.toc("titles") and "EP1" not in s.toc("titles") and "正式标题" in s.read("titles", 8)),
        ("标题前文字不抢集", s.toc("titles2").count("EP1") == 1 and "甲：再见。" in s.read("titles2", 1) and "第1集 正式标题" in s.read("titles2", 1) and "示例剧" in s.find("titles2", "示例剧", "text") and "第1行" in s.find("titles2", "示例剧", "text")),
        ("无编号文件集数统计", s.lib.books["plain"].episode_count() == 2 and "2集" in s.lib.books["plain"].stats() and "3集" in s.lib.books["nostruct"].stats()),
        ("目录分隔符对齐", "EP1 | 0场 | 行1–1" in s.lib.books["nostruct"].toc() and "场1 | 咖啡馆 日 内 | 行2–10" in s.toc("demo.md", 1)),
        ("编号场头跨集", "EP1" in s.toc("epsplit.txt") and "EP2" in s.toc("epsplit.txt") and "甲：第一集" in s.read("epsplit.txt", 1) and "乙：第二集" in s.read("epsplit.txt", 2) and "街道" in s.toc("epsplit.txt", 2)),
        ("start=0 边界", s.read("demo.md", start=0, end=1).startswith("1| 第1集")),
        ("GB18030 读入", "中文编码" in s.find("gbk.txt", "中文编码", "text")),
        ("末尾换行不增行", s.lib.books["demo.md"].n_lines == 16),
        ("数字文件名编号场头优先", len(s.toc("numpair").splitlines()) == 2 and "EP1" in s.toc("numpair") and "EP2" in s.toc("numpair") and "甲：前句" in s.read("numpair", 1) and "乙：后句" in s.read("numpair", 2)),
        ("非数字文件名编号场头优先", len(s.toc("namedpair").splitlines()) == 2 and "EP1" in s.toc("namedpair") and "EP2" in s.toc("namedpair") and "乙：后句" in s.read("namedpair", 2)),
        ("分集文件夹场号重置", len(s.toc("restart").splitlines()) == 3 and s.toc("restart").count("EP1") == 1 and "EP2" in s.toc("restart") and "EP3" in s.toc("restart") and all("2场" in ln for ln in s.toc("restart").splitlines()) and all(f"第{n}句" in s.read("restart", n) for n in (1,2,3))),
        ("显式集标题忽略场头集号", len(s.toc("explicitmix.txt").splitlines()) == 1 and "EP1" in s.toc("explicitmix.txt") and "甲：一" in s.read("explicitmix.txt", 1) and "乙：二" in s.read("explicitmix.txt", 1)),
        ("场头空格场信息", len(s.toc("spacehdr.txt", 1).splitlines()) == 3 and "咖啡馆" in s.toc("spacehdr.txt", 1) and "街道" in s.toc("spacehdr.txt", 1) and "乙：二" in s.read("spacehdr.txt", 1, 2)),
        ("集标题冒号", len(s.toc("colonhead.txt").splitlines()) == 2 and "乙：二" not in s.read("colonhead.txt", 1) and "乙：二" in s.read("colonhead.txt", 2)),
        ("半角括号台词", "苏晚" in s.find("halfparen.txt", "苏晚", "char") and "冷声" not in s.lib.books["halfparen.txt"].chars),
        ("角色标签不算说话人", "苏晚" in s.lib.books["castlabel.txt"].chars and "李四" in s.lib.books["castlabel.txt"].chars and "角色" not in s.lib.books["castlabel.txt"].chars and "出场人物" not in s.lib.books["castlabel.txt"].chars),
        ("表格docx台词", "EP1" in s.toc("table.docx") and "苏晚：你好" in s.read("table.docx", 1) and "苏晚" in s.lib.books["table.docx"].chars and "角色" not in s.lib.books["table.docx"].chars),
        ("编号与场景冒号混用", len(s.toc("mixedscene.txt", 1).splitlines()) == 3 and "咖啡馆" in s.toc("mixedscene.txt", 1) and "街道" in s.toc("mixedscene.txt", 1) and "乙：二" in s.read("mixedscene.txt", 1, 2) and [(h["scene"]) for h in s.lib.books["mixedscene.txt"].find("街道", "place")] == [2]),
    ]
    for label,ok in tests: print("PASS" if ok else "FAIL",label)
    if not all(ok for _,ok in tests):
        raise SystemExit(1)
    print("RETRIEVAL_REGRESSION_OK")
