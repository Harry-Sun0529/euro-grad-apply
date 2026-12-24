#!/usr/bin/env python3
"""校验仓库结构：manifest 一致、引用不断链、合并文件不过期。

用法：python3 scripts/validate.py
"""
import json
import re
import subprocess
import sys
import tempfile
from pathlib import Path

REPO = Path(__file__).resolve().parent.parent
MAIN_SKILL = REPO / "skills/euro-grad-apply"
REFS_DIR = MAIN_SKILL / "references"  # 全仓库唯一存放 reference 的目录
REPO_URL = "https://github.com/Harry-Sun0529/euro-grad-apply"

SKILLS = {p.parent.name: p.read_text(encoding="utf-8") for p in REPO.glob("skills/*/SKILL.md")}


def load_json(path: str) -> dict:
    return json.loads((REPO / path).read_text(encoding="utf-8"))


def check_manifests():
    plugin, *copies = (load_json(f".{p}-plugin/plugin.json") for p in ("claude", "codex", "workbuddy"))
    if any(copy != plugin for copy in copies):
        yield "三份 plugin.json 不一致：改完 .claude-plugin/plugin.json 后 cp 到另外两处"
    required = {"name", "version", "description", "author", "license", "homepage", "repository"}
    if missing := required - plugin.keys():
        yield f"plugin.json 缺字段 {sorted(missing)}"
    entry = load_json(".claude-plugin/marketplace.json")["plugins"][0]
    for field in ("name", "version"):
        if entry[field] != plugin[field]:
            yield f"marketplace 与 plugin.json 的 {field} 不一致：{entry[field]} / {plugin[field]}"


def check_frontmatter():
    for directory in (REPO / "skills").iterdir():
        if directory.is_dir() and directory.name not in SKILLS:
            yield f"skills/{directory.name} 缺 SKILL.md"
    for name, text in SKILLS.items():
        block = re.match(r"---\n(.*?)\n---\n", text, re.S)
        if not block:
            yield f"{name} 没有 frontmatter"
            continue
        if not re.search(rf"^name: {name}$", block[1], re.M):
            yield f"{name} 的 name 与目录名不一致"
        description = re.search(r"^description:(.*(?:\n[ \t]+.*)*)", block[1], re.M)
        if not description or not description[1].strip(" >\n"):
            yield f"{name} 的 description 为空"


def check_references():
    on_disk = {p.name: p.read_text(encoding="utf-8") for p in REFS_DIR.glob("*.md")}
    for name, text in SKILLS.items():
        for ref in sorted(set(re.findall(r"references/([\w.-]+\.md)", text, re.A)) - on_disk.keys()):
            yield f"{name} 引用了不存在的 {ref}"
    for source, text in {**SKILLS, **on_disk}.items():
        for ref, section in re.findall(r"([\w-]+\.md)[^\n§]*?§(\d+(?:\.\d+)?)", text, re.A):
            heading = rf"^#{{2,3}} {re.escape(section)}(?!\d)"
            if ref in on_disk and not re.search(heading, on_disk[ref], re.M):
                yield f"{source} 引用的 {ref} §{section} 不存在"
    for ref in sorted(on_disk):
        if ref not in SKILLS[MAIN_SKILL.name]:
            yield f"主 skill 没有提到 {ref}，网页版用户读不到它"


def check_snapshot():
    readme = (REPO / "README.md").read_text(encoding="utf-8")
    match = re.search(r"内容快照\*\*：(\d{4})-(\d\d) · \*\*下次复审\*\*：(\d{4})-(\d\d)", readme)
    if not match:
        yield "README 缺少内容快照/下次复审行"
        return
    year, month, next_year, next_month = map(int, match.groups())
    months = (next_year - year) * 12 + next_month - month
    if not 1 <= months <= 6:
        yield f"快照与下次复审应间隔 1-6 个月，实为 {months} 个月"


def check_merged_file():
    with tempfile.TemporaryDirectory() as tmp:
        fresh = Path(tmp) / "full.md"
        subprocess.run(["bash", REPO / "scripts/build-merged.sh", fresh],
                       check=True, stdout=subprocess.DEVNULL)
        if fresh.read_bytes() != (REPO / "euro-grad-apply-full.md").read_bytes():
            yield "合并文件已过期：运行 bash scripts/build-merged.sh"


def check_cv_template():
    html = (REPO / "skills/euro-cv/assets/cv-template.html").read_text(encoding="utf-8")
    data_block = '<script type="application/json" id="cv-data">{"__placeholder__":true}</script>'
    if html.count(data_block) != 1:
        yield "数据块必须恰好出现 1 次，否则注入器无法工作"
    if re.search(r"https?://", html.replace(REPO_URL, "")):
        yield "含外部链接，断网时会打不开"
    if not html.rstrip().endswith("</html>"):
        yield "没有以 </html> 结尾，可能被截断"


CHECKS = {
    "插件 manifest": check_manifests,
    "SKILL.md frontmatter": check_frontmatter,
    "reference 引用与章节锚点": check_references,
    "README 快照日期": check_snapshot,
    "合并单文件": check_merged_file,
    "CV 模板": check_cv_template,
}


def main() -> int:
    failed = False
    for label, check in CHECKS.items():
        try:
            problems = list(check())
        except (OSError, ValueError, LookupError, subprocess.CalledProcessError) as exc:
            problems = [f"{type(exc).__name__}: {exc}"]
        print("❌" if problems else "✅", label)
        for problem in problems:
            print("   -", problem)
        failed = failed or bool(problems)
    return int(failed)


if __name__ == "__main__":
    sys.exit(main())
