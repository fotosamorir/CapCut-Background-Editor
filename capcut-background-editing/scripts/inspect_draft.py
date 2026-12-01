#!/usr/bin/env python3
"""Read native JSON locally; emit only a bounded summary or selected fields."""
import argparse
import json
from pathlib import Path


def inspect(draft, segment_id=None, material_id=None, fields=None):
    if segment_id:
        found = [s for t in draft.get('tracks', []) for s in t.get('segments', [])
                 if s.get('id') == segment_id]
        if len(found) != 1:
            raise ValueError('Expected one segment; found ' + str(len(found)))
        obj = found[0]
        fields = fields or ['id', 'material_id', 'source_timerange', 'target_timerange', 'volume']
    elif material_id:
        found = [m for group in draft.get('materials', {}).values() if isinstance(group, list)
                 for m in group if isinstance(m, dict) and m.get('id') == material_id]
        if len(found) != 1:
            raise ValueError('Expected one material; found ' + str(len(found)))
        obj = found[0]
        fields = fields or ['id', 'type', 'path', 'name', 'duration']
    elif fields:
        obj = draft
    else:
        return {
            **{k: draft.get(k) for k in ('id', 'version', 'new_version', 'fps', 'duration', 'canvas_config')},
            'tracks': [{'id': t.get('id'), 'type': t.get('type'), 'segments': len(t.get('segments', []))}
                       for t in draft.get('tracks', [])],
            'materials': {k: len(v) for k, v in draft.get('materials', {}).items() if isinstance(v, list)},
        }
    result = {}
    for field in fields:
        value = obj
        for key in field.split('.'):
            value = value.get(key) if isinstance(value, dict) else None
        result[field] = value
    return result


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument('draft', type=Path)
    group = p.add_mutually_exclusive_group()
    group.add_argument('--segment')
    group.add_argument('--material')
    p.add_argument('--fields', nargs='+', help='Exact dotted object fields, e.g. clip.transform')
    a = p.parse_args()
    try:
        result = inspect(json.loads(a.draft.read_text()), a.segment, a.material, a.fields)
        output = json.dumps(result, ensure_ascii=False, indent=2)
        if len(output) > 4000:
            raise ValueError('Output exceeds 4000 characters. Select fewer fields or one ID; nothing dumped.')
        print(output)
    except (OSError, ValueError, TypeError) as e:
        p.exit(1, str(e)[:500] + '\n')


if __name__ == '__main__':
    main()
