import sys, json, hashlib
from pathlib import Path
V5 = Path('/Users/gabehamilton/Documents/Codex/2026-11-10/i-m-thinking-about-what-would/outputs/competent-baseline/v5')
sys.path.insert(0, str(V5/'lib'))
import common, score_cells as sc, rank_v3, rank_v5
cards, manifest = sc.load_cards()
R = 't4_nash_v3_placement_v2'
print('manifest', manifest['status'], {i: (c['bound'], sc.card_state(c['card'])) for i, c in cards.items()})
res = {}
for ident in rank_v5.GATING:
    cd = V5/'runs'/ident/R
    cell = json.loads((cd/'cell.json').read_text())
    rp = sc._find(cd, 'receipt.json'); receipt = json.loads(rp.read_text()) if rp else None
    card = cards[ident]['card']
    steps, src = sc._protocol_steps(receipt)
    sc.receipt_contract(ident, card, cell, receipt)
    if card['cohort'] == 'atoms':
        out = sc.score_atoms(ident, R, cd, card, cell, receipt, sc.dispatch_score_table, steps, src)
    else:
        out = sc.score_continuous(ident, R, cd, card, cell, receipt, sc.g1d_spec(card), steps, src)
    res[ident] = out
    print('==', ident, out['status'], out['verdict'], 'v1=', out['v1'], 'v1_step', out['v1_step'], 'binding', out['binding_gate'],
          'terminal_passes', out.get('terminal_passes'), 'steps', out['terminal_steps'])
    print('   U', out['U'])
    if 'robust' in out: print('   robust', {k: out['robust'][k] for k in ('successes','trials','rate','lower','upper','level')}, 'observed_sustained', out['observed_sustained'])
    print('   per-check passed/max_e/binding:', [(c['step'], c['passed'], round(c['max_e'],4), c['binding']) for c in out['checks'][-6:]])
    print('   cell.json verdict:', cell.get('verdict'))
print('competent', rank_v5.competent({i: res[i] for i in res}))
# last check detail for preh1
out = res[common.ID_PREH1]
for c in out['checks'][-5:]:
    print(c['step'], c['e'], {k: v for k, v in c['metrics'].items() if k.startswith(('comp','mix'))})
