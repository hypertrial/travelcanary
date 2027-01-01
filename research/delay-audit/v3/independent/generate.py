#!/usr/bin/env python3
"""Generate an independent worked-example draft for later acceptance checks."""
import csv
import os
import hashlib
from fractions import Fraction
import json
from pathlib import Path

HERE = Path(__file__).resolve().parent
AGENT = os.environ.get('DELAY_EXAMPLE_AGENT')
SESSION = os.environ.get('DELAY_EXAMPLE_SESSION')
if not AGENT or not AGENT.strip() or not SESSION or not SESSION.strip():
    raise SystemExit('DELAY_EXAMPLE_AGENT and DELAY_EXAMPLE_SESSION must be nonblank')
CAUSES = ['carrier_delay', 'weather', 'nas', 'security', 'late_aircraft']
DOT_FIELDS = ['scheduled', 'on_time', 'cancelled', 'diverted'] + CAUSES + [f'{n}_pct' for n in CAUSES]
CM_FIELDS = ['unit', 'rows', 'ambiguous_outcome', 'cancelled', 'diverted']
CASE_WHOLE = 'late cause_sum gap zeros gap_less_z ambiguous scheduled on_time cancelled diverted bts_rows bts_late rows_diff late_diff carrier_delay weather nas security late_aircraft substitute new_gap'.split()
CASE_FRACTION = 'pct_centre shortfall range_low range_high'.split()
CASE_PERCENT = 'late_pct pct_sum pct_upper carrier_delay_pct weather_pct nas_pct security_pct late_aircraft_pct'.split()
CASE_FIELDS = CASE_WHOLE + CASE_FRACTION + CASE_PERCENT


def number(name, unit, whole=False, minimum=None):
    result = {'id': name, 'kind': 'number', 'meaning': name, 'unit': unit, 'whole': whole, 'missing': ['']}
    if minimum is not None:
        result['min'] = minimum
    return result


def text(name):
    return {'id': name, 'kind': 'text', 'meaning': name, 'missing': ['']}


def table(name, fields):
    return {'id': name, 'role': 'reported', 'description': name, 'key': [], 'fields': fields}


tables = [
    table('dot', [number(n, 'percentage points of scheduled flights' if n.endswith('_pct') else 'flights', n in DOT_FIELDS[:4], '0') for n in DOT_FIELDS]),
    table('cm_counts', [text('unit')] + [number(n, 'flights', True) for n in CM_FIELDS[1:]]),
    table('case', [number(n, 'flights', True) for n in CASE_WHOLE] + [number(n, 'flights') for n in CASE_FRACTION] + [number(n, 'percentage points of scheduled flights') for n in CASE_PERCENT]),
]

claims = []
rests_on = {}
cases = []
for claim_id, left, right, section, unit in [
    ('rows-match', 'cm_counts.rows', 'dot.scheduled', '15', 'audit/2025/2025-11/B6'),
    ('cancelled-match', 'cm_counts.cancelled', 'dot.cancelled', '15', 'audit/2025/2025-11/B6'),
    ('diverted-match', 'cm_counts.diverted', 'dot.diverted', '15', 'audit/2025/2025-11/B6'),
    ('case-yx', 'case.ambiguous', 'cm_counts.ambiguous_outcome', '24', 'audit/2025/2025-09/YX'),
]:
    reading = {'id': 'as-claimed', 'description': 'The named quantities agree exactly.', 'unknowns': {},
               'uses': {name: {'radius': {'constant': '0'}, 'exact_because': 'The manual states these figures are exact.'} for name in (left, right)},
               'equations': [{'left': [{'field': left}], 'is': '=', 'right': [{'field': right}]}]}
    claims.append({'id': claim_id, 'description': 'The named quantities agree exactly.', 'population_id': 'carrier-months', 'check': 'linear', 'expect': {}, 'readings': [reading]})
    cite = [{'document': 'manual', 'place': f'section {section}'}]
    rests_on[claim_id] = {'as-claimed': {'reading': cite, 'equations': [cite], 'unknowns': {}}}
    left_table, left_field = left.split('.')
    right_table, right_field = right.split('.')
    for variant, lval, rval, verdict, outcome in [('fits', '1', '1', 'SAT', 'fits'), ('zero', '0', '0', 'SAT', 'fits'), ('contradicts', '1', '2', 'UNSAT', 'contradicts'), ('missing-left', '', '1', 'UNAVAILABLE', 'unknown'), ('missing-right', '1', '', 'UNAVAILABLE', 'unknown')]:
        rows = {}
        for name in (left_table, right_table):
            spec = next(t for t in tables if t['id'] == name)
            row = {f['id']: ('0' if f['kind'] == 'number' else unit) for f in spec['fields']}
            rows[name] = [row]
        rows[left_table][0][left_field] = lval
        rows[right_table][0][right_field] = rval
        case_id = f'{claim_id}-{variant}'
        filename = f'{case_id}.csv'
        path = HERE / filename
        with path.open('w', encoding='utf-8', newline='') as f:
            writer = csv.writer(f, lineterminator='\n')
            writer.writerow(['unit_ref', 'table', 'row', 'field', 'value'])
            for table_name, table_rows in rows.items():
                for index, row in enumerate(table_rows):
                    for field, value in row.items():
                        writer.writerow([unit, table_name, str(index), field, value])
        sha = hashlib.sha256(path.read_bytes()).hexdigest()
        equations = [] if outcome == 'unknown' else [{'left': {'value': lval, 'low': lval, 'high': lval}, 'right': {'value': rval, 'low': rval, 'high': rval}}]
        cases.append({'id': case_id, 'claim': claim_id, 'unit_ref': unit, 'files': [{'name': filename, 'sha256': sha, 'origin': 'invented'}], 'rows': rows,
                      'readings': {'as-claimed': {'outcome': outcome, 'equations': equations}}, 'verdict': verdict})

# Additional exact multi-equation claims from sections 18 and 24.
for name, fields in [
    ('implied', [number(n, 'flights', True) for n in ('late', 'cause_sum', 'gap')]),
    ('cm_late', [text('unit')] + [number(n, 'flights', True) for n in ('late_arrivals', 'late_code_9', 'late_missing_any_cause', 'late_cause_conserving', 'wn_window_late', 'other_window_late', 'f9_missing', 'oo_code9')]),
    ('cm_zero', [text('unit')] + [number(n, 'flights', True) for n in ('late_five_zero', 'late_five_zero_code_9')] + [number('five_zero_arrival_delay_minutes', 'minutes')] + [number(n, 'flights', True) for n in ('wn_window_zero', 'other_window_zero', 'sep_oct_2025_zero', 'wn_zero', 'oo_zero_code9')]),
]:
    tables.append(table(name, fields))


def eq(left, right, relation='='):
    return (left.split(), right.split(), relation)


def same(a, b):
    return eq(a, b)


exact_claims = [
    ('gap-10-37', '16', 'audit/2025/2025-11/B6',
     [eq('dot.scheduled', 'dot.on_time dot.cancelled dot.diverted implied.late'),
      eq('implied.cause_sum', 'dot.carrier_delay dot.weather dot.nas dot.security dot.late_aircraft'),
      eq('implied.late', 'implied.cause_sum implied.gap'),
      eq('implied.gap', '#10', '>='), eq('implied.gap', '#37', '<=')]),
    ('gap-zero', '16', 'audit/2025/2025-11/B6',
     [eq('dot.scheduled', 'dot.on_time dot.cancelled dot.diverted implied.late'),
      eq('implied.cause_sum', 'dot.carrier_delay dot.weather dot.nas dot.security dot.late_aircraft'),
      same('implied.late', 'implied.cause_sum'), eq('implied.gap', '#0')]),
    ('case-jetblue', '18', 'audit/2025/2025-11/B6',
     [same('case.' + n, 'dot.' + n) for n in ('scheduled', 'on_time', 'cancelled', 'diverted')] +
     [eq('dot.scheduled', 'dot.on_time dot.cancelled dot.diverted case.late'), same('case.late', 'cm_late.late_arrivals')]),
    ('case-delta', '24', 'audit/2024/2024-04/DL',
     [same('case.scheduled', 'dot.scheduled'), eq('dot.scheduled', 'dot.on_time dot.cancelled dot.diverted case.late'),
      same('case.bts_rows', 'cm_counts.rows'), same('case.bts_late', 'cm_late.late_arrivals'),
      eq('case.scheduled', 'case.bts_rows case.rows_diff'), eq('case.late', 'case.bts_late case.late_diff')]),
    ('table3', '18', 'audit/2025/2025-11/B6',
     [same('case.' + n, 'implied.' + n) for n in ('late', 'cause_sum', 'gap')] +
     [same('case.zeros', 'cm_zero.late_five_zero'), eq('case.gap', 'case.zeros case.gap_less_z')]),
    ('case-table4', '18', 'audit/2025/2025-11/B6',
     [same('case.' + n, 'dot.' + n) for n in CAUSES + [n + '_pct' for n in CAUSES]] +
     [eq('case.cause_sum', ' '.join('dot.' + n for n in CAUSES)), eq('case.pct_sum', ' '.join('dot.' + n + '_pct' for n in CAUSES))]),
    ('case-substitute', '18', 'audit/2025/2025-11/B6',
     [eq('dot.scheduled', 'dot.on_time dot.cancelled dot.diverted dot.weather dot.nas dot.security dot.late_aircraft case.substitute case.new_gap')]),
    ('boundary-two-flights', '18', 'audit/2025/2025-11/WN',
     [eq('dot.scheduled', 'dot.on_time dot.cancelled dot.diverted dot.carrier_delay dot.weather dot.nas dot.security dot.late_aircraft #10')]),
]
for claim_id, section, unit, equation_pairs in exact_claims:
    refs = list(dict.fromkeys(ref for left, right, _ in equation_pairs for side in (left, right) for ref in side if not ref.startswith('#')))
    def term(ref):
        return {'constant': ref[1:], 'unit': 'flights'} if ref.startswith('#') else {'field': ref}
    reading = {'id': 'as-claimed', 'description': 'The cited exact equalities hold jointly.', 'unknowns': {},
               'uses': {name: {'radius': {'constant': '0'}, 'exact_because': 'The manual states these figures are exact.'} for name in refs},
               'equations': [{'left': [term(ref) for ref in left], 'is': relation, 'right': [term(ref) for ref in right]} for left, right, relation in equation_pairs]}
    claims.append({'id': claim_id, 'description': 'The cited exact equalities hold jointly.', 'population_id': 'carrier-months', 'check': 'linear', 'expect': {}, 'readings': [reading]})
    cite = [{'document': 'manual', 'place': 'section ' + section}]
    rests_on[claim_id] = {'as-claimed': {'reading': cite, 'equations': [cite for _ in equation_pairs], 'unknowns': {}}}
    table_names = list(dict.fromkeys(ref.split('.')[0] for ref in refs))
    variants = [('fits', None, '0', 'SAT', 'fits'), ('contradicts', refs[0], '1', 'UNSAT', 'contradicts')]
    variants += [('missing-' + ref.replace('.', '-'), ref, '', 'UNAVAILABLE', 'unknown') for ref in refs]
    for variant, changed, value, verdict, outcome in variants:
        rows = {}
        for name in table_names:
            spec = next(t for t in tables if t['id'] == name)
            rows[name] = [{f['id']: ('0' if f['kind'] == 'number' else unit) for f in spec['fields']}]
        if claim_id == 'boundary-two-flights':
            rows['dot'][0]['scheduled'] = '10'
        if claim_id == 'gap-10-37':
            rows['dot'][0]['scheduled'] = '10'
            rows['implied'][0]['late'] = '10'
            rows['implied'][0]['gap'] = '10'
        if changed:
            tbl, field = changed.split('.')
            rows[tbl][0][field] = value
        def worked(side):
            total = str(sum(int(ref[1:]) if ref.startswith('#') else int(rows[ref.split('.')[0]][0][ref.split('.')[1]]) for ref in side))
            return {'value': total, 'low': total, 'high': total}
        equations = [] if outcome == 'unknown' else [{'left': worked(left), 'right': worked(right)} for left, right, _ in equation_pairs]
        assert outcome == 'unknown' or (any((int(e['left']['value']) != int(e['right']['value']) if relation == '=' else int(e['left']['value']) < int(e['right']['value']) if relation == '>=' else int(e['left']['value']) > int(e['right']['value'])) for e, (_, _, relation) in zip(equations, equation_pairs)) == (outcome == 'contradicts'))
        case_id = claim_id + '-' + variant
        filename = case_id + '.csv'
        path = HERE / filename
        with path.open('w', encoding='utf-8', newline='') as f:
            writer = csv.writer(f, lineterminator='\n')
            writer.writerow(['unit_ref', 'table', 'row', 'field', 'value'])
            for table_name, table_rows in rows.items():
                for index, row in enumerate(table_rows):
                    for field, cell in row.items():
                        writer.writerow([unit, table_name, str(index), field, cell])
        cases.append({'id': case_id, 'claim': claim_id, 'unit_ref': unit,
                      'files': [{'name': filename, 'sha256': hashlib.sha256(path.read_bytes()).hexdigest(), 'origin': 'invented'}],
                      'rows': rows, 'readings': {'as-claimed': {'outcome': outcome, 'equations': equations}}, 'verdict': verdict})

# The single-equation allocation models use exact rational interval arithmetic.
for claim_id, section, radius, near, include_zero in [
    ('counts', '3', '1/2', '4', False), ('wide', '4', '1', '8', False),
    ('tolerance-two-flights', '18', '2', '15', False), ('counts-net-zeros', '17', '1/2', '4', True),
]:
    refs = ['dot.scheduled', 'dot.on_time', 'dot.cancelled', 'dot.diverted'] + ['dot.' + n for n in CAUSES]
    if include_zero:
        refs.append('cm_zero.late_five_zero')
    uses = {ref: {'radius': {'constant': radius}} if ref in ['dot.' + n for n in CAUSES]
            else {'radius': {'constant': '0'}, 'exact_because': 'The manual states these figures are exact.'} for ref in refs}
    reading = {'id': 'as-claimed' if include_zero or claim_id == 'tolerance-two-flights' else 'allocation',
               'description': 'The figures satisfy the accounting with the cited cause allowances.', 'unknowns': {}, 'uses': uses,
               'equations': [{'left': [{'field': refs[0]}], 'is': '=', 'right': [{'field': ref} for ref in refs[1:]]}]}
    rid = reading['id']
    claims.append({'id': claim_id, 'description': 'The cited allocation accounting holds.', 'population_id': 'carrier-months', 'check': 'linear', 'expect': {}, 'readings': [reading]})
    cite = [{'document': 'manual', 'place': 'section 2'}, {'document': 'manual', 'place': 'section ' + section}]
    rests_on[claim_id] = {rid: {'reading': cite, 'equations': [cite], 'unknowns': {}}}
    unit = 'audit/2025/2025-11/WN' if claim_id == 'tolerance-two-flights' else 'audit/2025/2025-11/B6'
    table_names = ['dot', 'cm_zero'] if include_zero else ['dot']
    variants = [('fits', None, '1', 'SAT', 'fits'), ('zero', None, '0', 'SAT', 'fits'),
                ('near', None, near, 'UNSAT', 'contradicts')] + [('missing-' + ref.replace('.', '-'), ref, '', 'UNAVAILABLE', 'unknown') for ref in refs]
    for variant, changed, scheduled, verdict, outcome in variants:
        rows = {}
        for name in table_names:
            spec = next(t for t in tables if t['id'] == name)
            rows[name] = [{f['id']: ('0' if f['kind'] == 'number' else unit) for f in spec['fields']}]
        rows['dot'][0]['scheduled'] = scheduled
        if changed:
            tbl, field = changed.split('.')
            rows[tbl][0][field] = ''
        high = str(5 * Fraction(radius))
        equations = [] if outcome == 'unknown' else [{'left': {'value': scheduled, 'low': scheduled, 'high': scheduled},
                    'right': {'value': '0', 'low': '0', 'high': high}}]
        assert outcome == 'unknown' or ((Fraction(scheduled) > Fraction(high)) == (outcome == 'contradicts'))
        if variant == 'near':
            assert Fraction(scheduled) <= 2 * Fraction(high)
        case_id = claim_id + '-' + variant
        filename = case_id + '.csv'
        path = HERE / filename
        with path.open('w', encoding='utf-8', newline='') as f:
            writer = csv.writer(f, lineterminator='\n')
            writer.writerow(['unit_ref', 'table', 'row', 'field', 'value'])
            for table_name, table_rows in rows.items():
                for index, row in enumerate(table_rows):
                    for field, cell in row.items():
                        writer.writerow([unit, table_name, str(index), field, cell])
        cases.append({'id': case_id, 'claim': claim_id, 'unit_ref': unit,
                      'files': [{'name': filename, 'sha256': hashlib.sha256(path.read_bytes()).hexdigest(), 'origin': 'invented'}],
                      'rows': rows, 'readings': {rid: {'outcome': outcome, 'equations': equations}}, 'verdict': verdict})

# Both signs are explicit readings; every case works both readings.
for magnitude in (1, 2):
    claim_id = 'gap-' + str(magnitude)
    unit = 'audit/2025/2025-11/B6'
    refs = ['dot.scheduled', 'dot.on_time', 'dot.cancelled', 'dot.diverted', 'implied.late', 'implied.cause_sum', 'implied.gap'] + ['dot.' + n for n in CAUSES]
    def gap_equations(sign):
        n = str(sign * magnitude)
        return [eq('dot.scheduled', 'dot.on_time dot.cancelled dot.diverted implied.late'),
                eq('implied.cause_sum', ' '.join('dot.' + name for name in CAUSES)),
                eq('implied.late', 'implied.cause_sum implied.gap'), eq('implied.gap', '#' + n)]
    def gap_term(ref):
        return {'constant': ref[1:], 'unit': 'flights'} if ref.startswith('#') else {'field': ref}
    uses = {ref: {'radius': {'constant': '0'}, 'exact_because': 'The manual states these figures are exact.'} for ref in refs}
    readings = []
    for rid, sign in [('plus', 1), ('minus', -1)]:
        readings.append({'id': rid, 'description': 'The gap has the cited sign and magnitude.', 'unknowns': {}, 'uses': uses,
                         'equations': [{'left': [gap_term(ref) for ref in left], 'is': relation, 'right': [gap_term(ref) for ref in right]}
                                       for left, right, relation in gap_equations(sign)]})
    claims.append({'id': claim_id, 'description': 'Either signed gap is compatible with the printed figures.', 'population_id': 'carrier-months', 'check': 'linear', 'expect': {}, 'readings': readings})
    cite = [{'document': 'manual', 'place': 'section 16'}]
    rests_on[claim_id] = {rid: {'reading': cite, 'equations': [cite for _ in range(4)], 'unknowns': {}} for rid in ('plus', 'minus')}
    variants = [('plus', None), ('minus', None), ('contradicts', None)] + [('missing-' + ref.replace('.', '-'), ref) for ref in refs]
    for variant, missing in variants:
        rows = {}
        for name in ('dot', 'implied'):
            spec = next(t for t in tables if t['id'] == name)
            rows[name] = [{f['id']: ('0' if f['kind'] == 'number' else unit) for f in spec['fields']}]
        if variant == 'plus':
            rows['dot'][0]['scheduled'] = str(magnitude)
            rows['implied'][0]['late'] = str(magnitude)
            rows['implied'][0]['gap'] = str(magnitude)
        elif variant == 'minus':
            rows['dot'][0]['carrier_delay'] = str(magnitude)
            rows['implied'][0]['cause_sum'] = str(magnitude)
            rows['implied'][0]['gap'] = str(-magnitude)
        if missing:
            tbl, field = missing.split('.')
            rows[tbl][0][field] = ''
        work = {}
        for rid, sign in [('plus', 1), ('minus', -1)]:
            if missing:
                work[rid] = {'outcome': 'unknown', 'equations': []}
                continue
            def point(side):
                total = str(sum(int(ref[1:]) if ref.startswith('#') else int(rows[ref.split('.')[0]][0][ref.split('.')[1]]) for ref in side))
                return {'value': total, 'low': total, 'high': total}
            equations = [{'left': point(left), 'right': point(right)} for left, right, _ in gap_equations(sign)]
            outcome = 'fits' if all(e['left']['value'] == e['right']['value'] for e in equations) else 'contradicts'
            work[rid] = {'outcome': outcome, 'equations': equations}
        verdict = 'UNAVAILABLE' if missing else 'SAT' if any(r['outcome'] == 'fits' for r in work.values()) else 'UNSAT'
        assert verdict == ('SAT' if variant in ('plus', 'minus') else 'UNAVAILABLE' if missing else 'UNSAT')
        case_id = claim_id + '-' + variant
        filename = case_id + '.csv'
        path = HERE / filename
        with path.open('w', encoding='utf-8', newline='') as f:
            writer = csv.writer(f, lineterminator='\n')
            writer.writerow(['unit_ref', 'table', 'row', 'field', 'value'])
            for table_name, table_rows in rows.items():
                for index, row in enumerate(table_rows):
                    for field, cell in row.items():
                        writer.writerow([unit, table_name, str(index), field, cell])
        cases.append({'id': case_id, 'claim': claim_id, 'unit_ref': unit,
                      'files': [{'name': filename, 'sha256': hashlib.sha256(path.read_bytes()).hexdigest(), 'origin': 'invented'}],
                      'rows': rows, 'readings': work, 'verdict': verdict})

# Totals are exact sums of the tested smaller-unit rows.
for record_name, source, row_unit, tested_by in [
    ('days_counts', 'cm_counts', 'carrier_days', 'day-counts'),
    ('cms_counts', 'cm_counts', 'carrier_months', 'cm-counts'),
    ('cms_late', 'cm_late', 'carrier_months', 'cm-late'),
    ('cms_zero', 'cm_zero', 'carrier_months', 'cm-zero'),
]:
    source_table = next(t for t in tables if t['id'] == source)
    tables.append({'id': record_name, 'role': 'record', 'description': 'Claimed rows of the smaller units.',
                   'key': ['unit'], 'row_unit': row_unit, 'tested_by': tested_by, 'fields': source_table['fields']})
tables.append({'id': 'dotrows', 'role': 'record', 'description': 'The carrier-month Table 7A rows.', 'key': ['unit'], 'row_unit': 'carrier_months',
               'fields': [text('unit'), text('carrier'), text('month')] + next(t for t in tables if t['id'] == 'dot')['fields']})
for name, fields in [
    ('study_counts', [number(n, 'flights', True) for n in ('rows', 'ambiguous_outcome')]),
    ('study_late', [number(n, 'flights', True) for n in ('late_arrivals', 'late_code_9', 'late_missing_any_cause', 'late_cause_conserving')]),
    ('study_zero', [number(n, 'flights', True) for n in ('late_five_zero', 'late_five_zero_code_9')] + [number('five_zero_arrival_delay_minutes', 'minutes')]),
]:
    tables.append(table(name, fields))

for claim_id, reported, record, fields, section, row_count in [
    ('cm-counts', 'cm_counts', 'days_counts', ('rows', 'ambiguous_outcome', 'cancelled', 'diverted'), '14', 2),
    ('dotrows-dot', 'dot', 'dotrows', tuple(DOT_FIELDS), '25', 1),
    ('study-counts', 'study_counts', 'cms_counts', ('rows', 'ambiguous_outcome'), '22', 503),
    ('study-late', 'study_late', 'cms_late', ('late_arrivals', 'late_code_9', 'late_missing_any_cause', 'late_cause_conserving'), '22', 503),
    ('study-zero', 'study_zero', 'cms_zero', ('late_five_zero', 'late_five_zero_code_9', 'five_zero_arrival_delay_minutes'), '22', 503),
]:
    unit = 'audit/2025/2025-11/B6' if row_count in (1, 2) else 'audit'
    expected = {'unstated': 'A day with no flight has no row, so the number is not stated.'} if row_count == 2 else {'count': row_count}
    uses = {reported + '.' + n: {'radius': {'constant': '0'}, 'exact_because': 'The manual states totals are exact.'} for n in fields}
    uses.update({record + '.' + n: {'radius': {'constant': '0'}, 'exact_because': 'The manual states totals are exact.'} for n in fields})
    reading = {'id': 'as-claimed', 'description': 'Each claimed total is the exact sum of the smaller-unit values.', 'unknowns': {}, 'uses': uses,
               'equations': [{'left': [{'field': reported + '.' + n}], 'is': '=', 'right': [{'sum': record + '.' + n}]} for n in fields]}
    claims.append({'id': claim_id, 'description': 'The cited totals hold.', 'population_id': 'carrier-months' if row_count in (1, 2) else 'study', 'check': 'linear', 'expect': {record: expected}, 'readings': [reading]})
    cite = [{'document': 'manual', 'place': 'section ' + section}]
    rests_on[claim_id] = {'as-claimed': {'reading': cite, 'equations': [cite for _ in fields], 'unknowns': {}}}
    variants = [('fits', None), ('contradicts', None), ('no-record', None), ('missing-key', None)] + [('missing-reported-' + n, n) for n in fields] + [('missing-record-' + n, n) for n in fields] + ([('part-missing-' + n, n) for n in fields] if row_count != 1 else [])
    if row_count in (1, 503):
        variants += [('wrong-count', None)]
    for variant, changed in variants:
        report_spec = next(t for t in tables if t['id'] == reported)
        record_spec = next(t for t in tables if t['id'] == record)
        report_row = {f['id']: ('0' if f['kind'] == 'number' else unit) for f in report_spec['fields']}
        member_rows = []
        members = [unit] if row_count == 1 else [unit + '/2025-11-' + str(day).zfill(2) for day in (1, 2)] if row_count == 2 else [f'audit/{year}/{year}-{month:02d}/{carrier}' for year, month in [(2023, 11), (2023, 12)] + [(y, m) for y in (2024, 2025) for m in range(1, 13)] + [(2026, m) for m in range(1, 11)] for carrier in ('9E', 'AA', 'AS', 'B6', 'DL', 'F9', 'G4', 'HA', 'MQ', 'NK', 'OH', 'OO', 'UA', 'WN', 'YX')][:503]
        if variant == 'wrong-count':
            members = members + ['audit/2025/2025-11/WN'] if row_count == 1 else members[:-1]
        for member in members:
            member_rows.append({f['id']: ('0' if f['kind'] == 'number' else member) for f in record_spec['fields']})
            if record == 'dotrows':
                member_rows[-1]['carrier'] = member.rsplit('/', 1)[-1]
                member_rows[-1]['month'] = '2025-11'
        if variant == 'no-record':
            member_rows = []
        elif variant == 'missing-key':
            member_rows[0]['unit'] = ''
        if variant == 'contradicts':
            report_row[fields[0]] = '1'
        elif variant.startswith('missing-reported-'):
            report_row[changed] = ''
        elif variant.startswith('missing-record-'):
            for row in member_rows:
                row[changed] = ''
        elif variant.startswith('part-missing-'):
            member_rows[0][changed] = ''
        rows = {reported: [report_row], record: member_rows}
        outcome = 'unknown' if variant.startswith(('missing-', 'part-missing-')) or variant in ('wrong-count', 'no-record', 'missing-key') else 'contradicts' if variant == 'contradicts' else 'fits'
        verdict = 'UNAVAILABLE' if variant.startswith(('missing-reported-', 'missing-record-')) or variant == 'no-record' else 'UNKNOWN' if variant.startswith('part-missing-') or variant in ('wrong-count', 'missing-key') else 'UNSAT' if variant == 'contradicts' else 'SAT'
        equations = [] if outcome == 'unknown' else [{'left': {'value': report_row[n], 'low': report_row[n], 'high': report_row[n]}, 'right': {'value': '0', 'low': '0', 'high': '0'}} for n in fields]
        case_id = claim_id + '-' + variant
        filename = case_id + '.csv'
        path = HERE / filename
        with path.open('w', encoding='utf-8', newline='') as f:
            writer = csv.writer(f, lineterminator='\n')
            writer.writerow(['unit_ref', 'table', 'row', 'field', 'value'])
            for table_name, table_rows in rows.items():
                for index, row in enumerate(table_rows):
                    for field, cell in row.items():
                        writer.writerow([unit, table_name, str(index), field, cell])
        cases.append({'id': case_id, 'claim': claim_id, 'unit_ref': unit,
                      'files': [{'name': filename, 'sha256': hashlib.sha256(path.read_bytes()).hexdigest(), 'origin': 'invented'}],
                      'rows': rows, 'readings': {'as-claimed': {'outcome': outcome, 'equations': equations}}, 'verdict': verdict})

# The study subset columns sum the two member tables independently.
subset_late = ('wn_window_late', 'other_window_late', 'f9_missing', 'oo_code9')
subset_zero = ('wn_window_zero', 'other_window_zero', 'sep_oct_2025_zero', 'wn_zero', 'oo_zero_code9')
subset_fields = subset_late + subset_zero
tables.append(table('subsets', [number(name, 'flights', True) for name in subset_fields]))
subset_source = {name: 'cms_late' for name in subset_late} | {name: 'cms_zero' for name in subset_zero}
subset_uses = {'subsets.' + name: {'radius': {'constant': '0'}, 'exact_because': 'The manual states totals are exact.'} for name in subset_fields}
subset_uses.update({subset_source[name] + '.' + name: {'radius': {'constant': '0'}, 'exact_because': 'The manual states totals are exact.'} for name in subset_fields})
subset_reading = {'id': 'as-claimed', 'description': 'Each column is the exact sum of its smaller-unit column.', 'unknowns': {}, 'uses': subset_uses,
                  'equations': [{'left': [{'field': 'subsets.' + name}], 'is': '=', 'right': [{'sum': subset_source[name] + '.' + name}]} for name in subset_fields]}
claims.append({'id': 'subsets', 'description': 'The cited study subsets hold.', 'population_id': 'study', 'check': 'linear', 'expect': {'cms_late': {'count': 503}, 'cms_zero': {'count': 503}}, 'readings': [subset_reading]})
subset_cite = [{'document': 'manual', 'place': 'section 23'}]
rests_on['subsets'] = {'as-claimed': {'reading': subset_cite, 'equations': [subset_cite for _ in subset_fields], 'unknowns': {}}}
subset_variants = [('fits', None), ('contradicts', None)]
subset_variants += [('missing-reported-' + n, n) for n in subset_fields]
subset_variants += [('missing-record-' + n, n) for n in subset_fields]
subset_variants += [('part-missing-' + n, n) for n in subset_fields]
for rec in ('cms_late', 'cms_zero'):
    subset_variants += [(prefix + '-' + rec, rec) for prefix in ('no-record', 'missing-key', 'wrong-count')]
members = [f'audit/{year}/{year}-{month:02d}/{carrier}' for year, month in [(2023, 11), (2023, 12)] + [(y, m) for y in (2024, 2025) for m in range(1, 13)] + [(2026, m) for m in range(1, 11)] for carrier in ('9E', 'AA', 'AS', 'B6', 'DL', 'F9', 'G4', 'HA', 'MQ', 'NK', 'OH', 'OO', 'UA', 'WN', 'YX')][:503]
for variant, changed in subset_variants:
    report_row = {name: '0' for name in subset_fields}
    rows = {'subsets': [report_row]}
    for rec in ('cms_late', 'cms_zero'):
        spec = next(t for t in tables if t['id'] == rec)
        rows[rec] = [{f['id']: ('0' if f['kind'] == 'number' else member) for f in spec['fields']} for member in members]
    if variant == 'contradicts':
        report_row[subset_fields[0]] = '1'
    elif variant.startswith('missing-reported-'):
        report_row[changed] = ''
    elif variant.startswith('missing-record-'):
        for row in rows[subset_source[changed]]:
            row[changed] = ''
    elif variant.startswith('part-missing-'):
        rows[subset_source[changed]][0][changed] = ''
    elif variant.startswith('no-record-'):
        rows[changed] = []
    elif variant.startswith('missing-key-'):
        rows[changed][0]['unit'] = ''
    elif variant.startswith('wrong-count-'):
        rows[changed].pop()
    outcome = 'unknown' if variant not in ('fits', 'contradicts') else 'contradicts' if variant == 'contradicts' else 'fits'
    verdict = 'UNAVAILABLE' if variant.startswith(('missing-reported-', 'missing-record-', 'no-record-')) else 'UNKNOWN' if outcome == 'unknown' else 'UNSAT' if outcome == 'contradicts' else 'SAT'
    equations = [] if outcome == 'unknown' else [{'left': {'value': report_row[n], 'low': report_row[n], 'high': report_row[n]}, 'right': {'value': '0', 'low': '0', 'high': '0'}} for n in subset_fields]
    case_id = 'subsets-' + variant
    filename = case_id + '.csv'
    path = HERE / filename
    with path.open('w', encoding='utf-8', newline='') as f:
        writer = csv.writer(f, lineterminator='\n')
        writer.writerow(['unit_ref', 'table', 'row', 'field', 'value'])
        for table_name, table_rows in rows.items():
            for index, row in enumerate(table_rows):
                for field, cell in row.items():
                    writer.writerow(['audit', table_name, str(index), field, cell])
    cases.append({'id': case_id, 'claim': 'subsets', 'unit_ref': 'audit',
                  'files': [{'name': filename, 'sha256': hashlib.sha256(path.read_bytes()).hexdigest(), 'origin': 'invented'}],
                  'rows': rows, 'readings': {'as-claimed': {'outcome': outcome, 'equations': equations}}, 'verdict': verdict})

# Percentages are multiplied by exact scheduled flights and inverse percentage points.
for claim_id, radius, near_gap, section, unit in [
    ('percentages', '0.005', 4, '5', 'audit/2025/2025-11/B6'),
    ('tolerance-percentage', '0.01', 8, '24', 'audit/2026/2026-10/WN'),
]:
    pct_fields = [n + '_pct' for n in CAUSES]
    refs = ['dot.scheduled', 'dot.on_time', 'dot.cancelled', 'dot.diverted'] + ['dot.' + n for n in pct_fields]
    uses = {ref: {'radius': {'constant': radius}} if ref in ['dot.' + n for n in pct_fields] else {'radius': {'constant': '0'}, 'exact_because': 'The manual states these figures are exact.'} for ref in refs}
    right = [{'field': ref} for ref in refs[1:4]] + [
        {'field': 'dot.' + name, 'times': [{'field': 'dot.scheduled'}, {'constant': '1/100', 'unit': '1/percentage points of scheduled flights'}]} for name in pct_fields]
    rid = 'allocation' if claim_id == 'percentages' else 'as-claimed'
    reading = {'id': rid, 'description': 'The cited percentage allocation accounting holds.', 'unknowns': {}, 'uses': uses,
               'equations': [{'left': [{'field': 'dot.scheduled'}], 'is': '=', 'right': right}]}
    claims.append({'id': claim_id, 'description': 'The cited percentage allocation accounting holds.', 'population_id': 'carrier-months', 'check': 'linear', 'expect': {}, 'readings': [reading]})
    cite = [{'document': 'manual', 'place': 'section 5'}] + ([{'document': 'manual', 'place': 'section ' + section}] if section != '5' else [])
    rests_on[claim_id] = {rid: {'reading': cite, 'equations': [cite], 'unknowns': {}}}
    variants = [('fits', None), ('near', None), ('zero', None), ('zero-contradicts', None)] + [('missing-' + ref.replace('.', '-'), ref) for ref in refs]
    for variant, missing in variants:
        spec = next(t for t in tables if t['id'] == 'dot')
        row = {f['id']: '0' for f in spec['fields']}
        if variant in ('zero', 'zero-contradicts'):
            row['scheduled'] = '0'
            row['on_time'] = '1' if variant == 'zero-contradicts' else '0'
        else:
            row['scheduled'] = '10000'
            row['on_time'] = str(10000 - (near_gap if variant == 'near' else 1))
        if missing:
            row[missing.split('.')[1]] = ''
        rows = {'dot': [row]}
        outcome = 'unknown' if missing or variant == 'zero' else 'contradicts' if variant in ('near', 'zero-contradicts') else 'fits'
        verdict = 'UNAVAILABLE' if missing else 'UNKNOWN' if variant == 'zero' else 'UNSAT' if outcome == 'contradicts' else 'SAT'
        if missing:
            equations = []
        else:
            scheduled = Fraction(row['scheduled']); ontime = Fraction(row['on_time'])
            rhs_high = ontime + 5 * Fraction(radius) * scheduled / 100
            equations = [{'left': {'value': str(scheduled), 'low': str(scheduled), 'high': str(scheduled)},
                          'right': {'value': str(ontime), 'low': str(ontime), 'high': str(rhs_high)}}]
            assert (scheduled < ontime or scheduled > rhs_high) == (outcome == 'contradicts')
            if variant == 'near':
                assert scheduled <= ontime + 10 * Fraction(radius) * scheduled / 100
        case_id = claim_id + '-' + variant
        filename = case_id + '.csv'
        path = HERE / filename
        with path.open('w', encoding='utf-8', newline='') as f:
            writer = csv.writer(f, lineterminator='\n')
            writer.writerow(['unit_ref', 'table', 'row', 'field', 'value'])
            for field, cell in row.items():
                writer.writerow([unit, 'dot', '0', field, cell])
        cases.append({'id': case_id, 'claim': claim_id, 'unit_ref': unit,
                      'files': [{'name': filename, 'sha256': hashlib.sha256(path.read_bytes()).hexdigest(), 'origin': 'invented'}],
                      'rows': rows, 'readings': {rid: {'outcome': outcome, 'equations': equations}}, 'verdict': verdict})

# The carrier-delay range has exact endpoints and an exact lower bound.
unit = 'audit/2025/2025-11/B6'
refs = ['case.range_low', 'case.range_high', 'dot.scheduled', 'dot.carrier_delay_pct', 'dot.carrier_delay']
factors = [{'field': 'dot.scheduled'}, {'constant': '1/100', 'unit': '1/percentage points of scheduled flights'}]
pct_tolerance = {'constant': '0.005', 'unit': 'percentage points of scheduled flights', 'times': factors}
pct_value = {'field': 'dot.carrier_delay_pct', 'times': factors}
range_equations = [
    {'left': [{'field': 'case.range_low'}, pct_tolerance], 'is': '=', 'right': [pct_value]},
    {'left': [{'field': 'case.range_high'}], 'is': '=', 'right': [pct_value, pct_tolerance]},
    {'left': [{'field': 'case.range_low'}], 'is': '>=', 'right': [{'field': 'dot.carrier_delay'}, {'constant': '1/2', 'unit': 'flights'}]},
]
uses = {ref: {'radius': {'constant': '0'}, 'exact_because': 'The manual states these figures are exact.'} for ref in refs}
reading = {'id': 'as-claimed', 'description': 'The range endpoints and lower bound hold.', 'unknowns': {}, 'uses': uses, 'equations': range_equations}
claims.append({'id': 'case-range', 'description': 'The cited single-month range holds.', 'population_id': 'carrier-months', 'check': 'linear', 'expect': {}, 'readings': [reading]})
cite = [{'document': 'manual', 'place': 'section 18'}]
rests_on['case-range'] = {'as-claimed': {'reading': cite, 'equations': [cite, cite, cite], 'unknowns': {}}}
variants = [('fits', None), ('contradicts', None), ('zero-contradicts', None)] + [('missing-' + ref.replace('.', '-'), ref) for ref in refs]
for variant, missing in variants:
    rows = {}
    for name in ('case', 'dot'):
        spec = next(t for t in tables if t['id'] == name)
        rows[name] = [{f['id']: '0' for f in spec['fields']}]
    rows['dot'][0]['scheduled'] = '100'
    rows['dot'][0]['carrier_delay_pct'] = '1'
    rows['case'][0]['range_low'] = '0.995'
    rows['case'][0]['range_high'] = '1.005'
    if variant == 'contradicts':
        rows['case'][0]['range_low'] = '0.994'
    elif variant == 'zero-contradicts':
        rows['dot'][0]['scheduled'] = '0'
        rows['case'][0]['range_low'] = rows['case'][0]['range_high'] = '0'
    if missing:
        tbl, field = missing.split('.')
        rows[tbl][0][field] = ''
    outcome = 'unknown' if missing else 'fits' if variant == 'fits' else 'contradicts'
    verdict = 'UNAVAILABLE' if missing else 'SAT' if outcome == 'fits' else 'UNSAT'
    if missing:
        worked = []
    else:
        scheduled = Fraction(rows['dot'][0]['scheduled'])
        pct = Fraction(rows['dot'][0]['carrier_delay_pct'])
        count = Fraction(rows['dot'][0]['carrier_delay'])
        low, high = (Fraction(rows['case'][0][n]) for n in ('range_low', 'range_high'))
        vals = [(low + scheduled * Fraction('0.005') / 100, scheduled * pct / 100),
                (high, scheduled * pct / 100 + scheduled * Fraction('0.005') / 100), (low, count + Fraction(1, 2))]
        worked = [{'left': {'value': str(l), 'low': str(l), 'high': str(l)}, 'right': {'value': str(r), 'low': str(r), 'high': str(r)}} for l, r in vals]
        assert ((vals[0][0] != vals[0][1] or vals[1][0] != vals[1][1] or vals[2][0] < vals[2][1]) == (outcome == 'contradicts'))
    case_id = 'case-range-' + variant
    filename = case_id + '.csv'
    path = HERE / filename
    with path.open('w', encoding='utf-8', newline='') as f:
        writer = csv.writer(f, lineterminator='\n')
        writer.writerow(['unit_ref', 'table', 'row', 'field', 'value'])
        for table_name, table_rows in rows.items():
            for index, row in enumerate(table_rows):
                for field, cell in row.items():
                    writer.writerow([unit, table_name, str(index), field, cell])
    cases.append({'id': case_id, 'claim': 'case-range', 'unit_ref': unit,
                  'files': [{'name': filename, 'sha256': hashlib.sha256(path.read_bytes()).hexdigest(), 'origin': 'invented'}],
                  'rows': rows, 'readings': {'as-claimed': {'outcome': outcome, 'equations': worked}}, 'verdict': verdict})

# Southwest's exact accounting shares one rounded published percentage.
unit = 'audit/2026/2026-10/WN'
base = ('scheduled', 'on_time', 'cancelled', 'diverted')
percent_fields = [name + '_pct' for name in CAUSES]
refs = ['case.' + n for n in base] + ['dot.' + n for n in base] + ['case.late', 'case.late_pct', 'case.pct_sum', 'case.pct_upper', 'case.pct_centre', 'case.shortfall'] + ['dot.' + n for n in percent_fields]
uses = {ref: ({'radius': {'printed': 6}} if ref == 'case.late_pct' else {'radius': {'constant': '0'}, 'exact_because': 'The manual states these figures are exact.'}) for ref in refs}
factors = [{'field': 'dot.scheduled'}, {'constant': '1/100', 'unit': '1/percentage points of scheduled flights'}]
def multiplied(ref):
    return {'field': ref, 'times': factors}
sw_equations = [{'left': [{'field': 'case.' + n}], 'is': '=', 'right': [{'field': 'dot.' + n}]} for n in base]
sw_equations += [
    {'left': [{'field': 'dot.scheduled'}], 'is': '=', 'right': [{'field': 'dot.on_time'}, {'field': 'dot.cancelled'}, {'field': 'dot.diverted'}, {'field': 'case.late'}]},
    {'left': [multiplied('case.late_pct')], 'is': '=', 'right': [{'field': 'case.late'}]},
    {'left': [{'field': 'case.pct_sum'}], 'is': '=', 'right': [{'field': 'dot.' + n} for n in percent_fields]},
    {'left': [{'field': 'case.pct_upper'}], 'is': '=', 'right': [{'field': 'case.pct_sum'}, {'constant': '0.025', 'unit': 'percentage points of scheduled flights'}]},
    {'left': [{'field': 'case.pct_centre'}], 'is': '=', 'right': [multiplied('dot.' + n) for n in percent_fields]},
    {'left': [{'field': 'case.late'}], 'is': '=', 'right': [multiplied('case.pct_upper'), {'field': 'case.shortfall'}]},
]
reading = {'id': 'as-claimed', 'description': 'The cited single-month percentage accounting holds.', 'unknowns': {}, 'uses': uses, 'equations': sw_equations}
claims.append({'id': 'case-southwest', 'description': 'The cited single-month percentage accounting holds.', 'population_id': 'carrier-months', 'check': 'linear', 'expect': {}, 'readings': [reading]})
cite = [{'document': 'manual', 'place': 'section 24'}, {'document': 'manual', 'place': 'section 5'}]
rests_on['case-southwest'] = {'as-claimed': {'reading': cite, 'equations': [cite for _ in sw_equations], 'unknowns': {}}}
variants = [('fits', None), ('near', None), ('zero', None), ('zero-contradicts', None)] + [('missing-' + ref.replace('.', '-'), ref) for ref in refs]
for variant, missing in variants:
    rows = {}
    for name in ('case', 'dot'):
        spec = next(t for t in tables if t['id'] == name)
        rows[name] = [{f['id']: '0' for f in spec['fields']}]
    case, dot = rows['case'][0], rows['dot'][0]
    if variant in ('zero', 'zero-contradicts'):
        case['late_pct'] = '0.000000'
        case['pct_upper'] = '0.025'
        if variant == 'zero-contradicts':
            case['scheduled'] = '1'
    else:
        case['scheduled'] = dot['scheduled'] = '100'
        case['on_time'] = dot['on_time'] = '99'
        case['late'] = '1'
        case['late_pct'] = '1.000001' if variant == 'near' else '1.000000'
        case['pct_upper'] = '0.025'
        case['shortfall'] = '0.975'
    if missing:
        tbl, field = missing.split('.')
        rows[tbl][0][field] = ''
    outcome = 'unknown' if missing or variant == 'zero' else 'contradicts' if variant in ('near', 'zero-contradicts') else 'fits'
    verdict = 'UNAVAILABLE' if missing else 'UNKNOWN' if variant == 'zero' else 'UNSAT' if outcome == 'contradicts' else 'SAT'
    if missing:
        worked = []
    else:
        S = Fraction(dot['scheduled']); pct = lambda n: Fraction(dot[n]); c = lambda n: Fraction(case[n]); d = lambda n: Fraction(dot[n])
        values = [(c(n), d(n)) for n in base] + [(S, d('on_time') + d('cancelled') + d('diverted') + c('late')),
                  (c('late_pct') * S / 100, c('late')), (c('pct_sum'), sum(pct(n) for n in percent_fields)),
                  (c('pct_upper'), c('pct_sum') + Fraction('0.025')),
                  (c('pct_centre'), sum(pct(n) * S / 100 for n in percent_fields)),
                  (c('late'), c('pct_upper') * S / 100 + c('shortfall'))]
        worked = []
        for index, (left, right) in enumerate(values):
            move = Fraction('0.0000005') * S / 100 if index == 5 else Fraction(0)
            worked.append({'left': {'value': str(left), 'low': str(max(Fraction(0), left - move)), 'high': str(left + move)},
                           'right': {'value': str(right), 'low': str(right), 'high': str(right)}})
        any_failed = any(Fraction(e['left']['low']) > Fraction(e['right']['high']) or Fraction(e['right']['low']) > Fraction(e['left']['high']) for e in worked)
        assert any_failed == (outcome == 'contradicts')
        if variant == 'near':
            assert abs(values[5][0] - values[5][1]) <= Fraction('0.000001') * S / 100
    case_id = 'case-southwest-' + variant
    filename = case_id + '.csv'; path = HERE / filename
    with path.open('w', encoding='utf-8', newline='') as f:
        writer = csv.writer(f, lineterminator='\n')
        writer.writerow(['unit_ref', 'table', 'row', 'field', 'value'])
        for table_name, table_rows in rows.items():
            for index, row in enumerate(table_rows):
                for field, cell in row.items():
                    writer.writerow([unit, table_name, str(index), field, cell])
    cases.append({'id': case_id, 'claim': 'case-southwest', 'unit_ref': unit,
                  'files': [{'name': filename, 'sha256': hashlib.sha256(path.read_bytes()).hexdigest(), 'origin': 'invented'}],
                  'rows': rows, 'readings': {'as-claimed': {'outcome': outcome, 'equations': worked}}, 'verdict': verdict})

# Study-wide Table 7A arithmetic; the record count is itself tested.
dot_total_fields = ('rows', 'scheduled', 'on_time', 'cancelled', 'diverted', 'late', 'cause_sum', 'gap')
tables.append(table('dot_total', [number(name, 'carrier_months' if name == 'rows' else 'flights', True) for name in dot_total_fields]))
dotrows_fields = ('scheduled', 'on_time', 'cancelled', 'diverted') + tuple(CAUSES)
refs = ['dot_total.' + n for n in dot_total_fields] + ['dotrows.' + n for n in dotrows_fields]
uses = {ref: {'radius': {'constant': '0'}, 'exact_because': 'The manual states totals are exact.'} for ref in refs}
eqs = [{'left': [{'field': 'dot_total.rows'}], 'is': '=', 'right': [{'count': 'dotrows'}]}]
eqs += [{'left': [{'field': 'dot_total.' + n}], 'is': '=', 'right': [{'sum': 'dotrows.' + n}]} for n in ('scheduled', 'on_time', 'cancelled', 'diverted')]
eqs += [
    {'left': [{'sum': 'dotrows.scheduled'}], 'is': '=', 'right': [{'sum': 'dotrows.' + n} for n in ('on_time', 'cancelled', 'diverted')] + [{'field': 'dot_total.late'}]},
    {'left': [{'field': 'dot_total.cause_sum'}], 'is': '=', 'right': [{'sum': 'dotrows.' + n} for n in CAUSES]},
    {'left': [{'field': 'dot_total.late'}], 'is': '=', 'right': [{'field': 'dot_total.cause_sum'}, {'field': 'dot_total.gap'}]},
]
reading = {'id': 'as-claimed', 'description': 'The cited study totals hold.', 'unknowns': {}, 'uses': uses, 'equations': eqs}
claims.append({'id': 'dot-study', 'description': 'The cited study Table 7A totals hold.', 'population_id': 'study', 'check': 'linear', 'expect': {'dotrows': {'unstated': 'The number of rows is not stated in advance.'}}, 'readings': [reading]})
cite = [{'document': 'manual', 'place': 'section 22'}]
rests_on['dot-study'] = {'as-claimed': {'reading': cite, 'equations': [cite for _ in eqs], 'unknowns': {}}}
variants = [('fits', None), ('contradicts', None), ('no-record', None), ('missing-key', None)]
variants += [('missing-reported-' + n, n) for n in dot_total_fields]
variants += [('missing-record-' + n, n) for n in dotrows_fields]
variants += [('part-missing-' + n, n) for n in dotrows_fields]
members = [f'audit/{year}/{year}-{month:02d}/{carrier}' for year, month in [(2023, 11), (2023, 12)] + [(y, m) for y in (2024, 2025) for m in range(1, 13)] + [(2026, m) for m in range(1, 11)] for carrier in ('9E', 'AA', 'AS', 'B6', 'DL', 'F9', 'G4', 'HA', 'MQ', 'NK', 'OH', 'OO', 'UA', 'WN', 'YX')][:503]
for variant, changed in variants:
    report = {name: ('503' if name == 'rows' else '0') for name in dot_total_fields}
    spec = next(t for t in tables if t['id'] == 'dotrows')
    member_rows = []
    for member in members:
        row = {f['id']: ('0' if f['kind'] == 'number' else member) for f in spec['fields']}
        row['carrier'] = member.rsplit('/', 1)[-1]; row['month'] = member.split('/')[2]
        member_rows.append(row)
    if variant == 'contradicts': report['rows'] = '502'
    elif variant == 'no-record': member_rows = []
    elif variant == 'missing-key': member_rows[0]['unit'] = ''
    elif variant.startswith('missing-reported-'): report[changed] = ''
    elif variant.startswith('missing-record-'):
        for row in member_rows: row[changed] = ''
    elif variant.startswith('part-missing-'): member_rows[0][changed] = ''
    rows = {'dot_total': [report], 'dotrows': member_rows}
    outcome = 'unknown' if variant not in ('fits', 'contradicts') else 'contradicts' if variant == 'contradicts' else 'fits'
    verdict = 'UNAVAILABLE' if variant.startswith(('missing-reported-', 'missing-record-')) or variant == 'no-record' else 'UNKNOWN' if outcome == 'unknown' else 'UNSAT' if outcome == 'contradicts' else 'SAT'
    def side(n): return {'value': str(n), 'low': str(n), 'high': str(n)}
    worked = [] if outcome == 'unknown' else [{'left': side(report['rows']), 'right': side(len(member_rows))}] + [{'left': side(0), 'right': side(0)} for _ in eqs[1:]]
    case_id = 'dot-study-' + variant; filename = case_id + '.csv'; path = HERE / filename
    with path.open('w', encoding='utf-8', newline='') as f:
        writer = csv.writer(f, lineterminator='\n'); writer.writerow(['unit_ref', 'table', 'row', 'field', 'value'])
        for table_name, table_rows in rows.items():
            for index, row in enumerate(table_rows):
                for field, cell in row.items(): writer.writerow(['audit', table_name, str(index), field, cell])
    cases.append({'id': case_id, 'claim': 'dot-study', 'unit_ref': 'audit', 'files': [{'name': filename, 'sha256': hashlib.sha256(path.read_bytes()).hexdigest(), 'origin': 'invented'}],
                  'rows': rows, 'readings': {'as-claimed': {'outcome': outcome, 'equations': worked}}, 'verdict': verdict})

# Calendar-year totals join their member counts to the reported carrier-month count.
period_fields = ('carrier_months', 'rows', 'dot_late', 'late_arrivals')
tables.append(table('period', [number(n, 'carrier_months' if n == 'carrier_months' else 'flights', True) for n in period_fields]))
record_fields = {'dotrows': ('scheduled', 'on_time', 'cancelled', 'diverted'), 'cms_counts': ('rows',), 'cms_late': ('late_arrivals',)}
refs = ['period.' + n for n in period_fields] + [rec + '.' + n for rec, fields in record_fields.items() for n in fields]
uses = {ref: {'radius': {'constant': '0'}, 'exact_because': 'The manual states totals are exact.'} for ref in refs}
eqs = [
    {'left': [{'field': 'period.carrier_months'}], 'is': '=', 'right': [{'count': 'dotrows'}]},
    {'left': [{'sum': 'dotrows.scheduled'}], 'is': '=', 'right': [{'sum': 'dotrows.' + n} for n in ('on_time', 'cancelled', 'diverted')] + [{'field': 'period.dot_late'}]},
    {'left': [{'field': 'period.rows'}], 'is': '=', 'right': [{'sum': 'cms_counts.rows'}]},
    {'left': [{'field': 'period.late_arrivals'}], 'is': '=', 'right': [{'sum': 'cms_late.late_arrivals'}]},
]
reading = {'id': 'as-claimed', 'description': 'The cited yearly totals hold.', 'unknowns': {}, 'uses': uses, 'equations': eqs}
claims.append({'id': 'period', 'description': 'The cited yearly totals hold.', 'population_id': 'years', 'check': 'linear',
               'expect': {'dotrows': {'unstated': 'The number of rows is not stated in advance.'}, 'cms_counts': {'count_field': 'period.carrier_months'}, 'cms_late': {'count_field': 'period.carrier_months'}}, 'readings': [reading]})
cite = [{'document': 'manual', 'place': 'section 21'}]
rests_on['period'] = {'as-claimed': {'reading': cite, 'equations': [cite for _ in eqs], 'unknowns': {}}}
variants = [('fits', None), ('contradicts', None)] + [('missing-reported-' + n, n) for n in period_fields]
for rec, fields in record_fields.items():
    variants += [(prefix + '-' + rec, (rec, None)) for prefix in ('no-record', 'missing-key')]
    if rec != 'dotrows': variants += [('wrong-count-' + rec, (rec, None))]
    variants += [(prefix + '-' + rec + '-' + n, (rec, n)) for prefix in ('missing-record', 'part-missing') for n in fields]
members = [f'audit/2025/2025-{month:02d}/{carrier}' for month in range(1, 13) for carrier in ('9E', 'AA', 'AS', 'B6', 'DL', 'F9', 'G4', 'HA', 'MQ', 'NK', 'OH', 'OO', 'UA', 'WN', 'YX')]
for variant, changed in variants:
    report = {name: ('180' if name == 'carrier_months' else '0') for name in period_fields}
    rows = {'period': [report]}
    for rec in record_fields:
        spec = next(t for t in tables if t['id'] == rec)
        rows[rec] = []
        for member in members:
            row = {f['id']: ('0' if f['kind'] == 'number' else member) for f in spec['fields']}
            if rec == 'dotrows': row['carrier'] = member.rsplit('/', 1)[-1]; row['month'] = member.split('/')[2]
            rows[rec].append(row)
    if variant == 'contradicts': report['dot_late'] = '1'
    elif variant.startswith('missing-reported-'): report[changed] = ''
    elif variant.startswith('no-record-'): rows[changed[0]] = []
    elif variant.startswith('missing-key-'): rows[changed[0]][0]['unit'] = ''
    elif variant.startswith('wrong-count-'): rows[changed[0]].pop()
    elif variant.startswith('missing-record-'):
        for row in rows[changed[0]]: row[changed[1]] = ''
    elif variant.startswith('part-missing-'): rows[changed[0]][0][changed[1]] = ''
    outcome = 'unknown' if variant not in ('fits', 'contradicts') else 'contradicts' if variant == 'contradicts' else 'fits'
    verdict = 'UNAVAILABLE' if variant.startswith(('missing-reported-', 'missing-record-', 'no-record-')) else 'UNKNOWN' if outcome == 'unknown' else 'UNSAT' if outcome == 'contradicts' else 'SAT'
    def side(n): return {'value': str(n), 'low': str(n), 'high': str(n)}
    worked = [] if outcome == 'unknown' else [{'left': side(180), 'right': side(180)}, {'left': side(0), 'right': side(report['dot_late'])}, {'left': side(0), 'right': side(0)}, {'left': side(0), 'right': side(0)}]
    case_id = 'period-' + variant; filename = case_id + '.csv'; path = HERE / filename
    with path.open('w', encoding='utf-8', newline='') as f:
        writer = csv.writer(f, lineterminator='\n'); writer.writerow(['unit_ref', 'table', 'row', 'field', 'value'])
        for table_name, table_rows in rows.items():
            for index, row in enumerate(table_rows):
                for field, cell in row.items(): writer.writerow(['audit/2025', table_name, str(index), field, cell])
    cases.append({'id': case_id, 'claim': 'period', 'unit_ref': 'audit/2025', 'files': [{'name': filename, 'sha256': hashlib.sha256(path.read_bytes()).hexdigest(), 'origin': 'invented'}],
                  'rows': rows, 'readings': {'as-claimed': {'outcome': outcome, 'equations': worked}}, 'verdict': verdict})

# Excluded-share counts the two disjoint signed tails of the claimed gap.
tables.append(table('share', [number('excluded_rows', 'carrier_months', True), number('excluded_pct', 'percentage points')]))
tables.append({'id': 'study_implied', 'role': 'record', 'description': 'Claimed carrier-month gaps.', 'key': ['unit'], 'row_unit': 'carrier_months', 'fields': [text('unit'), number('gap', 'flights', True)]})
refs = ('share.excluded_rows', 'share.excluded_pct', 'study_implied.gap')
uses = {ref: ({'radius': {'printed': 2}} if ref == 'share.excluded_pct' else {'radius': {'constant': '0'}, 'exact_because': 'The manual states these figures are exact.'}) for ref in refs}
eqs = [
    {'left': [{'field': 'share.excluded_pct', 'times': [{'count': 'dotrows'}, {'constant': '1/100', 'unit': '1/percentage points'}]}], 'is': '=', 'right': [{'field': 'share.excluded_rows'}]},
    {'left': [{'field': 'share.excluded_rows'}], 'is': '=', 'right': [{'count': 'study_implied', 'where': [{'field': 'study_implied.gap', 'at_least': '10'}]}, {'count': 'study_implied', 'where': [{'field': 'study_implied.gap', 'at_most': '-10'}]}]},
]
reading = {'id': 'as-claimed', 'description': 'The cited excluded count and rounded share hold.', 'unknowns': {}, 'uses': uses, 'equations': eqs}
claims.append({'id': 'excluded-share', 'description': 'The cited excluded count and rounded share hold.', 'population_id': 'study', 'check': 'linear', 'expect': {'dotrows': {'count': 503}, 'study_implied': {'count': 503}}, 'readings': [reading]})
cite = [{'document': 'manual', 'place': 'section 23'}, {'document': 'manual', 'place': 'section 26'}]
rests_on['excluded-share'] = {'as-claimed': {'reading': cite, 'equations': [cite, cite], 'unknowns': {}}}
variants = ['fits', 'near', 'missing-reported-rows', 'missing-reported-pct', 'missing-gap', 'part-missing-gap']
for rec in ('dotrows', 'study_implied'):
    variants += [prefix + '-' + rec for prefix in ('no-record', 'missing-key', 'wrong-count')]
members = [f'audit/{year}/{year}-{month:02d}/{carrier}' for year, month in [(2023, 11), (2023, 12)] + [(y, m) for y in (2024, 2025) for m in range(1, 13)] + [(2026, m) for m in range(1, 11)] for carrier in ('9E', 'AA', 'AS', 'B6', 'DL', 'F9', 'G4', 'HA', 'MQ', 'NK', 'OH', 'OO', 'UA', 'WN', 'YX')][:503]
for variant in variants:
    near = variant == 'near'
    share = {'excluded_rows': '1' if near else '2', 'excluded_pct': '0.19' if near else '0.40'}
    rows = {'share': [share], 'dotrows': [], 'study_implied': []}
    spec = next(t for t in tables if t['id'] == 'dotrows')
    for i, member in enumerate(members):
        dotrow = {f['id']: ('0' if f['kind'] == 'number' else member) for f in spec['fields']}
        dotrow['carrier'] = member.rsplit('/', 1)[-1]; dotrow['month'] = member.split('/')[2]
        rows['dotrows'].append(dotrow)
        rows['study_implied'].append({'unit': member, 'gap': '10' if i == 0 else '-10' if i == 1 and not near else '0'})
    if variant == 'missing-reported-rows': share['excluded_rows'] = ''
    elif variant == 'missing-reported-pct': share['excluded_pct'] = ''
    elif variant == 'missing-gap':
        for row in rows['study_implied']: row['gap'] = ''
    elif variant == 'part-missing-gap': rows['study_implied'][0]['gap'] = ''
    elif variant.startswith('no-record-'): rows[variant[len('no-record-'):]] = []
    elif variant.startswith('missing-key-'): rows[variant[len('missing-key-'):]][0]['unit'] = ''
    elif variant.startswith('wrong-count-'): rows[variant[len('wrong-count-'):]].pop()
    outcome = 'fits' if variant == 'fits' else 'contradicts' if near else 'unknown'
    verdict = 'SAT' if outcome == 'fits' else 'UNSAT' if near else 'UNAVAILABLE' if variant.startswith(('missing-reported-', 'no-record-')) else 'UNKNOWN'
    if outcome == 'unknown': worked = []
    else:
        val = Fraction(share['excluded_pct']) * 503 / 100
        move = Fraction('0.005') * 503 / 100
        target = Fraction(share['excluded_rows'])
        worked = [{'left': {'value': str(val), 'low': str(val - move), 'high': str(val + move)}, 'right': {'value': str(target), 'low': str(target), 'high': str(target)}},
                  {'left': {'value': str(target), 'low': str(target), 'high': str(target)}, 'right': {'value': str(target), 'low': str(target), 'high': str(target)}}]
        assert (abs(val - target) > move) == near
        if near: assert abs(val - target) <= 2 * move
    case_id = 'excluded-share-' + variant; filename = case_id + '.csv'; path = HERE / filename
    with path.open('w', encoding='utf-8', newline='') as f:
        writer = csv.writer(f, lineterminator='\n'); writer.writerow(['unit_ref', 'table', 'row', 'field', 'value'])
        for table_name, table_rows in rows.items():
            for index, row in enumerate(table_rows):
                for field, cell in row.items(): writer.writerow(['audit', table_name, str(index), field, cell])
    cases.append({'id': case_id, 'claim': 'excluded-share', 'unit_ref': 'audit', 'files': [{'name': filename, 'sha256': hashlib.sha256(path.read_bytes()).hexdigest(), 'origin': 'invented'}],
                  'rows': rows, 'readings': {'as-claimed': {'outcome': outcome, 'equations': worked}}, 'verdict': verdict})

# Southwest gap sums the selected carrier-month rows, using both named selectors.
tables.append(table('wn_gaps', [number('gap_sum', 'flights', True)]))
all_carriers = ('9E', 'AA', 'AS', 'B6', 'DL', 'F9', 'G4', 'HA', 'MQ', 'NK', 'OH', 'OO', 'UA', 'WN', 'YX')
all_months = [f'{year}-{month:02d}' for year, month in [(2023, 11), (2023, 12)] + [(y, m) for y in (2024, 2025) for m in range(1, 13)] + [(2026, m) for m in range(1, 11)]]
window = [f'2026-{month:02d}' for month in range(3, 11)]
where = [{'field': 'dotrows.carrier', 'keep': ['WN'], 'drop': [x for x in all_carriers if x != 'WN']},
         {'field': 'dotrows.month', 'keep': window, 'drop': [x for x in all_months if x not in window]}]
nums = ('scheduled', 'on_time', 'cancelled', 'diverted') + tuple(CAUSES)
refs = ['wn_gaps.gap_sum'] + ['dotrows.' + n for n in nums]
uses = {ref: {'radius': {'constant': '0'}, 'exact_because': 'The manual states totals are exact.'} for ref in refs}
eqs = [{'left': [{'sum': 'dotrows.scheduled', 'where': where}], 'is': '=', 'right': [{'sum': 'dotrows.' + n, 'where': where} for n in nums[1:]] + [{'field': 'wn_gaps.gap_sum'}]}]
reading = {'id': 'as-claimed', 'description': 'The cited selected carrier-month gap sum holds.', 'unknowns': {}, 'uses': uses, 'equations': eqs}
claims.append({'id': 'southwest-gap-sum', 'description': 'The cited selected carrier-month gap sum holds.', 'population_id': 'study', 'check': 'linear', 'expect': {'dotrows': {'count': 503}}, 'readings': [reading]})
cite = [{'document': 'manual', 'place': 'section 23'}]
rests_on['southwest-gap-sum'] = {'as-claimed': {'reading': cite, 'equations': [cite], 'unknowns': {}}}
variants = ['fits', 'contradicts', 'missing-reported', 'no-record', 'missing-key', 'wrong-count', 'missing-carrier', 'unlisted-carrier', 'missing-month', 'unlisted-month', 'missing-carrier-filtered-out', 'missing-month-filtered-out']
variants += [prefix + '-' + n for prefix in ('missing-record', 'selected-missing', 'fresh-all-missing', 'fresh-selected-missing', 'excluded-missing', 'part-missing') for n in nums]
universe = [f'audit/{year}/{year}-{month:02d}/{carrier}' for year, month in [(2023, 11), (2023, 12)] + [(y, m) for y in (2024, 2025) for m in range(1, 13)] + [(2026, m) for m in range(1, 11)] for carrier in all_carriers]
required = [member for member in universe if member.endswith('/WN') or '/2026-03/' in member]
members = required + [member for member in universe if member not in set(required)][:503 - len(required)]
for variant in variants:
    report = {'gap_sum': '1' if variant == 'contradicts' else '0'}
    if variant == 'missing-reported': report['gap_sum'] = ''
    spec = next(t for t in tables if t['id'] == 'dotrows')
    records = []
    for member in members:
        row = {f['id']: ('0' if f['kind'] == 'number' else member) for f in spec['fields']}
        row['carrier'] = member.rsplit('/', 1)[-1]; row['month'] = member.split('/')[2]
        records.append(row)
    selected = [r for r in records if r['carrier'] == 'WN' and r['month'] in window]
    assert len(selected) > 1
    if variant == 'no-record': records = []
    elif variant == 'wrong-count': records.pop()
    elif variant == 'missing-key': records[0]['unit'] = ''
    elif variant == 'missing-carrier': selected[0]['carrier'] = ''
    elif variant == 'unlisted-carrier': selected[0]['carrier'] = 'ZZ'
    elif variant == 'missing-month': selected[0]['month'] = ''
    elif variant == 'unlisted-month': selected[0]['month'] = '2020-01'
    elif variant == 'missing-carrier-filtered-out': records[0]['carrier'] = ''
    elif variant == 'missing-month-filtered-out': next(row for row in records if row['carrier'] != 'WN')['month'] = ''
    elif variant.startswith('missing-record-'):
        for row in records: row[variant[len('missing-record-'):]] = ''
    elif variant.startswith('selected-missing-'):
        for row in selected: row[variant[len('selected-missing-'):]] = ''
    elif variant.startswith('fresh-all-missing-'):
        field = variant[len('fresh-all-missing-'):]
        for row in records: row[field] = ''
        records[0]['carrier_delay_pct'] = '1'
    elif variant.startswith('fresh-selected-missing-'):
        field = variant[len('fresh-selected-missing-'):]
        for row in selected: row[field] = ''
        next(row for row in records if row['carrier'] != 'WN')[field] = '1'
        records[0]['carrier_delay_pct'] = '1'
    elif variant.startswith('excluded-missing-'):
        excluded = next(row for row in records if row['carrier'] != 'WN')
        excluded[variant[len('excluded-missing-'):]] = ''
    elif variant.startswith('part-missing-'): selected[0][variant[len('part-missing-'):]] = ''
    rows = {'wn_gaps': [report], 'dotrows': records}
    outcome = 'fits' if variant in ('fits', 'missing-carrier-filtered-out', 'missing-month-filtered-out') or variant.startswith('excluded-missing-') else 'contradicts' if variant == 'contradicts' else 'unknown'
    verdict = 'SAT' if outcome == 'fits' else 'UNSAT' if outcome == 'contradicts' else 'UNAVAILABLE' if variant in ('missing-reported', 'no-record') or variant.startswith(('missing-record-', 'fresh-all-missing-')) else 'UNKNOWN'
    worked = [] if outcome == 'unknown' else [{'left': {'value': '0', 'low': '0', 'high': '0'}, 'right': {'value': report['gap_sum'], 'low': report['gap_sum'], 'high': report['gap_sum']}}]
    case_id = 'southwest-gap-sum-' + variant; filename = case_id + '.csv'; path = HERE / filename
    with path.open('w', encoding='utf-8', newline='') as f:
        writer = csv.writer(f, lineterminator='\n'); writer.writerow(['unit_ref', 'table', 'row', 'field', 'value'])
        for table_name, table_rows in rows.items():
            for index, row in enumerate(table_rows):
                for field, cell in row.items(): writer.writerow(['audit', table_name, str(index), field, cell])
    cases.append({'id': case_id, 'claim': 'southwest-gap-sum', 'unit_ref': 'audit', 'files': [{'name': filename, 'sha256': hashlib.sha256(path.read_bytes()).hexdigest(), 'origin': 'invented'}],
                  'rows': rows, 'readings': {'as-claimed': {'outcome': outcome, 'equations': worked}}, 'verdict': verdict})

# Carrier-day consistency checks over invented flight records.
flight_fields = [('row', 'text', None, False), ('cancelled', 'number', 'indicator', False), ('diverted', 'number', 'indicator', False),
                 ('arr_delay', 'number', 'minutes', False), ('arr_del15', 'number', 'indicator', False)] + [(n, 'number', 'minutes', False) for n in ('carrierdelay', 'weatherdelay', 'nasdelay', 'securitydelay', 'lateaircraftdelay')] + [('div_airport_landings', 'number', 'landings', True), ('unattributed_minutes', 'number', 'minutes', False), ('ambiguous', 'number', 'indicator', True)]
tables.append({'id': 'flight', 'role': 'record', 'description': 'One BTS record per flight.', 'key': ['row'], 'row_unit': 'flights',
               'fields': [text(n) if kind == 'text' else number(n, u, whole) for n, kind, u, whole in flight_fields]})
for name, fields in [
    ('day_counts', ('rows', 'ambiguous_outcome', 'cancelled', 'diverted')),
    ('day_late', ('late_arrivals', 'late_code_9')),
    ('day_late_causes', ('late_missing_any_cause', 'late_cause_conserving')),
    ('day_zero', ('late_five_zero', 'late_five_zero_code_9', 'five_zero_arrival_delay_minutes')),
]:
    tables.append(table(name, [text('unit')] + [number(n, 'minutes' if n == 'five_zero_arrival_delay_minutes' else 'flights', n != 'five_zero_arrival_delay_minutes') for n in fields]))
causes = ('carrierdelay', 'weatherdelay', 'nasdelay', 'securitydelay', 'lateaircraftdelay')
def present(name): return {'field': 'flight.' + name, 'present': True}
def bounds(name, low=None, high=None):
    result = {'field': 'flight.' + name}
    if low is not None: result['at_least'] = str(low)
    if high is not None: result['at_most'] = str(high)
    return result
def eqfilter(name, value): return [present(name), bounds(name, value, value)]
late = eqfilter('cancelled', 0) + eqfilter('diverted', 0) + [present('arr_delay'), bounds('arr_delay', 15)] + eqfilter('arr_del15', 1)
all_causes_present = [present(n) for n in causes]
all_causes_nonnegative = all_causes_present + [bounds(n, 0) for n in causes]
all_causes_zero = all_causes_present + [bounds(n, 0, 0) for n in causes]
land9 = eqfilter('div_airport_landings', 9)
def cnt(filters=None):
    result = {'count': 'flight'}
    if filters is not None: result['where'] = filters
    return result
def equality(lhs, rhs): return {'left': lhs, 'is': '=', 'right': rhs}
day_specs = [
    ('day-counts', 'day_counts', ('rows', 'ambiguous_outcome', 'cancelled', 'diverted'), [
        equality([{'field': 'day_counts.rows'}], [cnt()]),
        equality([{'field': 'day_counts.ambiguous_outcome'}], [cnt(eqfilter('ambiguous', 1))]),
        equality([{'field': 'day_counts.cancelled'}], [cnt(eqfilter('cancelled', 1) + eqfilter('diverted', 0))]),
        equality([{'field': 'day_counts.diverted'}], [cnt(eqfilter('cancelled', 0) + eqfilter('diverted', 1))])]),
    ('day-late', 'day_late', ('late_arrivals', 'late_code_9'), [
        equality([{'field': 'day_late.late_arrivals'}], [cnt(late)]),
        equality([{'field': 'day_late.late_code_9'}], [cnt(late + land9)])]),
    ('day-late-causes', 'day_late_causes', ('late_missing_any_cause', 'late_cause_conserving'), [
        equality([{'field': 'day_late_causes.late_missing_any_cause'}, cnt(late + all_causes_present)], [cnt(late)]),
        equality([{'field': 'day_late_causes.late_cause_conserving'}], [cnt(late + all_causes_nonnegative + eqfilter('unattributed_minutes', 0))])]),
    ('day-zero', 'day_zero', ('late_five_zero', 'late_five_zero_code_9', 'five_zero_arrival_delay_minutes'), [
        equality([{'field': 'day_zero.late_five_zero'}], [cnt(late + all_causes_zero)]),
        equality([{'field': 'day_zero.late_five_zero_code_9'}], [cnt(late + all_causes_zero + land9)]),
        equality([{'field': 'day_zero.five_zero_arrival_delay_minutes'}], [{'sum': 'flight.unattributed_minutes'}])]),
]
def calc_ambiguous(row):
    c, d, a, f = (row[n] for n in ('cancelled', 'diverted', 'arr_delay', 'arr_del15'))
    if c == '' or d == '' or c not in ('0', '1') or d not in ('0', '1') or (c == d == '1'): return '1'
    if c == d == '0' and (a == '' or f == '' or f not in ('0', '1') or ((Fraction(a) >= 15) != (f == '1'))): return '1'
    return '0'
def is_late(row):
    return row['cancelled'] == row['diverted'] == '0' and row['arr_delay'] != '' and Fraction(row['arr_delay']) >= 15 and row['arr_del15'] == '1'
def update_derived(row):
    row['ambiguous'] = calc_ambiguous(row)
    complete = is_late(row) and all(row[n] != '' and Fraction(row[n]) >= 0 for n in causes)
    value = Fraction(row['arr_delay']) - sum(Fraction(row[n]) for n in causes) if complete else Fraction(0)
    assert value.denominator == 1  # These invented values use integer minutes.
    row['unattributed_minutes'] = str(value.numerator) + '.00'

def invented_flights():
    def make(i, c, d, a, flag, cause_values, land):
        row = {'row': str(i), 'cancelled': c, 'diverted': d, 'arr_delay': a, 'arr_del15': flag,
               **dict(zip(causes, cause_values)), 'div_airport_landings': land, 'unattributed_minutes': '0.00', 'ambiguous': '0'}
        update_derived(row)
        return row
    z = ['0'] * 5; blank = [''] * 5
    rows = [make(0, '0', '0', '20', '1', z, '9'), make(1, '0', '0', '20', '1', ['20', '0', '0', '0', '0'], '0'),
            make(2, '0', '0', '0', '0', blank, ''), make(3, '1', '0', '', '', blank, ''),
            make(4, '', '1', '', '', blank, ''), make(5, '0', '1', '', '', blank, ''),
            make(6, '0', '0', '20', '1', ['', '0', '0', '0', '0'], ''), make(7, '0', '0', '20', '1', ['-1', '0', '0', '0', '0'], '0')]
    for index in range(len(causes)):
        for cause_value in ('-1', '20'):
            values = ['0'] * len(causes)
            values[index] = cause_value
            rows.append(make(len(rows), '0', '0', '20', '1', values, '9'))
    for c, d, arrival, flag, landing in [('1', '0', '20', '1', '9'), ('0', '1', '20', '1', '9'),
                                          ('0', '0', '14', '1', '9'), ('0', '0', '20', '0', '9'),
                                          ('0', '0', '20', '1', '0')]:
        rows.append(make(len(rows), c, d, arrival, flag, ['0'] * len(causes), landing))
    return rows
def reported_day(rows, claim_id, unit):
    live = [r for r in rows if is_late(r)]
    five = [r for r in live if all(r[n] == '0' for n in causes)]
    if claim_id == 'day-counts':
        return {'unit': unit, 'rows': str(len(rows)), 'ambiguous_outcome': str(sum(r['ambiguous'] == '1' for r in rows)),
                'cancelled': str(sum(r['cancelled'] == '1' and r['diverted'] == '0' for r in rows)), 'diverted': str(sum(r['cancelled'] == '0' and r['diverted'] == '1' for r in rows))}
    if claim_id == 'day-late': return {'unit': unit, 'late_arrivals': str(len(live)), 'late_code_9': str(sum(r['div_airport_landings'] == '9' for r in live))}
    if claim_id == 'day-late-causes':
        return {'unit': unit, 'late_missing_any_cause': str(sum(any(r[n] == '' for n in causes) for r in live)),
                'late_cause_conserving': str(sum(all(r[n] != '' and Fraction(r[n]) >= 0 for n in causes) and r['unattributed_minutes'] != '' and Fraction(r['unattributed_minutes']) == 0 for r in live))}
    total = sum(Fraction(r['unattributed_minutes']) for r in rows if r['unattributed_minutes'] != '')
    return {'unit': unit, 'late_five_zero': str(len(five)), 'late_five_zero_code_9': str(sum(r['div_airport_landings'] == '9' for r in five)), 'five_zero_arrival_delay_minutes': str(total)}
def filter_matches(row, filters):
    for flt in filters:
        name = flt['field'].split('.')[1]
        if 'present' in flt and row[name] == '': return False
    for flt in filters:
        if 'at_least' not in flt and 'at_most' not in flt: continue
        name = flt['field'].split('.')[1]
        if row[name] == '': raise ValueError('missing filter')
        value = Fraction(row[name])
        if 'at_least' in flt and value < Fraction(flt['at_least']): return False
        if 'at_most' in flt and value > Fraction(flt['at_most']): return False
    return True
def day_term(term, report, rows):
    if 'field' in term: return Fraction(report[term['field'].split('.')[1]])
    if 'count' in term: return Fraction(sum(filter_matches(row, term.get('where', [])) for row in rows))
    result = sum(Fraction(row[term['sum'].split('.')[1]]) for row in rows)
    for factor in term.get('times', []):
        result *= Fraction(factor['constant'])
    return result
for claim_id, reported, names, eqs in day_specs:
    numeric_flight = sorted({flt['field'] for eqn in eqs for side in ('left', 'right') for term in eqn[side] for flt in term.get('where', []) if 'present' not in flt} | {term['sum'] for eqn in eqs for side in ('left', 'right') for term in eqn[side] if 'sum' in term})
    refs = [reported + '.' + n for n in names] + numeric_flight
    uses = {ref: {'radius': {'constant': '0'}, 'exact_because': 'The manual states the counted and claimed values are exact.'} for ref in refs}
    reading = {'id': 'as-claimed', 'description': 'The claimed counts follow the stated flight definitions.', 'unknowns': {}, 'uses': uses, 'equations': eqs}
    claims.append({'id': claim_id, 'description': 'The carrier-day consistency figures hold.', 'population_id': 'carrier-days', 'check': 'linear', 'expect': {'flight': {'unstated': 'The claimed row count is itself tested.'}}, 'readings': [reading]})
    cite = [{'document': 'manual', 'place': 'sections 11 to 13'}]
    rests_on[claim_id] = {'as-claimed': {'reading': cite, 'equations': [cite for _ in eqs], 'unknowns': {}}}
    variants = [('fits', None), ('contradicts', None), ('no-record', None), ('missing-key', None)] + [('missing-reported-' + n, n) for n in names] + [('missing-flight-' + ref.split('.')[1], ref.split('.')[1]) for ref in numeric_flight]
    if claim_id == 'day-zero': variants += [('all-missing-unattributed', 'unattributed_minutes')]
    if claim_id == 'day-counts': variants += [('all-missing-ambiguous', 'ambiguous'), ('anomalous-two', '2'), ('anomalous-negative', '-1')]
    unit = 'audit/2025/2025-11/B6/2025-11-01'
    for variant, changed in variants:
        records = invented_flights()
        if variant == 'no-record': records = []
        elif variant == 'missing-key': records[0]['row'] = ''
        elif variant.startswith('missing-flight-'):
            records[0][changed] = ''
            if changed not in ('ambiguous', 'unattributed_minutes'): update_derived(records[0])
        elif variant.startswith('all-missing-'):
            for row in records: row[changed] = ''
        elif variant.startswith('anomalous-'):
            records[0]['ambiguous'] = changed
        report = reported_day(records, claim_id, unit)
        if variant == 'contradicts': report[names[0]] = str(int(report[names[0]]) + 1)
        elif variant.startswith('missing-reported-'): report[changed] = ''
        rows = {reported: [report], 'flight': records}
        if variant == 'no-record' or variant.startswith('missing-reported-') or variant == 'all-missing-unattributed': outcome, verdict = 'unknown', 'UNAVAILABLE'
        elif variant == 'missing-key' or (claim_id == 'day-zero' and variant == 'missing-flight-unattributed_minutes'): outcome, verdict = 'unknown', 'UNKNOWN'
        else: outcome, verdict = ('contradicts', 'UNSAT') if variant == 'contradicts' else ('fits', 'SAT')
        if outcome == 'unknown': worked = []
        else:
            worked = []
            for eqn in eqs:
                left = sum(day_term(t, report, records) for t in eqn['left'])
                right = sum(day_term(t, report, records) for t in eqn['right'])
                worked.append({'left': {'value': str(left), 'low': str(left), 'high': str(left)}, 'right': {'value': str(right), 'low': str(right), 'high': str(right)}})
            assert any(item['left']['value'] != item['right']['value'] for item in worked) == (outcome == 'contradicts')
        case_id = claim_id + '-' + variant; filename = case_id + '.csv'; path = HERE / filename
        with path.open('w', encoding='utf-8', newline='') as f:
            writer = csv.writer(f, lineterminator='\n'); writer.writerow(['unit_ref', 'table', 'row', 'field', 'value'])
            for table_name, table_rows in rows.items():
                for index, row in enumerate(table_rows):
                    for field, cell in row.items(): writer.writerow([unit, table_name, str(index), field, cell])
        cases.append({'id': case_id, 'claim': claim_id, 'unit_ref': unit, 'files': [{'name': filename, 'sha256': hashlib.sha256(path.read_bytes()).hexdigest(), 'origin': 'invented'}],
                      'rows': rows, 'readings': {'as-claimed': {'outcome': outcome, 'equations': worked}}, 'verdict': verdict})

# Carrier-month totals and selector-dependent subsets.
for record_name, source, tested_by in [('days_late', 'day_late', 'day-late'), ('days_late_causes', 'day_late_causes', 'day-late-causes'), ('days_zero', 'day_zero', 'day-zero')]:
    source_table = next(t for t in tables if t['id'] == source)
    tables.append({'id': record_name, 'role': 'record', 'description': 'Claimed carrier-day rows.', 'key': ['unit'], 'row_unit': 'carrier_days', 'tested_by': tested_by, 'fields': source_table['fields']})
all_carriers = ('9E', 'AA', 'AS', 'B6', 'DL', 'F9', 'G4', 'HA', 'MQ', 'NK', 'OH', 'OO', 'UA', 'WN', 'YX')
all_months = [f'{year}-{month:02d}' for year, month in [(2023, 11), (2023, 12)] + [(y, m) for y in (2024, 2025) for m in range(1, 13)] + [(2026, m) for m in range(1, 11)]]
window = [f'2026-{month:02d}' for month in range(3, 11)]
def selector(carriers, months):
    return [{'field': 'dotrows.carrier', 'keep': list(carriers), 'drop': [x for x in all_carriers if x not in carriers]},
            {'field': 'dotrows.month', 'keep': list(months), 'drop': [x for x in all_months if x not in months]}]
def selected_sum(source, field, carriers, months):
    return {'sum': source + '.' + field, 'times': [{'count': 'dotrows', 'where': selector(carriers, months)}, {'constant': '1', 'unit': '1/carrier_months'}]}
month_specs = [
    ('cm-late', 'cm_late', {'days_late': ('late_arrivals', 'late_code_9'), 'days_late_causes': ('late_missing_any_cause', 'late_cause_conserving')}, [
        ('wn_window_late', 'days_late', 'late_arrivals', ('WN',), window),
        ('other_window_late', 'days_late', 'late_arrivals', tuple(c for c in all_carriers if c != 'WN'), window),
        ('f9_missing', 'days_late_causes', 'late_missing_any_cause', ('F9',), all_months),
        ('oo_code9', 'days_late', 'late_code_9', ('OO',), all_months)]),
    ('cm-zero', 'cm_zero', {'days_zero': ('late_five_zero', 'late_five_zero_code_9', 'five_zero_arrival_delay_minutes')}, [
        ('wn_window_zero', 'days_zero', 'late_five_zero', ('WN',), window),
        ('other_window_zero', 'days_zero', 'late_five_zero', tuple(c for c in all_carriers if c != 'WN'), window),
        ('sep_oct_2025_zero', 'days_zero', 'late_five_zero', all_carriers, ('2025-09', '2025-10')),
        ('wn_zero', 'days_zero', 'late_five_zero', ('WN',), all_months),
        ('oo_zero_code9', 'days_zero', 'late_five_zero_code_9', ('OO',), all_months)])]
for claim_id, reported, member_fields, subsets_spec in month_specs:
    fields = [n for group in member_fields.values() for n in group] + [item[0] for item in subsets_spec]
    eqs = [{'left': [{'field': reported + '.' + n}], 'is': '=', 'right': [{'sum': rec + '.' + n}]} for rec, names in member_fields.items() for n in names]
    eqs += [{'left': [{'field': reported + '.' + target}], 'is': '=', 'right': [selected_sum(rec, field, carriers, months)]} for target, rec, field, carriers, months in subsets_spec]
    refs = [reported + '.' + n for n in fields] + [rec + '.' + n for rec, names in member_fields.items() for n in names]
    uses = {ref: {'radius': {'constant': '0'}, 'exact_because': 'The manual states totals are exact.'} for ref in refs}
    reading = {'id': 'as-claimed', 'description': 'Each month total and selected subset follows the claimed carrier-day values.', 'unknowns': {}, 'uses': uses, 'equations': eqs}
    expect = {rec: {'unstated': 'A day with no flight has no row, so the number is not stated.'} for rec in member_fields} | {'dotrows': {'count': 1}}
    claims.append({'id': claim_id, 'description': 'The cited carrier-month totals hold.', 'population_id': 'carrier-months', 'check': 'linear', 'expect': expect, 'readings': [reading]})
    cite = [{'document': 'manual', 'place': 'section 14'}]
    rests_on[claim_id] = {'as-claimed': {'reading': cite, 'equations': [cite for _ in eqs], 'unknowns': {}}}
    variants = [('fits', None), ('contradicts', None), ('missing-carrier', None), ('unlisted-carrier', None), ('missing-month', None), ('unlisted-month', None), ('wrong-count-dotrows', None)]
    variants += [('carrier-' + carrier.lower(), ('2026-03', carrier)) for carrier in all_carriers]
    variants += [('month-' + month, (month, 'WN')) for month in all_months]
    variants += [('missing-reported-' + n, n) for n in fields]
    for rec, names in member_fields.items():
        variants += [('no-record-' + rec, (rec, None)), ('missing-key-' + rec, (rec, None))]
        variants += [(prefix + '-' + rec + '-' + n, (rec, n)) for prefix in ('missing-record', 'part-missing') for n in names]
    variants += [('no-record-dotrows', ('dotrows', None)), ('missing-key-dotrows', ('dotrows', None))]
    for variant, changed in variants:
        month, carrier = changed if variant.startswith(('carrier-', 'month-')) else ('2026-03', 'WN')
        year = month[:4]; unit = f'audit/{year}/{month}/{carrier}'
        rows = {}
        for rec, names in member_fields.items():
            spec = next(t for t in tables if t['id'] == rec)
            rows[rec] = []
            for i, day in enumerate((1, 2)):
                member = unit + '/' + month + '-' + str(day).zfill(2)
                row = {f['id']: ('0' if f['kind'] == 'number' else member) for f in spec['fields']}
                values = ({'late_arrivals': ('2', '1'), 'late_code_9': ('1', '0'), 'late_missing_any_cause': ('1', '0'), 'late_cause_conserving': ('1', '1'),
                           'late_five_zero': ('1', '1'), 'late_five_zero_code_9': ('1', '0'), 'five_zero_arrival_delay_minutes': ('20', '15')})
                for name in names: row[name] = values[name][i]
                rows[rec].append(row)
        dot_spec = next(t for t in tables if t['id'] == 'dotrows')
        dot = {f['id']: ('0' if f['kind'] == 'number' else unit) for f in dot_spec['fields']}
        dot['carrier'] = carrier; dot['month'] = month
        rows['dotrows'] = [dot]
        report = {'unit': unit}
        for rec, names in member_fields.items():
            for name in names: report[name] = str(sum(Fraction(row[name]) for row in rows[rec]))
        for target, rec, field, carriers, months in subsets_spec:
            report[target] = str(sum(Fraction(row[field]) for row in rows[rec]) if carrier in carriers and month in months else 0)
        rows[reported] = [report]
        if variant == 'contradicts': report[fields[0]] = str(Fraction(report[fields[0]]) + 1)
        elif variant == 'missing-carrier': dot['carrier'] = ''
        elif variant == 'unlisted-carrier': dot['carrier'] = 'ZZ'
        elif variant == 'missing-month': dot['month'] = ''
        elif variant == 'unlisted-month': dot['month'] = '2020-01'
        elif variant == 'wrong-count-dotrows':
            extra = dict(dot); extra['unit'] = f'audit/{year}/{month}/AA' if carrier != 'AA' else f'audit/{year}/{month}/WN'; rows['dotrows'].append(extra)
        elif variant.startswith('missing-reported-'): report[changed] = ''
        elif variant.startswith('no-record-'): rows[changed[0]] = []
        elif variant.startswith('missing-key-'): rows[changed[0]][0]['unit'] = ''
        elif variant.startswith('missing-record-'):
            for row in rows[changed[0]]: row[changed[1]] = ''
        elif variant.startswith('part-missing-'): rows[changed[0]][0][changed[1]] = ''
        invalid = variant not in ('fits', 'contradicts') and not variant.startswith(('carrier-', 'month-'))
        outcome = 'unknown' if invalid else 'contradicts' if variant == 'contradicts' else 'fits'
        verdict = 'UNAVAILABLE' if variant.startswith(('missing-reported-', 'missing-record-', 'no-record-')) else 'UNKNOWN' if invalid else 'UNSAT' if outcome == 'contradicts' else 'SAT'
        if outcome == 'unknown': worked = []
        else:
            def side(value): return {'value': str(value), 'low': str(value), 'high': str(value)}
            worked = []
            for rec, names in member_fields.items():
                for name in names: worked.append({'left': side(report[name]), 'right': side(sum(Fraction(row[name]) for row in rows[rec]))})
            for target, rec, field, carriers, months in subsets_spec:
                value = sum(Fraction(row[field]) for row in rows[rec]) if carrier in carriers and month in months else 0
                worked.append({'left': side(report[target]), 'right': side(value)})
            assert any(item['left']['value'] != item['right']['value'] for item in worked) == (outcome == 'contradicts')
        case_id = claim_id + '-' + variant; filename = case_id + '.csv'; path = HERE / filename
        with path.open('w', encoding='utf-8', newline='') as f:
            writer = csv.writer(f, lineterminator='\n'); writer.writerow(['unit_ref', 'table', 'row', 'field', 'value'])
            for table_name, table_rows in rows.items():
                for index, row in enumerate(table_rows):
                    for field, cell in row.items(): writer.writerow([unit, table_name, str(index), field, cell])
        cases.append({'id': case_id, 'claim': claim_id, 'unit_ref': unit, 'files': [{'name': filename, 'sha256': hashlib.sha256(path.read_bytes()).hexdigest(), 'origin': 'invented'}],
                      'rows': rows, 'readings': {'as-claimed': {'outcome': outcome, 'equations': worked}}, 'verdict': verdict})

# The authoring guide requires date metadata, which the arithmetic schema strips.
for declaration in tables + claims:
    declaration['undated_because'] = 'Rows have no date; the rules apply across the entire study window.'

example = {'schema': 'bettong.example/1', 'author': {'agent_id': AGENT, 'session_id': SESSION},
           'documents': {'manual': {'from': None, 'to': None}}, 'copies_confirmed': ['manual'],
           'rule': {'tables': tables, 'claims': claims}, 'rests_on': rests_on,
           'objections': [], 'cases': cases}
(HERE / 'example.json').write_text(json.dumps(example, indent=2, ensure_ascii=False) + '\n', encoding='utf-8')
print(f'UNVERIFIED DRAFT: {len(claims)} claims and {len(cases)} cases')
