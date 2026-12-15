"""关键模块自动化单元测试（Python 标准库 unittest，零第三方依赖）。

覆盖 Beta 冲刺修复的三个真实问题与杀手功能底座：
- 课程记忆：课程隔离、单份 4000 字 / 总量 12000 字预算
- 错题本：不存在的错题不得静默标记掌握
- 专注记录：不存在的课程不得写入孤儿记录
- 硬件联动：未配置 ESP32 时到期任务不得被误标为已提醒
- 文件解析：类型白名单、docx 实体还原、超限拒绝

运行：python tests/test_core.py
产出：tests/core_results.json（供截图脚本渲染成 PNG）
"""
import io
import json
import os
import sys
import tempfile
import unittest
import zipfile
from datetime import datetime, timedelta
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

import db  # noqa: E402


class BaseCase(unittest.TestCase):
    """每个用例使用独立临时 SQLite，避免污染 data/companion.db。"""

    def setUp(self):
        self._tmp = tempfile.NamedTemporaryFile(suffix=".db", delete=False)
        self._tmp.close()
        self._old_path = db.DB_PATH
        db.DB_PATH = self._tmp.name
        db.init_db()
        self.course = db.get_conn().execute("SELECT id FROM courses LIMIT 1").fetchone()
        self.cid = self.course["id"]
        db.get_conn().close()

    def tearDown(self):
        db.DB_PATH = self._old_path
        try:
            os.unlink(self._tmp.name)
        except OSError:
            pass


class TestCourseMemory(BaseCase):
    def test_01_course_isolation(self):
        from services import course
        other = course.create_course("高等数学")["id"]
        course.add_material(self.cid, "数据结构资料", "树与二叉树")
        self.assertEqual(len(course.list_materials(self.cid)), 1)
        self.assertEqual(len(course.list_materials(other)), 0,
                         "课程资料必须按课程隔离，不能串课")

    def test_02_orphan_material_rejected(self):
        from services import course
        with self.assertRaises(ValueError):
            course.add_material(99999, "孤儿资料", "不应入库")

    def test_03_single_material_4000_chars(self):
        from services import course
        course.add_material(self.cid, "长文", "字" * 9000)
        ctx = course.build_course_context(self.cid)
        # 资料正文最多 4000 字，上下文里不应出现第 4001 个字之后的连续片段
        self.assertIn("字" * 4000, ctx)
        self.assertLess(len(ctx), 6000)

    def test_04_total_budget_12000_chars(self):
        from services import course
        for i in range(8):
            course.add_material(self.cid, "资料%d" % i, "内" * 3000)
        ctx = course.build_course_context(self.cid)
        self.assertIn("课程记忆共 8 份资料", ctx, "超预算必须明确提示")
        self.assertIn("已按上下文预算展示前", ctx)
        # 预算上限 12000 字，加上固定提示语后仍应远低于未约束的 2.4 万字
        self.assertLess(len(ctx), 13000)

    def test_05_empty_course_name_rejected(self):
        from services import course
        with self.assertRaises(ValueError):
            course.create_course("   ")


class TestWrongQuestions(BaseCase):
    def test_06_missing_question_rejected_on_master(self):
        from services import wrong_questions
        with self.assertRaises(ValueError):
            wrong_questions.mark_mastered(99999, True)

    def test_07_mark_mastered_roundtrip(self):
        from services import wrong_questions
        wid = wrong_questions.add_wrong_question(self.cid, "什么是时间复杂度？")["id"]
        wrong_questions.mark_mastered(wid, True)
        rows = wrong_questions.list_wrong_questions(course_id=self.cid, only_unmastered=True)
        self.assertEqual(rows, [], "标记掌握后不应出现在待掌握列表")
        exported = wrong_questions.export_markdown(self.cid)
        self.assertIn("已掌握", exported)

    def test_08_orphan_question_rejected(self):
        from services import wrong_questions
        with self.assertRaises(ValueError):
            wrong_questions.add_wrong_question(99999, "孤儿错题")


class TestFocus(BaseCase):
    def test_09_missing_course_rejected(self):
        from services import focus
        with self.assertRaises(ValueError):
            focus.record_session(25, course_id=99999)

    def test_10_valid_session_and_overview(self):
        from services import focus
        focus.record_session(25, course_id=self.cid, note="单元测试")
        self.assertEqual(focus.list_sessions(10)[0]["minutes"], 25)
        self.assertGreaterEqual(focus.overview()["focus_total_minutes"], 25)

    def test_11_invalid_minutes_rejected(self):
        from services import focus
        for bad in (0, -5, 1500):
            with self.assertRaises(ValueError):
                focus.record_session(bad, course_id=self.cid)


class TestHardware(BaseCase):
    def test_12_due_task_not_marked_without_endpoint(self):
        import hardware.esp32 as esp32
        old_endpoint = esp32.ESP32_ENDPOINT
        esp32.ESP32_ENDPOINT = ""
        try:
            conn = db.get_conn()
            due = (datetime.now() - timedelta(minutes=1)).isoformat(timespec="seconds")
            cur = conn.execute(
                "INSERT INTO review_tasks(course_id, task_name, due_time, notified, created_at) "
                "VALUES(?,?,?,0,?)", (self.cid, "到点复习", due, due))
            tid = cur.lastrowid
            conn.commit()
            conn.close()
            fired = esp32.check_due_tasks()
            self.assertEqual(len(fired), 1)
            self.assertFalse(fired[0]["result"]["sent"])
            conn = db.get_conn()
            notified = conn.execute("SELECT notified FROM review_tasks WHERE id=?", (tid,)).fetchone()[0]
            conn.close()
            self.assertEqual(notified, 0, "未真正下发提醒时不能标记 notified=1")
        finally:
            esp32.ESP32_ENDPOINT = old_endpoint

    def test_13_hardware_status_without_board(self):
        from hardware.esp32 import hardware_status
        status = hardware_status()
        for key in ("pending_tasks", "unmastered_wrong", "focus_active", "display"):
            self.assertIn(key, status)


class TestFileParsing(BaseCase):
    def test_14_extension_whitelist(self):
        from services.files import extract_text
        with self.assertRaises(ValueError):
            extract_text("恶意.exe", b"MZ\x00")

    def test_15_docx_entity_unescape(self):
        from services.files import extract_text
        buf = io.BytesIO()
        with zipfile.ZipFile(buf, "w") as z:
            z.writestr("word/document.xml",
                       '<w:document><w:body><w:p><w:t>Python &amp; UI</w:t></w:p></w:body></w:document>')
        info = extract_text("课件.docx", buf.getvalue())
        self.assertEqual(info["text"], "Python & UI")

    def test_16_oversize_rejected(self):
        from services.files import extract_text
        with self.assertRaises(ValueError):
            extract_text("大文件.txt", b"x" * (2 * 1024 * 1024 + 1))


class TestAgentFallback(BaseCase):
    def test_17_unknown_provider_falls_back(self):
        from agents.factory import get_provider
        provider = get_provider("不存在的提供商")
        self.assertEqual(provider.name, "demo")

    def test_18_demo_completes(self):
        from services.tasks import tutor
        text = tutor("解释一下时间复杂度", provider_name="demo")
        self.assertTrue(isinstance(text, str) and len(text) > 0)


def main():
    suite = unittest.defaultTestLoader.loadTestsFromModule(sys.modules[__name__])

    # run() 会消费 suite 中的用例，先收集再运行，否则结果列表为空
    cases = []
    def walk(s):
        for item in s:
            if isinstance(item, unittest.TestSuite):
                walk(item)
            elif isinstance(item, unittest.TestCase):
                cases.append({
                    "name": item.id().rsplit(".", 1)[-1],
                    "doc": (item.shortDescription() or item.id().split(".")[-2]),
                    "ok": True,
                })
    walk(suite)

    stream = io.StringIO()
    result = unittest.TextTestRunner(stream=stream, verbosity=2).run(suite)

    for case in cases:
        case["ok"] = not any(case["name"] in str(f[0]) for f in result.failures + result.errors)

    payload = {
        "generated_at": datetime.now().isoformat(timespec="seconds"),
        "total": result.testsRun,
        "passed": result.testsRun - len(result.failures) - len(result.errors) - len(result.skipped),
        "failed": len(result.failures),
        "errors": len(result.errors),
        "cases": cases,
        "console": stream.getvalue(),
    }
    out = ROOT / "tests" / "core_results.json"
    out.write_text(json.dumps(payload, ensure_ascii=False, indent=2), encoding="utf-8")
    print(stream.getvalue())
    print("结果已写入：", out)
    return 0 if result.wasSuccessful() else 1


if __name__ == "__main__":
    sys.exit(main())
