"""Literal custom exclusions and formatting checks; semantic rewriting stays with the agent."""
import json
import re
import unicodedata
from pathlib import Path

POLICY_PATH = Path(__file__).resolve().parents[1] / 'references/sensitive-terms.json'
POLICY = json.loads(POLICY_PATH.read_text(encoding='utf-8'))
EMOJIS = ('✨', '🧵', '✂️', '💎', '🌸', '🎀', '👗', '📏', '🎨', '🪡', '🎁', '👜', '🧶', '🌼', '🪷', '🧩')


def normalize_for_scan(text):
    text = unicodedata.normalize('NFKC', text)
    text = re.sub(r'([a-z])([A-Z])', r'\1 \2', text).casefold()
    text = ''.join(c for c in text if unicodedata.category(c) != 'Cf')
    return ' '.join(re.findall(r'[a-z0-9]+|%', text))


def scan(text):
    normalized = normalize_for_scan(text)
    hits = []
    for group, terms in POLICY['groups'].items():
        for original in terms:
            variants = [original] + POLICY['aliases'].get(original, [])
            for variant in variants:
                token = normalize_for_scan(variant)
                if token and re.search(r'(?<![a-z0-9])' + re.escape(token) + r'(?![a-z0-9])', normalized):
                    hits.append({'group': group, 'term': original, 'matched_variant': variant})
                    break
    for group, terms in POLICY['style_exclusions'].items():
        for term in terms:
            token = normalize_for_scan(term)
            if re.search(r'(?<![a-z0-9])' + re.escape(token) + r'(?![a-z0-9])', normalized):
                hits.append({'group': group, 'term': term, 'matched_variant': term})
    return hits


def check_text(text, kind='body'):
    errors = []
    if not isinstance(text, str):
        return ['expected text']
    if any(unicodedata.category(c).startswith('L') and c not in 'abcdefghijklmnopqrstuvwxyzABCDEFGHIJKLMNOPQRSTUVWXYZ' for c in text):
        errors.append('only English letters allowed; language still needs human verification')
    if any(unicodedata.category(c) == 'Pd' or c == '\u2212' for c in text):
        errors.append('dash/hyphen/minus is prohibited')
    hits = scan(text)
    if hits:
        errors.append('custom exclusions: ' + ', '.join(x['term'] for x in hits))
    if kind == 'body' and text.strip():
        if unicodedata.category(text.rstrip()[-1]).startswith('P'):
            errors.append('body must not end with punctuation')
        if not re.search(r'[,;:!?\.](?=\s+\S)', text):
            errors.append('body needs meaningful internal clause punctuation')
    if kind == 'title' and (re.search(r'\s', text) or not re.fullmatch(r'[A-Za-z0-9]+', text)):
        errors.append('title must contain English letters/digits with no spaces or brackets')
    return errors


def render_title(emoji, heading):
    return emoji + '【' + heading + '】'
