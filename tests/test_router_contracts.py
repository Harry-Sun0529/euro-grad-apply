import re
import unittest
from pathlib import Path

SKILLS = Path(__file__).resolve().parents[1] / "skills"
MAIN = "euro-grad-apply"
SCENES = ("euro-school", "euro-docs", "euro-cv", "euro-phd", "euro-apply", "euro-visa")


def read_skill(name: str) -> str:
    return (SKILLS / name / "SKILL.md").read_text(encoding="utf-8")


def description(name: str) -> str:
    return re.search(r"^description:(.*(?:\n[ \t]+.*)*)", read_skill(name), re.M)[1]


class RouterContractTests(unittest.TestCase):
    def test_main_skill_routes_to_every_scene_and_has_a_web_fallback(self):
        main = read_skill(MAIN)
        for name in SCENES:
            self.assertIn(f"/{name}", main)
        self.assertIn("无命令环境降级", main)

    def test_descriptions_have_an_english_trigger(self):
        triggers = {
            MAIN: "European graduate",
            "euro-school": "school selection",
            "euro-docs": "motivation letter",
            "euro-cv": "make me a CV",
            "euro-phd": "PhD application",
            "euro-apply": "how to apply",
            "euro-visa": "visa after offer",
        }
        for name, trigger in triggers.items():
            self.assertIn(trigger, description(name), name)

    def test_cv_advice_goes_to_docs_and_cv_files_go_to_cv(self):
        for phrase in ("简历要放照片吗", "CV 怎么导出 PDF"):
            self.assertIn(phrase, description("euro-docs"))
            self.assertNotIn(phrase, description("euro-cv"))
        self.assertIn("/euro-cv", read_skill("euro-docs"))

    def test_main_description_yields_to_scene_skills(self):
        main = description(MAIN)
        self.assertIn("优先交给", main)
        for phrase in ("帮我做简历", "Uni-assist 怎么填", "怎么套磁", "拿到 offer 了下一步"):
            self.assertNotIn(phrase, main)

    def test_ambiguous_questions_have_an_explicit_route(self):
        main = read_skill(MAIN)
        routes = {
            "帮我做/生成/定制 CV": "/euro-cv",
            "德国还是荷兰": "/euro-school",
            "Uni-assist 怎么填": "/euro-apply",
            "这周该做什么": "/euro-apply",
            "读博/套磁": "/euro-phd",
            "拿到 offer 后怎么办": "/euro-visa",
        }
        for phrase, command in routes.items():
            self.assertRegex(main, rf"{re.escape(phrase)}” → `{command}`")

    def test_main_skill_states_scope_limits(self):
        main = read_skill(MAIN)
        self.assertRegex(main, r"爱尔兰.*对照")
        self.assertRegex(main, r"KAUST.*欧洲")

    def test_visa_defers_to_immigration_offices(self):
        visa = read_skill("euro-visa")
        self.assertIn("permanent-residence-and-citizenship.md", visa)
        self.assertRegex(visa, r"以.*移民局官网为准")

    def test_every_skill_shares_the_profile_protocol(self):
        template = (SKILLS / MAIN / "assets/profile-template.md").read_text(encoding="utf-8")
        for field in ("目标专业", "学位证书名称", "毕业目标", "预算", "目标入学时间", "英语成绩"):
            self.assertIn(field, template)
        for name in (MAIN, *SCENES):
            text = read_skill(name)
            for phrase in ("euro-profile.md", "profile-template.md", "用户同意才", ".gitignore"):
                self.assertIn(phrase, text, name)
            self.assertRegex(text, r"没有文件读写能力.*跳过本节", name)

    def test_tracker_keeps_deadlines_honest(self):
        template = (SKILLS / MAIN / "assets/profile-template.md").read_text(encoding="utf-8")
        for column in ("提交截止", "材料截止", "还缺什么", "状态", "官网核对日期"):
            self.assertIn(f"| {column} |", template)
        apply = read_skill("euro-apply")
        self.assertIn("这周该做什么", description("euro-apply"))
        for phrase in ("待核", "不拿 reference 里的大致日期", "来不及就直说", "不会主动提醒"):
            self.assertIn(phrase, apply)
        timeline = (SKILLS / MAIN / "references/timeline.md").read_text(encoding="utf-8")
        self.assertIn("### 倒排提前量", timeline)

    def test_scene_skills_read_references_on_demand(self):
        for name in SCENES:
            self.assertIn("按需读", read_skill(name), name)


if __name__ == "__main__":
    unittest.main()
