"""把 tests/core_results.json 的真实结果渲染成 HTML，并用无头浏览器截图。

产出：docs/Beta冲刺/assets/单元测试结果.png
截图内容全部来自实际运行，不写死通过数。
"""
import html
import json
import os
import pathlib
import subprocess
import tempfile

ROOT = pathlib.Path(__file__).resolve().parent.parent.parent
RESULT = ROOT / "tests" / "core_results.json"
OUT = ROOT / "docs" / "Beta冲刺" / "assets" / "单元测试结果.png"
OUT.parent.mkdir(parents=True, exist_ok=True)

data = json.loads(RESULT.read_text(encoding="utf-8"))
rows = "".join(
    "<tr><td class='mono'>%s</td><td>%s</td><td class='%s'>%s</td></tr>"
    % (html.escape(c["name"]), html.escape(c["doc"]),
       "pass" if c["ok"] else "fail", "PASS" if c["ok"] else "FAIL")
    for c in data["cases"]
)

page = """<!doctype html><html lang="zh-CN"><head><meta charset="utf-8">
<style>
* { box-sizing: border-box; }
body { margin:0; padding:28px 34px; background:#f5f7fa; color:#1b2430;
       font-family:"Microsoft YaHei","Segoe UI",sans-serif; }
h1 { font-size:25px; margin:0 0 6px; }
.meta { color:#667085; font-size:13px; margin-bottom:18px; }
.cards { display:flex; gap:14px; margin-bottom:18px; }
.card { flex:1; background:#fff; border:1px solid #e4e9f0; border-radius:10px;
        padding:14px 18px; }
.card b { display:block; font-size:28px; line-height:1.2; }
.card span { font-size:13px; color:#667085; }
.ok { color:#0a8f4d; } .bad { color:#d92d20; }
table { width:100%; border-collapse:collapse; background:#fff;
        border:1px solid #e4e9f0; border-radius:10px; overflow:hidden; }
th,td { padding:8px 12px; text-align:left; font-size:13px; border-bottom:1px solid #eef1f5; }
th { background:#eef3fb; font-weight:600; }
tr:last-child td { border-bottom:none; }
.mono { font-family:Consolas,monospace; color:#344054; }
.pass { color:#0a8f4d; font-weight:600; } .fail { color:#d92d20; font-weight:600; }
.cmd { margin-top:16px; background:#1b2430; color:#d0d5dd; padding:12px 16px;
       border-radius:8px; font-family:Consolas,monospace; font-size:13px; }
</style></head><body>
<h1>无言以对 · Beta 冲刺关键模块单元测试</h1>
<div class="meta">运行时间 __TIME__ · Python 标准库 unittest · 临时 SQLite 隔离 · 零第三方依赖</div>
<div class="cards">
  <div class="card"><b>__TOTAL__</b><span>测试用例</span></div>
  <div class="card"><b class="ok">__PASSED__</b><span>通过</span></div>
  <div class="card"><b class="bad">__FAILED__</b><span>失败 / 错误</span></div>
  <div class="card"><b>6</b><span>覆盖模块</span></div>
</div>
<table><thead><tr><th>用例</th><th>覆盖点</th><th>结果</th></tr></thead>
<tbody>__ROWS__</tbody></table>
<div class="cmd">$ python tests/test_core.py<br>Ran __TOTAL__ tests in __SECS__ — __VERDICT__</div>
</body></html>"""

verdict = "OK" if data["failed"] == 0 and data["errors"] == 0 else "FAILED"
import re
m = re.search(r"Ran \d+ tests in ([\d.]+)s", data["console"])
secs = m.group(1) if m else "—"
page = (page.replace("__TIME__", data["generated_at"])
            .replace("__TOTAL__", str(data["total"]))
            .replace("__PASSED__", str(data["passed"]))
            .replace("__FAILED__", str(data["failed"] + data["errors"]))
            .replace("__ROWS__", rows)
            .replace("__SECS__", secs)
            .replace("__VERDICT__", verdict))

html_path = OUT.with_suffix(".html")
html_path.write_text(page, encoding="utf-8")

CANDIDATES = [
    r"C:\Program Files\Google\Chrome\Application\chrome.exe",
    r"C:\Program Files (x86)\Microsoft\Edge\Application\msedge.exe",
]
browser = next((p for p in CANDIDATES if os.path.exists(p)), None)
if not browser:
    raise SystemExit("未找到 Chrome / Edge")

with tempfile.TemporaryDirectory() as tmp:
    cmd = [browser, "--headless=new", "--disable-gpu", "--hide-scrollbars",
           "--screenshot=" + str(OUT), "--window-size=1120,1480",
           "--virtual-time-budget=3000", "--user-data-dir=" + tmp,
           html_path.as_uri()]
    r = subprocess.run(cmd, capture_output=True, text=True, timeout=120)

print("截图：", OUT, OUT.stat().st_size if OUT.exists() else "失败")
