"""Orchestrate one local Listing project. Codex writes the copy between start and finish."""
import argparse
import json
import sys
from pathlib import Path
from xml.etree.ElementTree import ParseError
from zipfile import BadZipFile, ZIP_DEFLATED, ZipFile

from run import finalize, planning, plan_report, prepare, skeleton
from tables import digest, read, write

VERSION = '4.1'


def start(project, files):
    paths = [f.resolve(strict=True) for f in files]
    if len(set(paths)) != len(paths):
        raise ValueError('同一份资料被重复传入')
    project.mkdir(parents=True, exist_ok=False)
    folder = project / 'input'
    folder.mkdir()
    p = prepare(paths, folder)
    if not any((p['task'], p['keywords'], p['roots'], p['competitors'], p['variants']['variants'])):
        raise ValueError('未识别有效表头，请核对资料和 input/sheets.json')
    data = skeleton(p)
    write(folder / 'draft-template.json', data)
    write(project / 'drafts.json', data)
    write(project / 'project.json', dict(version=VERSION, sources=list(map(str, paths)),
          snapshots={name: digest(folder / name) for name in ('prepared.json', 'sheets.json', 'variants.json')}))
    write(folder / 'state.json', dict(summary=p['summary'], issues=p['issues'], input_versions=p['sources']))


def snapshot(project):
    manifest = read(project / 'project.json')
    if manifest['version'] != VERSION:
        raise ValueError('项目版本不匹配，请用原表创建新项目')
    folder = project / 'input'
    for name in ('prepared.json', 'sheets.json', 'variants.json'):
        if digest(folder / name) != manifest['snapshots'][name]:
            raise ValueError(f'输入快照已变化，请重新建项目 · {name}')
    p = read(folder / 'prepared.json')
    for path, record in zip(manifest['sources'], p['sources'], strict=True):
        if digest(path) != record['sha256']:
            raise ValueError(f"源文件已变化，请重新建项目 · {record['file']}")
    return p


def new_run(project, step):
    runs = project / 'runs'
    runs.mkdir(exist_ok=True)
    number = 1 + max((int(d.name) for d in runs.iterdir() if d.name.isdigit()), default=0)
    out = runs / f'{number:03d}'
    out.mkdir()
    write(out / 'state.json', dict(step=step, status='running'))
    return out


def package(out, summary):
    names = ['Listing.html', 'listing.csv', 'drafts.txt']
    if (out / 'coverage.csv').is_file():
        names.append('coverage.csv')
    if summary:
        if summary.suffix.lower() not in ('.md', '.txt'):
            raise ValueError('分析摘要须为 UTF-8 的 .md 或 .txt 文件')
        name = 'analysis' + summary.suffix.lower()
        (out / name).write_text(summary.read_text(encoding='utf-8-sig'), encoding='utf-8')
        names.append(name)
    pending = out / 'delivery.zip.part'
    with ZipFile(pending, 'x', compression=ZIP_DEFLATED) as z:
        for name in names:
            z.write(out / name, name)
    with ZipFile(pending) as z:
        if z.testzip() is not None or z.namelist() != names:
            raise ValueError('交付包校验失败')
    pending.rename(out / 'delivery.zip')
    return names


def run_step(args):
    project = args.project.resolve()
    if args.step == 'start':
        start(project, args.files)
    elif not (project / 'project.json').is_file():
        raise ValueError('缺少 project.json，请先用 start 创建项目')
    out = new_run(project, args.step)
    try:
        p = snapshot(project)
        data = read(args.drafts or project / 'drafts.json')
        if not isinstance(data, dict):
            raise ValueError('草稿必须是 JSON 对象')
        write(out / 'drafts.json', data)
        if args.step == 'finish':
            state = finalize(p, data, out)
            if state['mechanical_passed']:
                state['files'] = package(out, args.summary)
                state['status'] = 'ready_for_review'
                state['delivery'] = str(out / 'delivery.zip')
                state['delivery_sha256'] = digest(out / 'delivery.zip')
            else:
                state['status'] = 'needs_correction'
        else:
            bundles = planning(p, data)
            plan_report(p, bundles, out)
            state = dict(status='awaiting_copy', variants=len(bundles), summary=p['summary'],
                         issues=p['issues'], options_per_variant=4, publish_verified=False)
        state.update(step=args.step, run=out.name)
    except Exception as exc:
        write(out / 'state.json', dict(step=args.step, status='error', error=str(exc)))
        print(f'诊断目录 · {out}', file=sys.stderr)
        raise
    write(out / 'state.json', state)
    print(json.dumps(dict(output=str(out), **state), ensure_ascii=False))
    return 0 if state['status'] != 'needs_correction' else 1


def main(argv=None):
    cli = argparse.ArgumentParser(description=__doc__)
    steps = cli.add_subparsers(dest='step', required=True)
    for name, help_text in [('start', '读取多表并初排亮点'), ('plan', '按当前标题重算亮点'),
                            ('finish', '终检、计算 ST 并生成交付包')]:
        sub = steps.add_parser(name, help=help_text)
        sub.add_argument('--project', type=Path, required=True, help='项目目录，start 时必须为新路径')
        if name == 'start':
            sub.add_argument('files', nargs='+', type=Path)
            sub.set_defaults(drafts=None)
        else:
            sub.add_argument('--drafts', type=Path, help='本轮另选的草稿，默认使用项目内 drafts.json')
        if name == 'finish':
            sub.add_argument('--summary', type=Path, help='仅将已审阅的 Markdown 或纯文本摘要加入交付包')
    try:
        return run_step(cli.parse_args(argv))
    except (ValueError, KeyError, TypeError, IndexError, AttributeError, OSError, BadZipFile, ParseError) as exc:
        print(f'项目错误 · {exc}', file=sys.stderr)
        return 2


if __name__ == '__main__':
    sys.exit(main())
