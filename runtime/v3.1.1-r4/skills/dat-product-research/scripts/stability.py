"""DAT V2.2 additional fail-closed checks. No network or writes."""
from collections import defaultdict
import re

COMMON = frozenset('SUPPLY RATING CONTROL IO COMMUNICATION SAFETY MECHANICAL ENVIRONMENT OPTIONS COMMISSIONING'.split())
EXTRA = {
    'VFD': frozenset('DUTY_OVERLOAD MOTOR_TYPE BRAKING'.split()),
    'PLC': frozenset('CPU_MEMORY EXPANSION MOTION PROGRAM_MIGRATION'.split()),
    'HMI': frozenset('DISPLAY_CUTOUT PLC_DRIVER PROJECT_MIGRATION LICENSE'.split()),
    'SERVO': frozenset('MOTOR_DRIVE_PAIRING FEEDBACK CABLE_PINOUT TORQUE_SPEED INERTIA BRAKING'.split()),
    'OTHER': frozenset({'APPLICATION_REQUIREMENTS'}),
}
DIRECTION = re.compile(r'^([^\s]+) -> ([^\s]+)$')
GATE = re.compile(r'^\[([A-Z_]+)\]\s+\S')
DECISIVE = {'DIRECT', 'CONDITIONAL', 'RETROFIT', 'INCOMPATIBLE'}
PROVEN = {'VERIFIED', 'FAMILY_LEVEL', 'CONDITIONAL', 'NOT_SUPPORTED'}


def gate_ids(a, b):
    return COMMON | EXTRA[a] | EXTRA[b]


def audit(data, details):
    """Call only after baseline schema validation. Return errors and gaps separately.

    No inference of compatibility; identifiers and attestations are structural.
    """
    errors, gaps = [], []
    products = {p['id']: p for p in data['products']}
    variants = {v['id']: v for v in data['variants']}
    sources = {s['id']: s for s in data['sources']}
    by_product = defaultdict(list)
    product_sources = defaultdict(set)
    for v in variants.values():
        by_product[v['product_id']].append(v)
        product_sources[v['product_id']].update(e['source_id'] for e in v['evidence'])
    for branch in data.get('branches', []):
        product_sources[branch['product_id']].update(e['source_id'] for e in branch['evidence'])
    for section in data['sections']:
        for row in section['rows']:
            for cell in row['cells']:
                if cell['status'] in PROVEN | {'NOT_APPLICABLE'} and cell['variant_ids']:
                    product_sources[cell['product_id']].update(e['source_id'] for e in cell['evidence'])
    def evidence_ok(items, product_id=None):
        for e in items:
            s = sources.get(e['source_id'])
            if s and s['checked'] and s['type'] in ('OFFICIAL','USER_SUPPLIED') and e['locator'].strip() not in ('','-','?'):
                if product_id is None or s['manufacturer'].strip().casefold() == products[product_id]['manufacturer'].strip().casefold():
                    return True
        return False
    def pair_evidence(items, a, b):
        # Both sides must have evidence linked to their product records, not merely
        # a matching manufacturer string (particularly for same-vendor comparisons).
        return all(evidence_ok([e for e in items if e['source_id'] in product_sources[pid]], pid) for pid in (a,b))
    # Duplicate SKU/duty/frame is not independent coverage.
    seen_variants = set()
    for v in variants.values():
        key = tuple(str(v[k]).strip().casefold() for k in ('product_id','sku','voltage','duty','frame'))
        if key in seen_variants:
            errors.append(f'V22 duplicate variant: {v["id"]}')
        seen_variants.add(key)
    # Coverage must be valid for each variant, and contradictory claims cannot coexist.
    claims = defaultdict(list)
    for section in data['sections']:
        sid = section['id']
        for row in section['rows']:
            fid = row['field_id']
            for c in row['cells']:
                pid = c['product_id']; st = c['status']
                if pid not in products:
                    continue  # baseline reports invalid refs
                required = fid in details.get(products[pid]['category'], {}).get(str(sid), [])
                for vid in c['variant_ids']:
                    if vid not in variants or variants[vid]['product_id'] != pid:
                        continue
                    if required:
                        key = (vid, sid, fid)
                        claims[key].append(c)
                        if st not in PROVEN and st != 'NOT_APPLICABLE':
                            gaps.append(f'V22 unverified required field: {vid}/{sid}/{fid} ({st})')
                        if st in PROVEN | {'NOT_APPLICABLE'} and not evidence_ok(c['evidence'], pid):
                            gaps.append(f'V22 missing checked manufacturer evidence: {vid}/{sid}/{fid}')
                        if st == 'NOT_APPLICABLE' and len(c['condition'].strip()) < 8:
                            gaps.append(f'V22 missing specific N/A rationale: {vid}/{sid}/{fid}')
                        if fid == 'sku_equivalence' and st == 'NOT_APPLICABLE':
                            gaps.append(f'V22 variant must have explicit comparison row: {vid}')
    for vid, v in variants.items():
        p = products.get(v['product_id'])
        if not p:
            continue
        for sid, fields in details.get(p['category'], {}).items():
            for fid in fields:
                if (vid, int(sid), fid) not in claims:
                    gaps.append(f'V22 missing field: {vid}/{sid}/{fid}')
    for key, cells in claims.items():
        # Different operating conditions may legitimately differ. Same condition + differing
        # value/status must be resolved before a COMPLETE report.
        by_condition = defaultdict(set)
        for c in cells:
            if c['status'] in PROVEN | {'NOT_APPLICABLE'}:
                cond = c['condition'].strip().casefold()
                by_condition[cond].add((c['value'].strip().casefold(), c['unit'].strip().casefold(), c['status']))
        if any(len(v) > 1 for v in by_condition.values()):
            gaps.append('V22 conflicting claims for same condition: '+ '/'.join(map(str,key)))
    if data['mode'] not in ('COMPARE','REPLACE'):
        return errors, list(dict.fromkeys(gaps))
    def parse(direction):
        m = DIRECTION.fullmatch(direction)
        if not m or m[1] == m[2] or m[1] not in products or m[2] not in products:
            errors.append(f'V22 invalid direction (use product_id -> product_id): {direction}')
            return None
        return m[1], m[2]
    gates_by_direction = defaultdict(dict)
    for g in data['gates']:
        pair = parse(g['direction'])
        if not pair:
            continue
        m = GATE.match(g['requirement'])
        if not m:
            errors.append(f'V22 gate requires [GATE_ID] label: {g["requirement"]}')
            continue
        gid = m[1]; a,b = pair
        if gid not in gate_ids(products[a]['category'], products[b]['category']):
            errors.append(f'V22 unknown gate: {g["direction"]}/{gid}')
        if gid in gates_by_direction[g['direction']]:
            errors.append(f'V22 duplicate gate: {g["direction"]}/{gid}')
        gates_by_direction[g['direction']][gid] = g
    decisions = {d['direction']: d for d in data['decisions']}
    if data['mode'] == 'COMPARE':
        for a in products:
            for b in products:
                if a != b and f'{a} -> {b}' not in decisions:
                    gaps.append(f'V22 missing decision: {a} -> {b}')
    for direction,d in decisions.items():
        pair = parse(direction)
        if not pair:
            continue
        a,b = pair; cls = d['classification']
        required = gate_ids(products[a]['category'], products[b]['category'])
        supplied = gates_by_direction.get(direction,{})
        missing = required - supplied.keys()
        local = []
        if missing:
            local.append(f'V22 missing gates: {direction}: {", ".join(sorted(missing))}')
        for gid,g in supplied.items():
            st = g['status']
            if st == 'UNKNOWN':
                local.append(f'V22 unresolved gate: {direction}/{gid}')
            elif not pair_evidence(g['evidence'],a,b):
                local.append(f'V22 gate needs checked evidence for both products: {direction}/{gid}')
            if st in ('NOT_APPLICABLE','CONDITIONAL','FAIL') and len(g['action'].strip()) < 8:
                local.append(f'V22 gate needs specific rationale/action: {direction}/{gid}')
        if cls in DECISIVE:
            errors.extend(local) # DRAFT cannot hide a decisive unsupported conclusion
        else:
            gaps.extend(local)
        if cls == 'DIRECT':
            if d['scope'] != 'SKU' or any(products[x]['scope'] != 'SKU' or len(by_product[x]) != 1 for x in (a,b)):
                errors.append(f'V22 DIRECT requires one exact SKU variant per product: {direction}')
            if any(g['status'] not in ('PASS','NOT_APPLICABLE') for g in supplied.values()):
                errors.append(f'V22 DIRECT has nonpassing gate: {direction}')
            if any(g['status']=='NOT_APPLICABLE' for gid,g in supplied.items() if gid in {'SUPPLY','RATING','MECHANICAL','SAFETY'}):
                errors.append(f'V22 DIRECT cannot waive supply/rating/mechanical/safety: {direction}')
            if gaps:
                errors.append(f'V22 DIRECT forbidden with unresolved required coverage: {direction}')
        if cls == 'CONDITIONAL' and not any(g['status']=='CONDITIONAL' for g in supplied.values()):
            errors.append(f'V22 CONDITIONAL requires a conditional gate: {direction}')
        if cls == 'INCOMPATIBLE' and not any(g['status']=='FAIL' for g in supplied.values()):
            errors.append(f'V22 INCOMPATIBLE requires a failed gate: {direction}')
        if cls == 'RETROFIT' and not any(g['status'] in ('FAIL','CONDITIONAL') for g in supplied.values()):
            errors.append(f'V22 RETROFIT requires a failed or conditional gate: {direction}')
    return list(dict.fromkeys(errors)), list(dict.fromkeys(gaps))


def combine(base, data, details):
    """Merge baseline and V2.2 results; never turn a failure into success."""
    result = {k: list(base.get(k, [])) for k in ('errors','missing','warnings')}
    if not base.get('valid') and not result['errors']:
        result['errors'].append('Baseline validation failed')
    # If baseline failed structurally, do not assume input is safe to inspect.
    if result['errors']:
        return dict(result, valid=False)
    errors, gaps = audit(data,details)
    result['errors'].extend(errors); result['missing'].extend(gaps)
    if data['state'] == 'COMPLETE' and result['missing']:
        result['errors'].append('V22 COMPLETE blocked: unresolved required evidence or coverage')
    if result['missing'] and any(d['classification']=='DIRECT' for d in data['decisions']):
        result['errors'].append('V22 DIRECT blocked: baseline or stability coverage incomplete')
    return dict(result, valid=not result['errors'])
