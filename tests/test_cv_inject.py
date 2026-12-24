import json
import re
import sys
import tempfile
import unittest
from pathlib import Path

ASSETS = Path(__file__).resolve().parents[1] / "skills/euro-cv/assets"
TEMPLATE = ASSETS / "cv-template.html"
sys.path.insert(0, str(ASSETS))

from cv_inject import InjectionError, inject_files, inject_template, validate_cv_data  # noqa: E402


def sample() -> dict:
    return {
        "meta": {"cv_id": "synthetic", "photo": "off"},
        "name": "Synthetic Person",
        "contact": ["a@example.com"],
        "sections": [
            {"title": "Education", "entries": [
                {"title": "Uni", "meta": "2021–2025", "sub": "B.Eng.", "bullets": ["one"]}
            ]},
            {"title": "Skills", "entries": [{"bullets": ["Python"]}, {"title": "", "bullets": ["SQL"]}]},
        ],
    }


class ValidateTests(unittest.TestCase):
    def test_accepts_documented_schema(self):
        validate_cv_data(sample())

    def test_rejects_misspelled_keys_and_wrong_types(self):
        def education(data):
            return data["sections"][0]

        cases = {
            "entries 写成 items": lambda d: education(d).update(items=education(d).pop("entries")),
            "entry 用了 date": lambda d: education(d)["entries"][0].update(date="2021"),
            "空条目": lambda d: education(d)["entries"].append({}),
            "section 标题为空": lambda d: education(d).update(title=""),
            "contact 是字符串": lambda d: d.update(contact="a@example.com"),
            "bullets 是字符串": lambda d: education(d)["entries"][0].update(bullets="one"),
            "缺 cv_id": lambda d: d["meta"].pop("cv_id"),
            "缺 name": lambda d: d.pop("name"),
            "sections 为空": lambda d: d.update(sections=[]),
            "photo 非法": lambda d: d["meta"].update(photo="yes"),
        }
        for label, mutate in cases.items():
            data = sample()
            mutate(data)
            with self.subTest(label), self.assertRaises(InjectionError):
                validate_cv_data(data)
        with self.assertRaises(InjectionError):
            validate_cv_data(["not", "an", "object"])

    def test_reports_all_problems_at_once(self):
        data = sample()
        del data["name"]
        data["contact"] = "a@example.com"
        with self.assertRaisesRegex(InjectionError, r"(?s)name.*contact"):
            validate_cv_data(data)


class InjectTests(unittest.TestCase):
    def test_user_text_cannot_break_out_of_the_data_block(self):
        data = sample()
        data["name"] = "A < B & C > D"
        data["sections"][0]["entries"][0]["bullets"] = [
            "</script><img src=x onerror=alert(1)>",
            "latency <50ms",
            "literal &lt; and back\\slash",
            "中文 🎓 " + chr(0x2028),
        ]
        html = inject_template(TEMPLATE.read_text(encoding="utf-8"), data)
        # 按浏览器的方式取数据块：读到第一个 </script> 为止
        payload = re.search(r'<script type="application/json" id="cv-data">(.*?)</script>', html, re.S)[1]
        self.assertEqual(json.loads(payload), data)

    def test_template_scripts_are_not_cut_short(self):
        # JS 里（注释也算）出现字面的 </script> 会让浏览器提前结束脚本，整页白屏
        template = TEMPLATE.read_text(encoding="utf-8")
        self.assertEqual(template.count("</script>"), len(re.findall(r"^<script", template, re.M)))

    def test_requires_exactly_one_placeholder(self):
        template = TEMPLATE.read_text(encoding="utf-8")
        for broken in ("<html></html>", template + template):
            with self.assertRaises(InjectionError):
                inject_template(broken, sample())


class InjectFilesTests(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.data = Path(tmp.name) / "data.json"
        self.output = Path(tmp.name) / "out/cv.html"
        self.data.write_text(json.dumps(sample()), encoding="utf-8")

    def test_refuses_to_overwrite_unless_asked(self):
        inject_files(TEMPLATE, self.data, self.output)
        self.output.write_text("用户改过的版本", encoding="utf-8")
        with self.assertRaises(InjectionError):
            inject_files(TEMPLATE, self.data, self.output)
        self.assertEqual(self.output.read_text(encoding="utf-8"), "用户改过的版本")
        inject_files(TEMPLATE, self.data, self.output, overwrite=True)
        self.assertIn("Synthetic Person", self.output.read_text(encoding="utf-8"))

    def test_invalid_data_writes_nothing(self):
        self.data.write_text("{}", encoding="utf-8")
        with self.assertRaises(InjectionError):
            inject_files(TEMPLATE, self.data, self.output)
        self.assertFalse(self.output.exists())


if __name__ == "__main__":
    unittest.main()
