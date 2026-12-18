"""Read-only checks for a workflow directory and optional installed skills."""
import argparse
import re
import sys
from pathlib import Path
from urllib.parse import unquote, urlsplit


def files_under(folder):
    return {
        p.relative_to(folder): p for p in folder.rglob("*")
        if p.is_file() and not any(part in {".git", "__pycache__", ".DS_Store"}
                                   for part in p.relative_to(folder).parts)
    }


def compare(source, installed, errors):
    expected, actual = files_under(source), files_under(installed)
    for name in sorted(set(expected) | set(actual)):
        label = f"{source.name}/{name.as_posix()}"
        if name not in actual:
            errors.append(f"本机缺少 {label}")
        elif name not in expected:
            errors.append(f"仅本机存在 {label}")
        else:
            a, b = expected[name].read_bytes(), actual[name].read_bytes()
            if a == b:
                continue
            if name.suffix.lower() in {".md", ".txt", ".py", ".json", ".yaml", ".yml", ".js", ".csv"} and (
                    a.replace(b"\r\n", b"\n") == b.replace(b"\r\n", b"\n")):
                print(f"仅换行不同 {label}")
            else:
                errors.append(f"内容不同 {label}")


def check_links(doc, errors):
    body = doc.read_text(encoding="utf-8-sig")
    body = re.sub(r"(?ms)^ *\x60{3}.*?^ *\x60{3} *$", "", body)
    for raw in re.findall(r"\]\((<[^>\n]+>|[^)\s]+)(?:\s+\"[^\"]*\")?\)", body):
        link = urlsplit(raw.strip("<>"))
        if link.scheme or link.netloc or not link.path or link.path.startswith("/"):
            continue
        if not (doc.parent / unquote(link.path)).exists():
            errors.append(f"链接缺失 {doc} → {raw}")


def main():
    parser = argparse.ArgumentParser(description="检查一组技能的名称、相对链接及本机副本。")
    parser.add_argument("folder", type=Path, help="包含多个技能文件夹的业务目录")
    parser.add_argument("--installed", type=Path, help="可选的本机技能目录")
    args = parser.parse_args()
    root = args.folder.resolve()
    entries = sorted(root.glob("*/SKILL.md"))
    if not entries:
        parser.error("该目录下没有找到直接包含 SKILL.md 的子文件夹")
    errors = []
    docs = list(root.glob("*.md"))
    for entry in entries:
        text = entry.read_text(encoding="utf-8-sig")
        header = re.match(r"^---\s*\n(.*?)\n---[ \t]*(?:\n|$)", text, re.S)
        name = re.search(r"""^name:\s*['"]?([\w-]+)['"]?[ \t]*(?:#.*)?$""",
                         header[1], re.M) if header else None
        if not name or name[1] != entry.parent.name:
            errors.append(f"请核实技能名与目录名 {entry}")
        docs.extend(entry.parent.rglob("*.md"))
        if args.installed:
            compare(entry.parent, args.installed / entry.parent.name, errors)
    for doc in docs:
        check_links(doc, errors)
    print(f"检查了 {len(entries)} 个技能、{len(docs)} 份文档，发现 {len(errors)} 项问题。")
    for error in errors:
        print(error)
    return int(bool(errors))


if __name__ == "__main__":
    sys.exit(main())
