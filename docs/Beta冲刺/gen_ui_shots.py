"""用无头 Chrome 从当前运行的系统截取「真实提问后」的问答展示图。

其他展示图（课程记忆、学习资源包、硬件联动）由项目根目录的 docs/ui_shots.py
从当前系统截出浅色版本后复制到 Beta 资产目录；本脚本只负责问答交互那一张：
在「示例课程：数据结构」下真实提问，等接口返回后整页截图。
输出：docs/Beta冲刺/assets/智能问答-课程记忆展示.png
"""
import json
import os
import pathlib
import subprocess
import tempfile

ROOT = pathlib.Path(__file__).resolve().parent.parent.parent
STATIC = ROOT / "static"
OUT = ROOT / "docs" / "Beta冲刺" / "assets"
BASE = os.getenv("BASE_URL", "http://127.0.0.1:5000")

CANDIDATES = [
    r"C:\Program Files\Google\Chrome\Application\chrome.exe",
    r"C:\Program Files (x86)\Microsoft\Edge\Application\msedge.exe",
]
BROWSER = next((p for p in CANDIDATES if os.path.exists(p)), None)
if not BROWSER:
    raise SystemExit("未找到 Chrome / Edge")

question = "二叉树第 i 层最多有多少个结点？"
page = """<!doctype html><html><head><meta charset="utf-8"><style>
html,body{margin:0;padding:0;}iframe{width:1280px;height:1050px;border:0;display:block;}
</style></head><body><iframe id="f" src="/#chat"></iframe>
<script>
localStorage.setItem('cc-theme-mode','light');
localStorage.setItem('cc-accent','#2f6fed');
const f=document.getElementById('f');
f.onload=()=>setTimeout(()=>{
  const d=f.contentDocument;
  const inp=d.getElementById('chatInput');
  const btn=d.getElementById('sendChat');
  if(!inp||!btn) return;
  inp.value=%s;
  btn.click();
},2500);
</script></body></html>""" % json.dumps(question)

cap = STATIC / "_cap_beta_chatqa.html"
cap.write_text(page, encoding="utf-8")
target = OUT / "智能问答-课程记忆展示.png"
with tempfile.TemporaryDirectory() as tmp:
    cmd = [BROWSER, "--headless=new", "--disable-gpu",
           "--screenshot=" + str(target), "--window-size=1280,1050",
           "--virtual-time-budget=12000", "--user-data-dir=" + tmp,
           BASE + "/static/_cap_beta_chatqa.html"]
    subprocess.run(cmd, capture_output=True, text=True, timeout=120)
cap.unlink(missing_ok=True)
ok = target.exists() and target.stat().st_size > 10000
print(("OK  " if ok else "FAIL"), target.name,
      target.stat().st_size if target.exists() else "no file")
