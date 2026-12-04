from __future__ import annotations
import re, sys
from pathlib import Path
from typing import Any
import yaml

KEY_RE = re.compile(r'^[a-z0-9_]+(?:\.[a-z0-9_]+)+$')
PARAM_RE = re.compile(r'\{([a-zA-Z0-9_]+)\}')
TYPE_RE = re.compile(r'^(?:int|decimal\(\d+\)|date|product_name|unit_key|disease_key|phone|text_key)$')
OWNERS = {'D', 'B'}
STATUSES = {'empty', 'draft', 'native_reviewed'}

class DupLoader(yaml.SafeLoader):
    pass

def _no_dup(loader: yaml.SafeLoader, node: yaml.nodes.MappingNode) -> dict[str, Any]:
    out: dict[str, Any] = {}
    for k_node, v_node in node.value:
        k = loader.construct_object(k_node, deep=False)
        if k in out:
            raise ValueError(f'Duplicate key: {k}')
        out[k] = loader.construct_object(v_node, deep=True)
    return out

DupLoader.add_constructor(yaml.resolver.BaseResolver.DEFAULT_MAPPING_TAG, _no_dup)

def main() -> int:
    d = Path(__file__).resolve().parent
    cat_path = d / 'message_keys.yaml'
    if not cat_path.exists():
        print(f'Missing {cat_path}', file=sys.stderr)
        return 1
    data = yaml.load(cat_path.read_text(encoding='utf-8'), Loader=DupLoader)
    errs: list[str] = []
    counts = {'empty': 0, 'draft': 0, 'native_reviewed': 0}
    for k, item in data.items():
        if not isinstance(k, str) or not KEY_RE.match(k):
            errs.append(f'Bad key name: {k}')
            continue
        if not isinstance(item, dict):
            errs.append(f'Entry not mapping: {k}')
            continue
        if item.get('owner') not in OWNERS:
            errs.append(f'Bad owner in {k}: {item.get("owner")}')
        en = item.get('en')
        if not isinstance(en, str) or not en.strip():
            errs.append(f'Empty en in {k}')
            en = ''
        ml = item.get('ml') or ''
        st = item.get('ml_status')
        if st not in STATUSES:
            errs.append(f'Bad ml_status in {k}: {st}')
        else:
            counts[st] += 1
        params = item.get('params')
        if not isinstance(params, dict):
            errs.append(f'Missing params dict in {k}')
            params = {}
        for pn, pt in params.items():
            if not isinstance(pt, str) or not TYPE_RE.match(pt):
                errs.append(f'Bad param type {pt} in {k}.{pn}')
        used = set(PARAM_RE.findall(en)) | set(PARAM_RE.findall(ml))
        declared = set(params.keys())
        for u in sorted(used - declared):
            errs.append(f'Undeclared param {{{u}}} in {k}')
        for p in sorted(declared - used):
            errs.append(f'Unused param {p} in {k}')
    refs: dict[str, set[str]] = {}
    for p in sorted(d.iterdir()):
        if p.is_file() and p.name not in {'message_keys.yaml', 'check_keys.py', 'MESSAGE_KEYS.md', 'SCREENS.md'} and p.suffix in {'.yaml', '.yml', '.json', '.py', '.md'}:
            found = set(re.findall(r'\b(?:common|ui|gate|q|opt|dx|plan|fu|esc|err|disclaimer|unit)\.[a-z0-9_]+(?:\.[a-z0-9_]+)*\b', p.read_text(encoding='utf-8', errors='ignore')))
            if found:
                refs[p.name] = found
    missing: dict[str, list[str]] = {'D': [], 'B': []}
    for fn, ks in refs.items():
        for rk in sorted(ks):
            if rk not in data:
                own = 'B' if rk.split('.', 1)[0] in {'q', 'opt', 'dx', 'plan', 'disease', 'prev'} else 'D'
                missing[own].append(f'{rk} ({fn})')
    print(f'Total keys: {len(data)}')
    print(f'ml_status -> empty: {counts["empty"]}, draft: {counts["draft"]}, native_reviewed: {counts["native_reviewed"]}')
    for own in ('D', 'B'):
        if missing[own]:
            print(f'Missing keys ({own}): ' + ', '.join(missing[own]))
    if errs:
        for e in errs:
            print('ERROR:', e)
        return 1
    print('Validation passed with 0 errors.')
    return 0

if __name__ == '__main__':
    raise SystemExit(main())
