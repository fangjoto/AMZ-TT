#!/usr/bin/env python3
"""Validate and package ai-amazon-product-line-ops with clean UTF-8 paths."""
from __future__ import annotations

import argparse
import re
import subprocess
import sys
import zipfile
from pathlib import Path

ROOT_NAME = "ai-amazon-product-line-ops"
EXCLUDED_DIRS = {"examples", "demo", "__pycache__"}
EXCLUDED_SUFFIXES = {".zip"}
REQUIRED = {
    "SKILL.md",
    "agents/openai.yaml",
    "references/分类边界.md",
    "references/技能索引.md",
    "references/技能清单.json",
    "references/市场分析/市场调研完整分析清单.md",
    "references/市场分析/市场报告生成与拆解.md",
    "references/市场分析/市场报告生成数据契约.md",
    "references/产品定义与页面/Listing文案与视觉执行.md",
    "references/报告模板与可视化/数据可视化图表选择规则.md",
    "references/报告模板与可视化/市场报告前端样式与排版审查.md",
    "references/报告模板与可视化/输出模板.md",
    "references/广告投放/广告结构与搜索词审计.md",
    "references/广告投放/广告优化与ACOS诊断手册.md",
    "references/利润测算与库存/定价优惠券与毛利指标.md",
    "references/利润测算与库存/库存补货与断货预测.md",
    "references/客服售后与培训/退货退款与质量闭环.md",
    "references/客服售后与培训/Seller Support与FBA Case.md",
    "references/客服售后与培训/运营SOP与团队协作.md",
    "scripts/generate_skill_index.py",
    "assets/amazon-product-analysis-input-template.xlsx",
    "assets/amazon-product-analysis-light-input-template.xlsx",
    "assets/report-template/market-report-template.md",
    "assets/report-template/market-report-template.html",
    "assets/report-template/report.css",
    "assets/report-template/report.js",
}


def read_text(path: Path) -> str:
    try:
        return path.read_text(encoding="utf-8")
    except UnicodeDecodeError as exc:
        raise SystemExit(f"Non-UTF-8 text file: {path}") from exc


def package_files(skill_dir: Path) -> list[Path]:
    files: list[Path] = []
    for path in skill_dir.rglob("*"):
        if not path.is_file():
            continue
        rel = path.relative_to(skill_dir)
        if any(part in EXCLUDED_DIRS for part in rel.parts):
            continue
        if path.name == ".DS_Store" or path.name.startswith("._") or path.name.startswith("."):
            continue
        if path.suffix.lower() in EXCLUDED_SUFFIXES:
            continue
        files.append(path)
    return sorted(files)


def validate_frontmatter(skill_md: Path) -> None:
    text = read_text(skill_md)
    if not text.startswith("---\n"):
        raise SystemExit("SKILL.md must start with YAML frontmatter")
    end = text.find("\n---\n", 4)
    if end == -1:
        raise SystemExit("SKILL.md frontmatter is not closed")
    lines = [line for line in text[4:end].splitlines() if line.strip()]
    keys = [line.split(":", 1)[0].strip() for line in lines if ":" in line]
    if keys != ["name", "description"]:
        raise SystemExit(f"SKILL.md frontmatter keys must be name, description; got {keys}")
    if "name: ai-amazon-product-line-ops" not in text[4:end]:
        raise SystemExit("SKILL.md name must be ai-amazon-product-line-ops")


def validate_paths(skill_dir: Path, files: list[Path]) -> None:
    rels = {path.relative_to(skill_dir).as_posix() for path in files}
    missing = sorted(REQUIRED - rels)
    if missing:
        raise SystemExit("Missing required files:\n" + "\n".join(missing))
    seen_lower: dict[str, str] = {}
    for rel in sorted(rels):
        if "\\" in rel:
            raise SystemExit(f"Backslash path found: {rel}")
        if "\ufffd" in rel or "���" in rel:
            raise SystemExit(f"Mojibake path found: {rel}")
        if rel.startswith(".") or "/." in rel:
            raise SystemExit(f"Hidden file is not allowed in package: {rel}")
        if rel.endswith(".zip"):
            raise SystemExit(f"Nested zip is not allowed in package: {rel}")
        if rel.startswith("examples/") or rel.startswith("demo/"):
            raise SystemExit(f"Demo/example file leaked into package: {rel}")
        if "coffee-machine" in rel:
            raise SystemExit(f"Example report leaked into package: {rel}")
        lower = rel.lower()
        if lower in seen_lower:
            raise SystemExit(f"Case-insensitive duplicate paths: {seen_lower[lower]} and {rel}")
        seen_lower[lower] = rel


def validate_references(skill_dir: Path) -> None:
    missing: list[str] = []
    pattern = re.compile(r"`([^`\n]+?\.(?:md|json|html|css|js|xlsx|py))`")
    for path in [skill_dir / "SKILL.md", *sorted((skill_dir / "references").rglob("*.md"))]:
        if not path.exists():
            continue
        text = read_text(path)
        for ref in pattern.findall(text):
            if "://" in ref or any(token in ref for token in ("{", "}", "<", ">")):
                continue
            candidates = [skill_dir / ref]
            if not ref.startswith(("references/", "assets/", "scripts/")):
                candidates.append(path.parent / ref)
            if not any(target.exists() for target in candidates):
                missing.append(f"{path.relative_to(skill_dir).as_posix()} -> {ref}")
    if missing:
        raise SystemExit("Broken referenced paths:\n" + "\n".join(sorted(set(missing))))


def validate_catalog_and_index(skill_dir: Path) -> None:
    script = skill_dir / "scripts/generate_skill_index.py"
    result = subprocess.run(
        [sys.executable, str(script), str(skill_dir), "--check"],
        text=True,
        capture_output=True,
        check=False,
    )
    if result.returncode:
        detail = (result.stderr or result.stdout).strip()
        raise SystemExit("Skill catalog/index validation failed:\n" + detail)


def validate_agent_metadata(skill_dir: Path) -> None:
    text = read_text(skill_dir / "agents/openai.yaml")
    required = ["interface:", "display_name:", "short_description:", "default_prompt:", "$ai-amazon-product-line-ops"]
    missing = [token for token in required if token not in text]
    if missing:
        raise SystemExit("agents/openai.yaml missing required content:\n" + "\n".join(missing))


def validate_template_assets(skill_dir: Path) -> None:
    template_html = read_text(skill_dir / "assets/report-template/market-report-template.html")
    template_md = read_text(skill_dir / "assets/report-template/market-report-template.md")
    report_js = read_text(skill_dir / "assets/report-template/report.js")
    report_css = read_text(skill_dir / "assets/report-template/report.css")
    required = {
        "market-report-template.html": ["overview_metric_cards", "voc_topic_selector_cards", "data-voc-target", 'id="audit"'],
        "market-report-template.md": ["重点数据总看板", "搜索/BSR", "接口/文件审计"],
        "report.js": ["bindOverviewDashboards", "bindVocBoards", "renderWordCloud", "bindCarousels"],
        "report.css": [".overview-board", ".voc-board", ".wordcloud", ".asin-carousel"],
    }
    content = {
        "market-report-template.html": template_html,
        "market-report-template.md": template_md,
        "report.js": report_js,
        "report.css": report_css,
    }
    missing = [f"{name}: {token}" for name, tokens in required.items() for token in tokens if token not in content[name]]
    if missing:
        raise SystemExit("Template asset missing required hooks:\n" + "\n".join(missing))


def validate(skill_dir: Path) -> list[Path]:
    files = package_files(skill_dir)
    validate_frontmatter(skill_dir / "SKILL.md")
    validate_paths(skill_dir, files)
    validate_references(skill_dir)
    validate_catalog_and_index(skill_dir)
    validate_agent_metadata(skill_dir)
    validate_template_assets(skill_dir)
    return files


def package(skill_dir: Path, output: Path) -> None:
    files = validate(skill_dir)
    output.parent.mkdir(parents=True, exist_ok=True)
    with zipfile.ZipFile(output, "w", compression=zipfile.ZIP_DEFLATED) as zf:
        for path in files:
            rel = path.relative_to(skill_dir).as_posix()
            zf.write(path, f"{ROOT_NAME}/{rel}")


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("skill_dir", nargs="?", default=".")
    parser.add_argument("--output", "-o", default="../ai-amazon-product-line-ops-clean.zip")
    parser.add_argument("--validate-only", action="store_true")
    args = parser.parse_args()
    skill_dir = Path(args.skill_dir).resolve()
    output = Path(args.output).resolve()
    if args.validate_only:
        files = validate(skill_dir)
        print(f"valid: {len(files)} package files")
        return 0
    package(skill_dir, output)
    print(output)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
