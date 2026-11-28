"""Run the fixed HW-13 suite and retain all observed outcomes."""
import csv
import json
import platform
import subprocess
import sys
from datetime import datetime, timezone
from pathlib import Path
from statistics import mean, pstdev

from architect import run_case, trace_text

ROOT = Path(__file__).resolve().parent
REPAIR_TRACE = {
    'normal-42', 'blocked-42-budget-1', 'blocked-42-budget-400',
    'disconnected-42', 'isolated-start-42', 'unsupported-environment',
}


def write_json(path, value, indent=None):
    path.write_text(json.dumps(value, indent=indent, allow_nan=False) + '\n', encoding='utf-8')


def measure(config, expected):
    result = run_case(config['case'], config['seed'], config['steps'], config['grid_size'])
    initial, final = result['initial'] or {}, result['best'] or {}
    start, end = result['initial_score'], result['best_score']
    gain = end - start if start is not None else None
    attempted, accepted, evaluations = (result[key] for key in
                                         ('attempted_mutations', 'accepted', 'evaluations'))
    feasible = result.get('graph_feasibility', {}).get('possible')
    expectation = config['expectation']
    generation = expectation in {'generate', 'repair', 'budget'}
    status_match = [result['status'], result['reason']] == expected
    playable = final.get('playable')
    if expectation == 'budget':
        task_met = bool(playable)
        handling = status_match and feasible and not playable and attempted == config['steps']
    elif generation:
        initial_expected = expectation == 'generate'
        task_met = (status_match and playable and gain > 0
                    and initial.get('playable') == initial_expected
                    and final['navigable_rooms'] == len(final['reachable_nodes']) == 7)
        handling = None
    elif expectation == 'structural':
        handling = (status_match and feasible is False and final.get('graph_connected') is False
                    and not playable and attempted == accepted == 0 and evaluations == 1)
        task_met = handling
    else:
        handling = (status_match and attempted == accepted == evaluations == 0
                    and result['dungeon'] is None and not result['trace'])
        task_met = handling

    row = {
        **config, 'expected_status': expected[0], 'expected_reason': expected[1],
        'status': result['status'], 'reason': result['reason'],
        'task_met': bool(task_met), 'generation_goal': generation,
        'failure_handled_correctly': handling,
        'expectation_met': bool(handling if handling is not None else task_met),
        'initial_score': start, 'final_score': end, 'absolute_gain': gain,
        'percent_gain': 100 * gain / start if start else None,
        'initial_rooms': initial.get('navigable_rooms'), 'final_rooms': final.get('navigable_rooms'),
        'initial_graph': len(initial['reachable_nodes']) if initial else None,
        'final_graph': len(final['reachable_nodes']) if final else None,
        'playable': playable, 'graph_feasible': feasible,
        'attempted': attempted, 'accepted': accepted, 'evaluations': evaluations,
        'seconds': result['elapsed_seconds'],
        'first_playable_step': (0 if initial.get('playable') else
                                next((s['step'] for s in result['trace']
                                      if s['candidate_metrics']['playable']), None)),
    }
    write_json(ROOT / 'raw' / (config['id'] + '.json'), result)
    if config['id'] in REPAIR_TRACE:
        (ROOT / 'traces' / (config['id'] + '.txt')).write_text(trace_text(result), encoding='utf-8')
    return row


def aggregate(rows):
    def rate(values):
        return {'count': sum(values), 'denominator': len(values), 'rate': mean(values)}

    def statistics(field):
        values = [row[field] for row in rows if row[field] is not None]
        return {'denominator': len(values), 'mean': mean(values), 'population_stdev': pstdev(values),
                'min': min(values), 'max': max(values)}

    generation = [row for row in rows if row['generation_goal']]
    return {
        'generation_playable': rate([bool(row['playable']) for row in generation]),
        'generation_task_met': rate([row['task_met'] for row in generation]),
        'failure_handling': rate([row['failure_handled_correctly'] for row in rows
                                  if row['failure_handled_correctly'] is not None]),
        'all_task_goals': rate([row['task_met'] for row in rows]),
        'predeclared_expectations': rate([row['expectation_met'] for row in rows]),
        'statistics': {field: statistics(field) for field in (
            'initial_score', 'final_score', 'absolute_gain', 'percent_gain',
            'initial_rooms', 'final_rooms', 'initial_graph', 'final_graph',
            'attempted', 'accepted', 'evaluations', 'seconds')},
    }


def main():
    for directory in ('raw', 'traces'):
        (ROOT / directory).mkdir(exist_ok=True)
    config = json.loads((ROOT / 'cases.json').read_text(encoding='utf-8'))
    rows = []
    with (ROOT / 'evaluation.log').open('w', encoding='utf-8') as log:
        for case in config['cases']:
            fields = dict(zip(config['columns'], case, strict=True))
            row = measure(fields, config['expectations'][fields['expectation']])
            rows.append(row)
            line = (f"{row['id']}: {row['status']} ({row['reason']}), "
                    f"task_met={row['task_met']}, expectation_met={row['expectation_met']}")
            print(line, flush=True)
            print(line, file=log)
        totals = aggregate(rows)
        print(json.dumps(totals, indent=2), file=log)
    with (ROOT / 'summary.csv').open('w', newline='', encoding='utf-8') as out:
        writer = csv.DictWriter(out, fieldnames=rows[0])
        writer.writeheader()
        writer.writerows(rows)
    write_json(ROOT / 'summary.json', {'aggregate': totals, 'cases': rows}, indent=2)
    commands = ['python -m final_evaluation.run', 'python -m unittest -v']
    (ROOT / 'environment.txt').write_text(
        '\n'.join([datetime.now(timezone.utc).isoformat(), platform.platform(),
                   f'{platform.python_implementation()} {platform.python_version()}',
                   'Standard library only', *commands]) + '\n', encoding='utf-8')
    with (ROOT / 'test.log').open('w', encoding='utf-8') as log:
        tests = subprocess.run([sys.executable, '-m', 'unittest', '-v'],
                               cwd=ROOT.parent, stdout=log, stderr=subprocess.STDOUT)
        print(f'Test exit code: {tests.returncode}', file=log)
    print(f"Expectations met: {totals['predeclared_expectations']['count']}/{len(rows)}")
    print(f'Test exit code: {tests.returncode}. See final_evaluation/test.log.')
    return int(tests.returncode != 0 or not all(row['expectation_met'] for row in rows))


if __name__ == '__main__':
    raise SystemExit(main())
