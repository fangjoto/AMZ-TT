#!/usr/bin/env python3
"""Generate and validate the human-readable skill index from the JSON catalog."""
from __future__ import annotations

import argparse
import json
import sys
from collections import Counter, defaultdict
from pathlib import Path


def load_catalog(skill_dir: Path) -> dict:
    path = skill_dir / "references/技能清单.json"
    data = json.loads(path.read_text(encoding="utf-8"))
    required = {"来源", "技能数量", "分类", "技能"}
    if set(data) != required:
        raise SystemExit(f"Catalog keys must be {sorted(required)}; got {sorted(data)}")
    skills = data["技能"]
    categories = data["分类"]
    if data["技能数量"] != len(skills):
        raise SystemExit("Catalog 技能数量 does not match 技能 array length")
    if sum(item["技能数量"] for item in categories) != len(skills):
        raise SystemExit("Category counts do not sum to 技能数量")
    names = [item["中文名称"] for item in skills]
    duplicates = sorted(name for name, count in Counter(names).items() if count > 1)
    if duplicates:
        raise SystemExit("Duplicate skill names: " + ", ".join(duplicates))
    declared = {item["名称"]: item["技能数量"] for item in categories}
    actual = Counter(item["中文分类"] for item in skills)
    if declared != dict(actual):
        raise SystemExit(f"Category count mismatch: declared={declared}, actual={dict(actual)}")
    for item in skills:
        ref = item["中文参考文件"]
        if not (skill_dir / ref).is_file():
            raise SystemExit(f"Missing catalog reference: {item['中文名称']} -> {ref}")
    return data


def render_index(data: dict) -> str:
    grouped: dict[str, list[dict]] = defaultdict(list)
    for item in data["技能"]:
        grouped[item["中文分类"]].append(item)
    lines = [
        "# 技能索引",
        "",
        f"本索引由 `references/技能清单.json` 生成，是 {data['技能数量']} 个底层 Skill 的唯一人工可读目录。详细执行规则放在对应业务域文件夹；不要再为每个小 Skill 维护一份分散 Markdown 卡片。",
        "",
        "## 分类汇总",
        "",
        "| 分类 | 技能数量 |",
        "|---|---:|",
    ]
    for category in data["分类"]:
        lines.append(f"| {category['名称']} | {category['技能数量']} |")
    for category in data["分类"]:
        name = category["名称"]
        lines.extend([
            "",
            f"## {name}",
            "",
            "| Skill | 解决的问题 | 适用岗位 | 主参考文件 |",
            "|---|---|---|---|",
        ])
        for item in grouped[name]:
            problems = "<br>".join(str(value).replace("|", "\\|") for value in item["可以解决什么问题"])
            roles = "、".join(str(value).replace("|", "\\|") for value in item["适用岗位"])
            ref = item["中文参考文件"]
            lines.append(f"| {item['中文名称']} | {problems} | {roles} | `{ref}` |")
    return "\n".join(lines) + "\n"


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("skill_dir", nargs="?", default=Path(__file__).resolve().parents[1])
    parser.add_argument("--check", action="store_true")
    args = parser.parse_args()
    skill_dir = Path(args.skill_dir).resolve()
    output = skill_dir / "references/技能索引.md"
    rendered = render_index(load_catalog(skill_dir))
    if args.check:
        if not output.exists() or output.read_text(encoding="utf-8") != rendered:
            print("技能索引.md is not synchronized with 技能清单.json", file=sys.stderr)
            return 1
        print(f"index valid: {rendered.count(chr(10))} lines")
        return 0
    output.write_text(rendered, encoding="utf-8")
    print(output)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
