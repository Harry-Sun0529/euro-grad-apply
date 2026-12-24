import unittest
from pathlib import Path

REPO = Path(__file__).resolve().parents[1]
REFS = REPO / "skills/euro-grad-apply/references"


def read(path: str) -> str:
    return (REPO / path).read_text(encoding="utf-8")


class ReliabilityContractTests(unittest.TestCase):
    def test_link_check_cannot_fail_silently(self):
        workflow = read(".github/workflows/link-check.yml")
        self.assertIn("steps.lychee.outputs.exit_code", workflow)
        self.assertIn("test -s ./lychee-report.md", workflow)
        # lychee 0.24 移除了这个参数，带上它会直接报错退出
        self.assertNotIn("--exclude-mail", workflow)
        # 参数值是正则，写成 ./xxx 匹配不到
        self.assertIn("--exclude-path euro-grad-apply-full.md", workflow)

    def test_merged_file_states_web_limits(self):
        merged = read("euro-grad-apply-full.md")
        for phrase in ("网页版 AI 知识库", "不提供 slash command", "不具备文件读写能力"):
            self.assertIn(phrase, merged)

    def test_references_do_not_promise_file_delivery(self):
        # references 也会进网页版，那里没有文件读写能力
        forbidden = ("双击", "浏览器里编辑", "Ctrl+P", "cv_inject", "生成 HTML", "生成HTML", "生成文件")
        violations = [
            f"{path.name}: {phrase}"
            for path in sorted(REFS.glob("*.md"))
            for phrase in forbidden
            if phrase in path.read_text(encoding="utf-8")
        ]
        self.assertEqual(violations, [])

    def test_aps_distinguishes_processing_time_from_planning_buffer(self):
        skill = read("skills/euro-apply/SKILL.md")
        for phrase in ("8-12 周", "3-6 个月", "规划缓冲", "APS 官网"):
            self.assertIn(phrase, skill)


if __name__ == "__main__":
    unittest.main()
