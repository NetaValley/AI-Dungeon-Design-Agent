"""Run the fixed HW-11 baseline cases and retain measured evidence."""
import csv
import json
from pathlib import Path

from architect import run_case, trace_text

CASES = [
    ('supported-seed42', 'supported', 42, 400, 'SUCCESS'),
    ('supported-seed7', 'supported', 7, 400, 'SUCCESS'),
    ('blocked-seed42', 'blocked', 42, 400, 'SUCCESS'),
    ('impossible-case', 'impossible', 42, 400, 'UNPLAYABLE'),
    ('unsupported-case', 'unsupported', 42, 400, 'INVALID_INPUT'),
]


def main():
    base = Path(__file__).resolve().parent / 'baseline'
    base.mkdir(exist_ok=True)
    rows = []
    excerpts = []
    for name, case, seed, steps, expected in CASES:
        result = run_case(case, seed, steps)
        (base / f'{name}.json').write_text(json.dumps(result, indent=2) + '\n', encoding='utf-8')
        human_trace = trace_text(result)
        (base / f'{name}.txt').write_text(human_trace, encoding='utf-8')
        best = result['best']
        first_playable = next((step['step'] for step in result['trace']
                               if step['candidate_metrics']['playable']), None)
        met = result['status'] == expected
        if case == 'blocked':
            met = met and not result['initial']['playable'] and best['playable']
        elif case == 'supported':
            met = met and result['best_score'] > result['initial_score']
        elif case == 'impossible':
            met = met and not best['graph_connected']
        else:
            met = met and result['evaluations'] == 0
        rows.append({
            'case': name, 'seed': seed, 'steps': steps, 'grid_size': result['grid_size'],
            'status': result['status'], 'condition_met': met, 'initial_score': result['initial_score'],
            'best_score': result['best_score'],
            'improvement': result['best_score'] - result['initial_score'] if best else None,
            'initial_playable': result['initial']['playable'] if best else None,
            'playable': best['playable'] if best else None, 'accepted': result['accepted'],
            'attempted': result['attempted_mutations'], 'evaluations': result['evaluations'],
            'neutral_energy': result['neutral_mutations'], 'neutral_score': result['score_neutral_mutations'],
            'repeats': result['repeat_mutations'], 'no_ops': result['no_ops'],
            'elapsed_seconds': f"{result['elapsed_seconds']:.9f}",
            'first_playable_candidate': first_playable,
        })
        lines = human_trace.splitlines()
        selected = [next((step['step'] for step in result['trace'] if not step['accepted']), None),
                    next((step['step'] for step in result['trace'] if step['cached']), None)]
        if case == 'blocked':
            selected.insert(0, first_playable)
        if case == 'impossible':
            selected.insert(0, 1)
        excerpts.append('\n'.join([f'## {name}', '', '```text', *lines[:2],
                                   *(lines[step + 1] for step in dict.fromkeys(selected) if step),
                                   '```']))
    summary = base / 'summary.csv'
    with summary.open('w', newline='', encoding='utf-8') as stream:
        writer = csv.DictWriter(stream, fieldnames=rows[0])
        writer.writeheader()
        writer.writerows(rows)
    (base / 'selected_traces.md').write_text('\n\n'.join(excerpts) + '\n', encoding='utf-8')
    print(summary.read_text(encoding='utf-8'), end='')
    if not all(row['condition_met'] for row in rows):
        raise SystemExit(1)


if __name__ == '__main__':
    main()
