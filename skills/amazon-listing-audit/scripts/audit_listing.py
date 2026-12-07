"""Local draft structure/length and literal root coverage checks; no network calls."""
import argparse
import json
import re
import unicodedata
import importlib.util
from pathlib import Path

LANGUAGE_PATH = Path(__file__).resolve().parents[2] / 'amazon-sensitive-language/scripts/check_language.py'
_spec = importlib.util.spec_from_file_location('amazon_listing_language', LANGUAGE_PATH)
language = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(language)


def normalize(value):
    return ' '.join(unicodedata.normalize('NFKC', value).casefold().split())


def contains(text, term):
    text, term = normalize(text), normalize(term)
    if not term:
        return False
    if re.search(r'[\u3040-\u30ff\u3400-\u9fff\uac00-\ud7af]', term):
        return term in text
    return re.search(r'(?<!\w)' + re.escape(term) + r'(?!\w)', text) is not None


def audit(data):
    errors, counts, fields, sensitive_hits = [], {}, {}, []
    if not isinstance(data, dict):
        return {'passed': False, 'errors': ['Draft must be an object.']}

    def check(path, value, minimum=1, maximum=None, single_line=True):
        if not isinstance(value, str):
            errors.append(f'{path}: expected text')
            return ''
        counts[path] = len(value)
        if not value.strip() or len(value) < minimum or (maximum is not None and len(value) > maximum):
            errors.append(f'{path}: length {len(value)} outside {minimum}..{maximum}')
        if single_line and ('\n' in value or '\r' in value):
            errors.append(f'{path}: must be one paragraph/line')
        return value

    def items(key, number):
        value = data.get(key)
        if not isinstance(value, list):
            errors.append(f'{key}: expected list')
            return []
        if len(value) != number:
            errors.append(f'{key}: expected {number} items, got {len(value)}')
        result = []
        for i, item in enumerate(value, 1):
            if not isinstance(item, dict):
                errors.append(f'{key}.{i}: expected object')
            else:
                result.append((i, item))
        return result

    def refs(path, item, key):
        value = item.get(key)
        if not isinstance(value, list) or not value or any(not isinstance(x, str) or not x.strip() for x in value):
            errors.append(f'{path}.{key}: nonempty source/fact ID list required')

    def language_check(path, value, kind='body'):
        if not isinstance(value, str):
            return
        for message in language.check_text(value, kind):
            errors.append(f'{path}: {message}')
        sensitive_hits.extend(dict(hit, path=path) for hit in language.scan(value))

    def decorated_title(path, item, heading, limit, emoji_set):
        emoji = item.get('emoji')
        if emoji not in language.EMOJIS:
            errors.append(f'{path}.emoji: missing or unsupported emoji')
            emoji = ''
        emoji_set.add(emoji)
        language_check(path + '.title', heading, 'title')
        return check(path + '.decorated_title', language.render_title(emoji, heading), maximum=limit)

    bullet_emojis, content_emojis = set(), set()
    for i, item in items('bullets', 10):
        path = f'bullets.{i}'
        heading = check(path + '.heading', item.get('heading'), maximum=20)
        body = check(path + '.body', item.get('body'))
        title = decorated_title(path, item, heading, 20, bullet_emojis)
        language_check(path + '.body', body)
        fields[path] = check(path + '.rendered', title + body, 50, 150)
        refs(path, item, 'fact_ids')
    if len(bullet_emojis) < 2:
        errors.append('bullets: do not use the same emoji for all descriptions')
    fields['description'] = check('description', data.get('description'))
    language_check('description', data.get('description'))
    refs('draft', data, 'description_fact_ids')
    for i, item in items('customer_content', 5):
        path = f'customer_content.{i}'
        heading = check(path + '.title', item.get('title'), maximum=50)
        decorated_title(path, item, heading, 50, content_emojis)
        check(path + '.body', item.get('body'), maximum=200)
        language_check(path + '.body', item.get('body'))
        kind = item.get('kind')
        if kind not in ('real_feedback_summary', 'internal_scenario'):
            errors.append(f'{path}: invalid content kind')
        refs(path, item, 'source_ids' if kind == 'real_feedback_summary' else 'fact_ids')
    if len(content_emojis) < 2:
        errors.append('customer_content: do not use the same emoji for all descriptions')
    for i, item in items('qas', 10):
        path = f'qas.{i}'
        check(path + '.question', item.get('question'), maximum=100)
        check(path + '.answer', item.get('answer'), maximum=250)
        language_check(path + '.question', item.get('question'), 'question')
        language_check(path + '.answer', item.get('answer'))
        check(path + '.gap', item.get('gap'), single_line=False)
        refs(path, item, 'fact_ids')

    coverage, seen = [], set()
    roots = data.get('roots', [])
    if not isinstance(roots, list):
        errors.append('roots: expected list')
        roots = []
    for i, item in enumerate(roots, 1):
        if not isinstance(item, dict) or not isinstance(item.get('term'), str) or not item['term'].strip():
            errors.append(f'roots.{i}: nonempty term required')
            continue
        term = item['term']
        if normalize(term) in seen:
            continue
        seen.add(normalize(term))
        locations = [key for key, value in fields.items() if contains(value, term)]
        reason = item.get('exclusion_reason', '')
        if not locations and (not isinstance(reason, str) or not reason.strip()):
            errors.append(f'roots.{i}: unmatched root needs a reason')
        coverage.append({'term': term, 'locations': locations, 'unmatched_reason': reason if not locations else '',
                         'matching': 'literal_candidate_needs_context_review'})
    return {'passed': not errors, 'errors': errors, 'counts': counts, 'root_coverage': coverage,
            'sensitive_hits': sensitive_hits, 'policy_version': language.POLICY['version'],
            'matched_unique_roots': sum(bool(x['locations']) for x in coverage),
            'total_unique_roots': len(coverage),
            'scope': 'Only bullets and description count toward listing coverage.',
            'limitations': 'Does not validate truth, source ID existence, semantics, platform rules or indexing.'}


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument('draft', type=Path)
    parser.add_argument('--out', type=Path)
    args = parser.parse_args()
    try:
        data = json.loads(args.draft.read_text(encoding='utf-8-sig'))
        result = audit(data)
    except (OSError, ValueError) as error:
        result = {'passed': False, 'errors': [str(error)]}
    output = json.dumps(result, ensure_ascii=False, indent=2)
    if args.out:
        args.out.parent.mkdir(parents=True, exist_ok=True)
        args.out.write_text(output + '\n', encoding='utf-8')
    else:
        print(output)
    return 0 if result['passed'] else 1


if __name__ == '__main__':
    raise SystemExit(main())
