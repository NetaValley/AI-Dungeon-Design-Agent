"""Paired full-agent evaluation, with retained configurations and traces."""
import csv,json,platform
from pathlib import Path
import architect
from evaluation import architect_precheck_baseline as baseline
ROOT=Path(__file__).resolve().parent/'evaluation'
def main():
    raw=ROOT/'results'; raw.mkdir(exist_ok=True); rows=[]
    for id,case,seed,steps,grid,expected in json.loads((ROOT/'cases.json').read_text()):
        for name,agent in [('baseline',baseline),('revised',architect)]:
            r=agent.run_case(case,seed,steps,grid)
            stem=raw/f'{id}-{name}'
            stem.with_suffix('.json').write_text(json.dumps(r,indent=2)+'\n')
            stem.with_suffix('.txt').write_text(agent.trace_text(r))
            b=r['best'] or {}; a=r['initial'] or {}; met=r['status']==expected
            if expected=='SUCCESS':
                met=met and b.get('playable',False) and r['best_score']>r['initial_score']
                if case=='blocked': met=met and not a.get('playable',True)
            elif expected=='UNPLAYABLE': met=met and not b.get('graph_connected',True)
            else: met=met and r['evaluations']==0
            row=dict(case=id,version=name,status=r['status'],task_met=bool(met),initial_score=r['initial_score'],best_score=r['best_score'],playable=b.get('playable'),navigable_rooms=b.get('navigable_rooms'),graph_reached=len(b['reachable_nodes']) if b else None,attempted=r['attempted_mutations'],evaluations=r['evaluations'],seconds=round(r['elapsed_seconds'],6),reason=r['reason'],first_playable=next((s['step'] for s in r['trace'] if s['candidate_metrics']['playable']),None))
            rows.append(row); print(row,flush=True)
    with (ROOT/'comparison.csv').open('w',newline='') as f:
        w=csv.DictWriter(f,fieldnames=rows[0]); w.writeheader(); w.writerows(rows)
    (ROOT/'environment.txt').write_text(platform.platform()+'\nPython '+platform.python_version()+'\nCommand: python evaluate.py\n')
if __name__=='__main__': main()
