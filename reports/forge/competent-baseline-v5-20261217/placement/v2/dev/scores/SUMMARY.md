# placement-v2 dev round: DIAGNOSTIC summary (never a selection input; dev)

K0 PASS | K1 PASS | K2 PASS | checkout PASS | selection: **hold 0.10 (V2G; edit preset; run CF)**

checkout: ARMS 3a0742f38, Phase 1 3a0742f38, mismatch []
selection notes: []

| cell | status | verdict | terminal | robust LCB | Smed | mix_ks 1100/1150/1200 |
|---|---|---|---|---|---|---|
| g1d__C0 | COMPLETE | PASS | 5 | 0.9946037770558697 |  |  |
| g1d__CF | COMPLETE | PASS | 5 | 0.9942769356184075 |  |  |
| g1d__K | COMPLETE | PASS | 5 | 0.992142153417877 |  |  |
| g1d__V2G | COMPLETE | PASS | 5 | 0.9942769356184075 |  |  |
| g1d__V2P | COMPLETE | PASS | 5 | 0.9934965816084909 |  |  |
| proxy__BA | COMPLETE | PASS | PPPPP |  | 0.0006 | 0.0050/0.0049/0.0036 |
| proxy__C0 | COMPLETE | FAIL | PPPPF |  | 0.0558 | 0.0104/0.0148/0.0233 |
| proxy__CF | COMPLETE | PASS | PPPPP |  | 0.0184 | 0.0104/0.0103/0.0108 |
| proxy__DW | COMPLETE | FAIL | FFFFF |  | nan | 0.6473/0.6467/0.6467 |
| proxy__K | COMPLETE | FAIL | FFFFF |  |  | 0.0813/0.0430/0.0477 |
| proxy__V2G | COMPLETE | PASS | PPPPP |  | 0.0184 | 0.0104/0.0103/0.0108 |
| proxy__V2P | COMPLETE | PASS | PPPPP |  | 0.0124 | 0.0168/0.0119/0.0155 |
| ring8__C0 | COMPLETE | PASS | 5 |  |  |  |
| ring8__CF | COMPLETE | PASS | 5 |  |  |  |
| ring8__K | COMPLETE | FAIL |  |  |  |  |
| ring8__V2G | COMPLETE | PASS | 5 |  |  |  |
| ring8__V2P | COMPLETE | FAIL | 2 |  |  |  |

| prediction | outcome |
|---|---|
| P1 | NEITHER |
| P2 | CONFIRMED |
| P3 | FALSIFIED |
| P4 | CONFIRMED |
| P5 | CONFIRMED |
| P6 | CONFIRMED |
| P7 | CONFIRMED |
| M1-V2P | FALSIFIED |
| M1-V2G | FALSIFIED |
| M1-dose | CONFIRMED |
| M2-V2P | CONFIRMED |
| M2-V2G | CONFIRMED |
| M4-BA | CONFIRMED |

M3: the G-rate estimate (0.084) suffices on this path
labels: ['consistent, low power', 'PASS, mechanism unconfirmed (V2P)', 'PASS, mechanism unconfirmed (V2G)']
failure kinds: {'V2P': {100: 'rigid', 150: 'shape', 200: 'other', 450: 'rigid', 550: 'rigid', 700: 'rigid'}, 'V2G': {100: 'rigid', 150: 'shape', 200: 'other', 450: 'rigid', 550: 'rigid', 700: 'rigid'}, 'BA': {100: 'rigid', 150: 'shape', 200: 'other', 450: 'rigid', 550: 'rigid', 700: 'rigid', 900: 'rigid'}}
R1 triggered by: []

## 6.6 labels carried with hold 0.1

- selection_contaminated api-ring8-acquire-exact: B-dev (15 configs), v4, V2P, V2G, CF
- selection_contaminated api-gaussian1d-acquisition-v3: B-dev (3 configs), v4, V2P, V2G, CF
- selection_contaminated api-line1d-proxy-exact: v4, V2P, V2G, BA, DW, CF
- optimizer_budget: base + 16/update
- tuning: 2 hold values chosen near nominal parity estimates
- placement_revision: r2 (schema 2)
