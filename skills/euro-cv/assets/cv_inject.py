#!/usr/bin/env python3
"""把 CV 的 JSON 数据注入 HTML 模板，生成可直接打开的单文件 CV。"""

from __future__ import annotations  # 兼容 macOS 自带的 Python 3.9

import argparse
import json
from pathlib import Path
from typing import Any

PLACEHOLDER = '{"__placeholder__":true}'

TOP_KEYS = {"meta", "name", "contact", "sections"}
SECTION_KEYS = {"title", "entries"}
ENTRY_KEYS = {"title", "meta", "sub", "bullets"}


class InjectionError(ValueError):
    """模板或数据不符合要求。"""


def validate_cv_data(data: Any) -> None:
    """检查数据结构，一次列出全部问题。

    键名写错或类型不对仍是合法 JSON，但模板会静默渲染出空白或残缺的页面。
    下划线开头的键留给调用方存备注，不检查。
    """
    problems: list[str] = []

    def expect(ok: Any, message: str) -> bool:
        if not ok:
            problems.append(message)
        return bool(ok)

    def check_object(value: Any, where: str, allowed: set[str]) -> bool:
        if not expect(isinstance(value, dict), f"{where} 必须是对象"):
            return False
        unknown = sorted(k for k in value if k not in allowed and not k.startswith("_"))
        expect(not unknown, f"{where} 含模板不认识的键 {unknown}，允许的键：{sorted(allowed)}")
        return True

    def check_text(obj: dict, key: str, prefix: str = "", *, required: bool = False) -> None:
        value = obj.get(key)
        if required:
            expect(isinstance(value, str) and value.strip(), f"{prefix}{key} 必须是非空字符串")
        else:
            expect(value is None or isinstance(value, str), f"{prefix}{key} 必须是字符串")

    def check_text_list(obj: dict, key: str, prefix: str = "") -> None:
        value = obj.get(key, [])
        expect(
            isinstance(value, list) and all(isinstance(v, str) for v in value),
            f"{prefix}{key} 必须是字符串数组（多行内容拆成多个元素）",
        )

    def items(obj: dict, key: str, prefix: str = "") -> list:
        value = obj.get(key)
        ok = expect(isinstance(value, list) and value, f"{prefix}{key} 必须是非空数组")
        return value if ok else []

    if check_object(data, "顶层", TOP_KEYS):
        check_text(data, "name", required=True)
        check_text_list(data, "contact")

        meta = data.get("meta")
        if expect(isinstance(meta, dict), "meta 必须是对象"):
            check_text(meta, "cv_id", "meta.", required=True)
            check_text(meta, "doc_title", "meta.")
            check_text(meta, "target", "meta.")
            expect(meta.get("photo") in (None, "on", "off"), 'meta.photo 只能是 "on" 或 "off"')

        for i, section in enumerate(items(data, "sections")):
            where = f"sections[{i}]"
            if not check_object(section, where, SECTION_KEYS):
                continue
            check_text(section, "title", f"{where}.", required=True)
            for j, entry in enumerate(items(section, "entries", f"{where}.")):
                where_entry = f"{where}.entries[{j}]"
                if not check_object(entry, where_entry, ENTRY_KEYS):
                    continue
                for key in ("title", "meta", "sub"):
                    check_text(entry, key, f"{where_entry}.")
                check_text_list(entry, "bullets", f"{where_entry}.")
                expect(any(entry.get(key) for key in ENTRY_KEYS), f"{where_entry} 是空条目")

    if problems:
        raise InjectionError("CV 数据结构不符合模板要求：\n- " + "\n- ".join(problems))


def inject_template(template: str, data: dict) -> str:
    """用 data 替换模板里的占位符。"""
    count = template.count(PLACEHOLDER)
    if count != 1:
        raise InjectionError(f"模板占位符必须恰好出现 1 次，实际为 {count} 次")
    # 转义 < 后，用户文本里的 </script> 不会提前结束数据块；JSON.parse 会还原它。
    payload = json.dumps(data, ensure_ascii=False, separators=(",", ":")).replace("<", "\\u003c")
    return template.replace(PLACEHOLDER, payload)


def inject_files(template: Path, data: Path, output: Path, *, overwrite: bool = False) -> None:
    """读取模板和 JSON，校验后写出 HTML。"""
    if output.exists() and not overwrite:
        raise InjectionError(f"输出文件已存在：{output}。请换文件名，或显式使用 --overwrite。")
    cv = json.loads(data.read_text(encoding="utf-8"))
    validate_cv_data(cv)
    html = inject_template(template.read_text(encoding="utf-8"), cv)
    output.parent.mkdir(parents=True, exist_ok=True)
    output.write_text(html, encoding="utf-8")


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--template", type=Path, required=True, help="HTML 模板路径")
    parser.add_argument("--data", type=Path, required=True, help="CV 数据（JSON）路径")
    parser.add_argument("--output", type=Path, required=True, help="输出 HTML 路径")
    parser.add_argument("--overwrite", action="store_true", help="允许覆盖已有输出文件")
    args = parser.parse_args()
    try:
        inject_files(args.template, args.data, args.output, overwrite=args.overwrite)
    except json.JSONDecodeError as exc:
        parser.error(f"{args.data} 不是合法 JSON：{exc}")
    except (OSError, ValueError) as exc:
        parser.error(str(exc))


if __name__ == "__main__":
    main()
