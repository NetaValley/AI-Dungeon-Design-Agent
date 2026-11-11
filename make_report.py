from reportlab.platypus import SimpleDocTemplate, Paragraph, Spacer, Table, TableStyle, Preformatted, PageBreak
from reportlab.lib import colors
from reportlab.lib.styles import getSampleStyleSheet, ParagraphStyle
from reportlab.lib.enums import TA_CENTER
from reportlab.lib.units import inch
from pathlib import Path
import json

root=Path(__file__).parent
result=json.loads((root/'result.json').read_text())
out=root/'terwilliger-rayden-project-definition.pdf'
doc=SimpleDocTemplate(str(out),pagesize=(612,792),rightMargin=47,leftMargin=47,topMargin=43,bottomMargin=43)
style=getSampleStyleSheet()
style.add(ParagraphStyle(name='TitleCustom',parent=style['Title'],textColor=colors.HexColor('#17324d'),fontSize=20,leading=24,spaceAfter=11))
style.add(ParagraphStyle(name='HeadingCustom',parent=style['Heading2'],fontSize=11.5,leading=14,spaceBefore=12,spaceAfter=5,textColor=colors.HexColor('#17324d')))
style.add(ParagraphStyle(name='BodyCustom',parent=style['BodyText'],fontSize=9,leading=12,spaceAfter=6))
style.add(ParagraphStyle(name='SmallCustom',parent=style['BodyText'],fontSize=8,leading=10,spaceAfter=4))
story=[]
def p(s): story.append(Paragraph(s,style['BodyCustom']))
def h(s): story.append(Paragraph(s,style['HeadingCustom']))
def small(s): story.append(Paragraph(s,style['SmallCustom']))
story.append(Paragraph('AI Dungeon Architect',style['TitleCustom']))
p('<b>U0-HW-10: Agent Project Definition and Proof of Concept</b>')
p('<b>Student:</b> Rayden Terwilliger &nbsp;&nbsp; <b>Date:</b> November 10, 2026')
p('<b>Repository URL:</b> [REPLACE WITH YOUR ACTUAL GITHUB REPOSITORY URL]')
p('<b>Submitted commit:</b> [REPLACE WITH OUTPUT OF git rev-parse HEAD AFTER PUSHING]')
h('1. Problem, user, and desired result')
p('Random roguelike rooms can be trivially linear, unfairly concentrated with enemies, repetitive, or poorly arranged within a dungeon. The intended client is an independent Godot game developer. This agent proposes and revises a seven-room dungeon, including start, enemy, treasure, and miniboss room types. Its goal is higher-scoring navigable rooms and more coherent dungeon pacing.')
h('2. PEAS analysis')
data=[['Performance','Navigability, route interest, geometry, enemy spacing/type diversity/spawn safety, dungeon pacing, search cost'],['Environment','Discrete 9 x 9 room grids connected by a seven-node dungeon graph'],['Actuators','Add/remove walls; relocate or retype enemies; assign treasure room; toggle optional room links'],['Sensors','Tile occupancy, shortest-path findings, enemy positions/types, map topology, heuristic scores']]
t=Table([[Paragraph('<b>'+k+'</b>',style['SmallCustom']),Paragraph(v,style['SmallCustom'])] for k,v in data],colWidths=[96,420]);t.setStyle(TableStyle([('VALIGN',(0,0),(-1,-1),'TOP'),('ROWBACKGROUNDS',(0,0),(-1,-1),[colors.whitesmoke,colors.white]),('LINEBELOW',(0,0),(-1,-1),.3,colors.lightgrey),('LEFTPADDING',(0,0),(-1,-1),6),('RIGHTPADDING',(0,0),(-1,-1),6)]));story.append(t)
h('3. Agent boundary, state, goal, and interaction')
p('The architect controls proposed dungeon structure, tiles, and typed enemy placements, not a human player. Percepts are map/room states and evaluation results. Its actions are candidate mutations and accept/reject decisions. Internal state holds current and best candidates, scores, and evaluation count. It terminates after a bounded search budget, returning the best observed candidate. Unreachable room configurations receive a zero score.')
h('4. Strategy and technical uncertainty')
p('The selected AI strategy is simulated annealing over a procedural content search space. At each iteration, the agent randomly mutates a candidate and evaluates a weighted, interpretable objective. Some worse candidates may be accepted temporarily to escape local maxima. Breadth-first shortest-path search provides navigability and route-length signals. The central uncertainty is whether simple structural heuristics can meaningfully distinguish engaging, fair rooms from poor designs. This prototype verifies the optimization loop, not perceived fairness.')
h('5. System diagram')
p('<b>Random dungeon seed</b> → <b>Candidate generator/mutator</b> → <b>Room path checks + enemy scoring + map pacing scoring</b> → <b>Simulated-annealing accept/reject</b> → <b>Best dungeon + JSON + console trace</b>. Score feedback loops back to the mutator for the next iteration.')
h('6. Development timeline')
p('<b>Week ending Nov 5:</b> design environment/PEAS and initial prototype plan. <b>Nov 12:</b> finish and demonstrate bounded generation/search/evaluation. <b>Nov 19:</b> enhance enemy and graph modeling; benchmark across seeds. <b>Through Dec 3:</b> build limited simulated combat, final evaluation, report, and slides; Godot integration if time allows.')
story.append(PageBreak())
h('7. Measurable evaluation plan')
p('Compare A: unfiltered random generation, B: reject-unreachable random generation, C: optimization with the same seed sets. Run at least 30 seeds (target 100), recording fraction of navigable rooms, mean enemy spacing, type variety, spawn-safe placements, treasure-side-branch rate, miniboss depth, overall heuristic score, iteration count, and runtime. Report averages and spread. Once combat simulation is added, include success rate and health loss for standardized player policies. A higher heuristic score alone is not evidence of better human gameplay.')
h('8. Limitations, failures, and final recommendation')
p('The current score is hand-designed, not calibrated to players. The model omits combat, damage, true miniboss mechanics, and multi-door placement; the dungeon graph has a fixed backbone and optional edges. It may reward awkward detours, and the agent can exploit metric weaknesses. <b>Deploy</b> only if the later benchmark reliably improves navigability and simulated fairness at reasonable cost, with human/gameplay validation. <b>Revise</b> if self-defined scores improve but simulated play or diversity does not. <b>Do not use</b> if the model fails to produce consistently playable, useful levels.')
h('Proof of concept: exact reproduction')
p('Python 3.10+; no third-party dependencies. From the repository directory run:')
story.append(Preformatted('python architect.py --seed 42 --steps 400 --output result.json\npython -m unittest -v',style['Code'],maxLineLength=83))
p('This run generates a seven-room candidate, evaluates room properties and dungeon-level pacing, applies 400 simulated-annealing mutations, prints ASCII room samples, and writes machine-readable evidence to result.json. Run evidence is retained in run_evidence.txt. All three unit tests passed locally.')
h('Observed execution evidence (seed 42)')
story.append(Preformatted('Initial heuristic score: 0.8512\nBest heuristic score:    0.9094\nInitial map score:       0.8050\nBest map score:          1.0000\nAll rooms traversable:   True\nMutations accepted:      369 / 400\nRoom types:              1 start, 4 enemy, 1 treasure, 1 miniboss',style['Code']))
p('The selected design placed the treasure room on a side branch (node 4) and the miniboss at node 6. Examples of room layouts appear below; I=entrance, O=exit, #=wall, +=route, S=snake, B=bird.')
room=result['dungeon']['rooms']['1'];from architect import render_room
story.append(Preformatted('ROOM 1 (enemy)\n'+render_room(room),style['Code']))
h('Concise feasibility assessment')
p('The central generate → evaluate → search → retain-best loop works reproducibly and improved its defined score in the recorded run. Search changes both room details and global map composition. This supports feasibility for an AI-generated dungeon-design assistant. It does NOT establish that generated rooms are fun or fair to players. The next milestone is a simple player/enemy simulation and comparisons against non-optimizing baselines.')
small('<b>Before submission:</b> Replace the repository URL and commit placeholders above, push the included code/results, and re-export this PDF using <font face="Courier">python make_report.py</font>.')
doc.build(story)
print(out)
