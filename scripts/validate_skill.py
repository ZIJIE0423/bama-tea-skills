#!/usr/bin/env python3
from __future__ import annotations
import json
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]


def load(path):
    with path.open(encoding='utf-8') as f:
        return json.load(f)


def fail(msg):
    print('ERROR -', msg)
    sys.exit(1)


def main():
    required = [
        'SKILL.md','SYSTEM_PROMPT.md','README.md','manifest.json',
        'references/tea_catalog.json','references/brewing_rules.json','references/persona_model.json',
        'references/language_bridge.md','references/tool_adapter_guide.md','references/portability_contract.md',
        'scripts/tea_master_engine.py','examples/events.sample.json'
    ]
    for r in required:
        if not (ROOT/r).exists():
            fail(f'missing {r}')
    cat = load(ROOT/'references/tea_catalog.json')
    rules = load(ROOT/'references/brewing_rules.json')
    model = load(ROOT/'references/persona_model.json')
    names = {t['name'] for t in cat['teas']}
    if set(rules['single_tea_rules']) - names:
        fail('brewing rule contains tea absent from catalog')
    allowed = set(model['dimensions']) | set(model['flavor_tag_map'])
    for tea in cat['teas']:
        for tag in tea.get('flavor_tags',[]):
            if tag not in model['flavor_tag_map']:
                fail(f'unmapped flavor tag: {tag}')
    if len(model['dimensions']) != 8:
        fail('persona dimensions must be 8')
    engine = ROOT/'scripts/tea_master_engine.py'
    checks = [
        [sys.executable, str(engine), 'identify', '--text', '赛珍珠11111'],
        [sys.executable, str(engine), 'context', '--tea', 'niuyi-12800'],
        [sys.executable, str(engine), 'next-brew', '--tea', 'white-tea-2010', '--brew-no', '1', '--form', 'compressed_tea'],
        [sys.executable, str(engine), 'profile', '--events', str(ROOT/'examples/events.sample.json')],
        [sys.executable, str(engine), 'recommend', '--events', str(ROOT/'examples/events.sample.json'), '--exploration', '0.5'],
    ]
    for cmd in checks:
        p = subprocess.run(cmd, capture_output=True, text=True)
        if p.returncode != 0:
            fail('smoke test failed: ' + ' '.join(cmd) + '\n' + p.stderr)
        try:
            json.loads(p.stdout)
        except Exception:
            fail('engine returned invalid JSON')
    print('OK - skill package validation passed')


if __name__ == '__main__':
    main()
