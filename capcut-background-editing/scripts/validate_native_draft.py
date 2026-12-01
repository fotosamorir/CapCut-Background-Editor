#!/usr/bin/env python3
"""Read-only checks for native plaintext CapCut JSON; never launches an app.

Does not prove editor compatibility, speech accuracy, render appearance, cloud
resource availability, or speed-curve semantics. Local WAV PCM lengths are read
from RIFF chunks, including WAVE_FORMAT_EXTENSIBLE, without third-party modules.
"""
import argparse
import json
import math
import struct
from pathlib import Path


def number(value):
    return isinstance(value, (int, float)) and not isinstance(value, bool) and math.isfinite(value)


def wav_duration(path):
    with path.open('rb') as stream:
        file_size = path.stat().st_size
        header = stream.read(12)
        if header[:4] != b'RIFF' or header[8:] != b'WAVE':
            raise ValueError('Only RIFF/WAVE is supported for actual WAV bounds')
        rate = block = size = None
        while True:
            chunk = stream.read(8)
            if len(chunk) != 8:
                break
            tag, length = struct.unpack('<4sI', chunk)
            if stream.tell() + length > file_size:
                raise ValueError('Truncated WAV data/chunk')
            if tag == b'fmt ':
                fmt = stream.read(min(length, 40))
                if len(fmt) < 16:
                    raise ValueError('Truncated WAV format chunk')
                kind, _, rate, _, block, _ = struct.unpack('<HHIIHH', fmt[:16])
                if kind not in (1, 3, 65534):
                    raise ValueError('Compressed WAV format cannot be checked')
                if kind == 65534 and (len(fmt) < 40 or struct.unpack('<H', fmt[24:26])[0] not in (1, 3)):
                    raise ValueError('Only PCM/float extensible WAV is supported')
                stream.seek(length - len(fmt), 1)
            else:
                if tag == b'data':
                    size = length
                stream.seek(length, 1)
            stream.seek(length & 1, 1)
        if not rate or not block or size is None:
            raise ValueError('Missing WAV sample rate, block alignment or data')
        return size / block / rate * 1_000_000


def validate(draft, draft_path, asset_root=None, font_family=None, centered=False):
    errors, warnings, seen, materials, used, wav_cache = [], [], {}, {}, set(), {}
    def check(ok, message):
        if not ok:
            errors.append(message)
        return bool(ok)
    def identity(value, label):
        if check(isinstance(value, str) and bool(value), label + ': missing/non-string ID'):
            check(value not in seen, label + ': duplicate ID ' + value)
            seen[value] = label
    def path_check(raw, label):
        if not raw:
            return None
        if not isinstance(raw, str):
            errors.append(label + ': path is not a string')
            return None
        if '://' in raw or raw.startswith(('asset:', 'data:')):
            warnings.append(label + ': non-local path not verified: ' + raw)
            return None
        path = Path(raw).expanduser()
        if asset_root and (asset_root / path.name).is_file():
            path = asset_root / path.name
        elif not path.is_absolute():
            path = draft_path.parent / path
        return path if check(path.is_file(), label + ': missing local file ' + str(path)) else None
    def timerange(value, label):
        if not check(isinstance(value, dict), label + ': missing timerange object'):
            return None
        start, length = value.get('start'), value.get('duration')
        if check(number(start) and start >= 0 and number(length) and length > 0,
                 label + ': requires nonnegative start and positive duration'):
            return start, length
        return None
    if not isinstance(draft, dict) or not isinstance(draft.get('materials'), dict) or not isinstance(draft.get('tracks'), list):
        return {'status': 'FAIL', 'draft': str(draft_path), 'errors': ['Unsupported layout: expected native materials object and tracks array; STDraft/encrypted drafts are not accepted'], 'warnings': []}
    duration = draft.get('duration')
    check(number(duration) and duration > 0, 'Draft duration must be positive')
    fps = draft.get('fps', 30)
    if not check(number(fps) and fps > 0, 'Draft FPS must be positive'):
        fps = 30
    frame = 1_000_000 / fps
    for bucket, items in draft['materials'].items():
        if not isinstance(items, list):
            warnings.append('Skipped non-array material bucket: ' + bucket)
            continue
        for material in items:
            if not check(isinstance(material, dict), bucket + ': material must be object'):
                continue
            mid = material.get('id')
            identity(mid, 'Material/' + bucket)
            if isinstance(mid, str):
                materials[mid] = (bucket, material)
    segments, captions, max_end = [], 0, 0
    for track in draft['tracks']:
        if not check(isinstance(track, dict), 'Track must be object'):
            continue
        identity(track.get('id'), 'Track')
        items = track.get('segments')
        if not check(isinstance(items, list), 'Track segments must be an array'):
            continue
        ranges = []
        for segment in items:
            if not check(isinstance(segment, dict), 'Segment must be object'):
                continue
            label = 'Segment/' + str(segment.get('id'))
            identity(segment.get('id'), label)
            target = timerange(segment.get('target_timerange'), label + '/target')
            if target:
                ranges.append((target[0], sum(target), label))
                max_end = max(max_end, sum(target))
                if number(duration):
                    check(sum(target) <= duration + 1, label + ': exceeds draft duration')
            refs = segment.get('extra_material_refs', [])
            if not check(isinstance(refs, list), label + ': extra_material_refs must be array'):
                refs = []
            valid_refs = [r for r in refs if isinstance(r, str)]
            check(len(valid_refs) == len(refs) and len(set(valid_refs)) == len(valid_refs), label + ': invalid/duplicate support references')
            for ref in [segment.get('material_id')] + refs:
                if check(isinstance(ref, str) and ref in materials, label + ': unresolved material ' + str(ref)):
                    used.add(ref)
            segments.append((segment, target, label))
        prior = 0
        for start, end, label in sorted(ranges):
            check(start >= prior - 1, label + ': overlaps a segment on the same track')
            prior = max(prior, end)
    if number(duration):
        check(abs(max_end - duration) <= frame, 'Draft duration differs from last segment end by more than one frame')
    for mid in used:
        bucket, material = materials[mid]
        path = path_check(material.get('path'), 'Material/' + mid)
        if bucket in ('videos', 'audios') and not material.get('path'):
            warnings.append('Material/' + mid + ': no local media path; resource availability is unverified')
        if path and path.suffix.lower() == '.wav':
            try:
                wav_cache[mid] = wav_duration(path)
            except (OSError, ValueError, struct.error) as exc:
                errors.append('WAV ' + str(path) + ': ' + str(exc))
    for segment, target, label in segments:
        mid = segment.get('material_id')
        if mid not in materials:
            continue
        _, material = materials[mid]
        if segment.get('source_timerange') is not None:
            source = timerange(segment['source_timerange'], label + '/source')
            if source:
                for bound in (material.get('duration'), wav_cache.get(mid)):
                    if number(bound) and bound > 0:
                        check(sum(source) <= bound + frame, label + ': source exceeds media bounds by more than one frame')
        if material.get('type') != 'subtitle':
            continue
        captions += 1
        if centered:
            transform = ((segment.get('clip') or {}).get('transform') or {})
            check(transform.get('x') == 0 and transform.get('y') == 0 and material.get('alignment') == 1,
                  label + ': subtitle must be center aligned at (0, 0)')
        try:
            content = json.loads(material['content'])
            text, styles = content['text'], content['styles']
            check(isinstance(text, str) and bool(styles), label + ': subtitle requires text and styles')
            units = len(text.encode('utf-16-le')) // 2
            paths = [material.get('font_path')]
            for style in styles:
                span = style.get('range', [])
                check(len(span) == 2 and all(number(x) and int(x) == x for x in span) and 0 <= span[0] <= span[0] + span[1] <= units,
                      label + ': style range exceeds UTF-16 text bounds')
                paths.append((style.get('font') or {}).get('path'))
            for raw in dict.fromkeys(paths):
                path_check(raw, label + '/font')
            if font_family:
                declared = ' '.join(str(material.get(k) or '') for k in ('font_name', 'font_title'))
                effective = [raw or material.get('font_path') for raw in paths]
                for raw in effective:
                    hint = str(raw or '') + (declared if raw == material.get('font_path') else '')
                    check(font_family.casefold() in hint.casefold(), label + ': requested font family not found on a subtitle style')
            words = material.get('words') or {}
            texts, starts, ends = (words.get(k, []) for k in ('text', 'start_time', 'end_time'))
            check(len(texts) == len(starts) == len(ends), label + ': word arrays have different lengths')
            if texts:
                check(''.join(texts) == text, label + ': words do not concatenate to visible text')
                previous = 0
                for start, end in zip(starts, ends):
                    ok = number(start) and number(end) and 0 <= start <= end
                    check(ok and start >= previous - 2 and (not target or end <= target[1] / 1000 + 2), label + ': word timing outside caption or overlapping')
                    if number(end):
                        previous = end
        except (KeyError, TypeError, ValueError, AttributeError) as exc:
            errors.append(label + ': malformed subtitle content: ' + str(exc))
    return {'status': 'FAIL' if errors else 'PASS', 'draft': str(draft_path), 'track_count': len(draft['tracks']),
            'segment_count': len(segments), 'material_count': len(materials), 'caption_count': captions,
            'errors': errors, 'warnings': list(dict.fromkeys(warnings))}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('draft', type=Path)
    parser.add_argument('--asset-root', type=Path, help='Prefer staged files with matching basenames')
    parser.add_argument('--font-family', help='Require this family on subtitle materials only')
    parser.add_argument('--centered-captions', action='store_true')
    parser.add_argument('--report', type=Path, help='Write JSON report; draft is never modified')
    args = parser.parse_args()
    try:
        result = validate(json.loads(args.draft.read_text()), args.draft, args.asset_root, args.font_family, args.centered_captions)
    except (OSError, ValueError, TypeError) as exc:
        result = {'status': 'FAIL', 'draft': str(args.draft), 'errors': ['Cannot validate native draft: ' + str(exc)], 'warnings': []}
    output = json.dumps(result, ensure_ascii=False, indent=2)
    if args.report:
        args.report.write_text(output + '\n')
    print(output)
    return 1 if result['status'] == 'FAIL' else 0


if __name__ == '__main__':
    raise SystemExit(main())
