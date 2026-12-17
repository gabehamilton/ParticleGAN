import sys, json
from pathlib import Path
V5 = Path('/Users/gabehamilton/Documents/Codex/2026-11-10/i-m-thinking-about-what-would/outputs/competent-baseline/v5')
sys.path.insert(0, str(V5/'lib'))
import common, score_cells as sc, rank_v5, rank_v3
out = sc.score_all()   # in memory only (out_path=None)
rec = json.loads((V5/'selection/records.json').read_text())
print('fresh digest', out['selection_digest'])
print('recorded    ', rec['selection_digest'], 'equal', out['selection_digest']==rec['selection_digest'])
print('selection', out['selection']['status'], out['selection'].get('selected'), 'competent', out['selection'].get('competent'), 'eligible', out['selection'].get('eligible'), 'ineligible', out['selection'].get('ineligible'))
print('anchors', out['anchors']['status'], 'carried', out['carried']['status'], out['carried'].get('cells'), 'preh1', out['preh1']['status'], 'integrity', out['integrity'])
by = {(c['identity'], c['candidate']): c for c in out['cells']}
G = rank_v5.GATING
rows = []
ncomp = 0
for n, c in sorted(out['candidates'].items()):
    cells = {t: by.get((t, n)) for t in G}
    comp, why = rank_v5.competent(cells)
    ver = {t[4:16]: ((cells[t] or {}).get('status'), (cells[t] or {}).get('verdict')) for t in G}
    ncomp += comp is True
    print(f"{n:26s} comp={comp!s:10s} frozen={c['frozen']} {ver}")
print('n competent (fresh, from cells):', ncomp, ' n candidates', len(out['candidates']))
