# Linkage Survives Mitigation — EUDI Wallet Unlinkability Artifact

**Authors:** Abdulkader Hajjouz, Manar Hajjouz, Elena Avksentieva (*ITMO University*)  
**License:** MIT

Reproducibility package for *"Linkage Survives Mitigation: A Formal and Quantitative Analysis of Unlinkability in the EU Digital Identity Wallet Presentation Stack"* (A. Hajjouz, M. Hajjouz, E. Avksentieva).

## Repository layout

```text
tamarin/gen_models.py      generates all 13 Tamarin theories from one template into tamarin/models/
tamarin/models/U0..U8      Model M-U theories (batch presentation & status unlinkability, diff-equivalence)
tamarin/models/D0..D3      Model M-D theories (OpenID4VP request & RP registration binding, trace lemmas)
tamarin/run_all.sh         regenerates and proves all 13 theories -> results/tamarin_results.csv
tamarin/logs/              complete Tamarin 1.10.0 / Maude 3.5 verification outputs
sim/experiments.py         deterministic (fixed-seed) simulations E1-E4, E2b, E2c, E3s, E3d & cost model E5
sim/make_diagrams.py       generates conceptual architecture (fig_arch.png) & staggered-epoch (fig_schedule.png) diagrams
results/                   all symbolic and quantitative CSV outputs + all_results.json
figs/                      publication figures and conceptual diagrams (300 dpi PNG)
requirements.txt           Python package dependencies for simulations and figures
CITATION.cff               citation metadata
LICENSE                    MIT License
```

## Verification summary

Tested with Tamarin 1.10.0 and Maude 3.5 on a 2-core Intel Xeon @ 2.10 GHz (7 GB RAM):
- **Model M-U (`--diff`):** `U0_hygiene` verified in 19,201 proof steps (~886 s); `U1`–`U8` falsified with concrete attack traces; left/right executability lemmas verified across all nine theories.
- **Model M-D:** `D0_bound` verifies both `minimal_disclosure` and `name_secrecy`; `D1_unbound` and `D2_nocheck` falsify both; `D3_name_collision` verifies `minimal_disclosure` while falsifying `name_secrecy`.

## Reproducing all results

```bash
# 1. Install Python dependencies
pip install -r requirements.txt

# 2. Quantitative Monte Carlo experiments, CSV tables, and figures
python3 sim/experiments.py
python3 sim/make_diagrams.py

# 3. Symbolic verification (requires tamarin-prover >= 1.8 and maude on PATH; ~35 min total)
cd tamarin && bash run_all.sh
```
