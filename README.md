# SIPS Measurement Framework

**Sequential Information Prioritization Scaffold (SIPS)**
A diagnostic instrument for measuring AI reasoning quality in sequential clinical decision-making.

---

## Paper

**Measuring the Unmeasurable: A Diagnostic Sensor for AI Reasoning Pathology in Sequential Clinical Decision-Making**
Stella X. · Independent Researcher · info@innospring.net

> **medRxiv preprint**: [10.64898/2026.03.27.26349583](https://medrxiv.org/cgi/content/short/2026.03.27.26349583v1)

---

## What this repository contains

This repository provides the full reproducibility package for the three-phase study reported in the paper above.

### `sips-scaffold/`
The SIPS prompting architecture — structured templates that require LLMs to explicitly declare their working hypothesis, rank evidence, and justify changes before receiving the next clinical clue. Includes C1 (baseline), C2 (CDM prompt), and C3 (full SIPS) prompt templates.

### `scoring/`
The **5+2 rubric** specification — seven scoring dimensions for evaluating reasoning quality beyond binary diagnostic accuracy:

| Dimension | Scale | Description |
|-----------|-------|-------------|
| Hypothesis Tracking | 1–5 | Consistency of working hypothesis across steps |
| Reasoning Depth | 1–5 | Integration of evidence into differential |
| Calibration | 1–5 | Appropriate uncertainty expression |
| Step Adherence | 1–5 | Compliance with SIPS protocol (C3 only) |
| Diagnostic Accuracy | Binary | Top-1 and Top-3 correctness |
| Early Convergence | Flag | Premature closure before all evidence received |
| Anchoring Resistance | Flag | Persistence of initial hypothesis despite contradicting evidence |

Also includes the **6-code failure taxonomy**: KV (Knowledge Void), RF (Ranking Failure), SD (Signal Dilution), PC (Premature Closure), LM (Logical Misinterpretation), CR (Convergence Regression).

### `data/`
Anonymised scoring outputs from all three study phases:
- `phase1_c1_accuracy_n50.json` — N=50 baseline diagnostic accuracy
- `phase1_ablation_accuracy_n34.json` — N=34 three-condition accuracy comparison
- `phase2_3_claude_scores.json` — Claude Sonnet 4 rubric scores, N=10
- `phase2_3_gpt4o_scores.json` — GPT-4o rubric scores, N=10
- `phase2_3_llama33_scores.json` — Llama 3.3-70B rubric scores, N=10

Note: Raw LLM responses are not included to comply with NEJM case report licensing. Case IDs are PMC identifiers (publicly accessible via PubMed Central).

### `ablation/`
Python scripts for running the three-condition ablation protocol via API:
- `ablation_runner.py` — single-model ablation runner (Anthropic API)
- `ablation_runner_multimodel.py` — multi-model runner (Anthropic + OpenAI + Novita)

### `figures/`
All 6 publication figures as PNG (180 DPI):
- `fig1_study_design.png` — Three-phase study overview
- `fig2_phase1_accuracy.png` — Phase 1 diagnostic accuracy by condition
- `fig3_phase2_rubric.png` — 5+2 rubric score profile (Phase 2)
- `fig4_multimodel_validation.png` — Multi-model convergence (Phase 3)
- `fig5_convergence_hesitancy.png` — The Convergence Hesitancy Paradox
- `fig6_tokens_calibration.png` — Token efficiency and calibration analysis

---

## Key Findings

**Convergence Regression**: In 30% of N=50 baseline sequential reasoning traces, the correct diagnosis appeared in the model's top-3 differential at an intermediate step, then was dropped before the final output. Standard accuracy metrics score these cases as failures without identifying why.

**SIPS effect on process quality**: The full SIPS scaffold (C3) raises Tier 1 process score from 3.07 → 4.15 (+35% relative) while improving Top-1 accuracy from 35% → 50% (N=34 comparison subset).

**Model-agnostic scaffold**: Hypothesis Tracking converges to 5.0/5.0 at C3 across Claude Sonnet 4, GPT-4o, and Llama 3.3-70B — confirming that SIPS is an instrument property, not a model-specific artifact.

**Convergence Hesitancy Paradox**: GPT-4o uniquely shows strong process improvement under SIPS (Hypothesis Tracking 4.0 → 5.0) but Top-1 accuracy stagnates at 50% across all conditions.

**Calibration gap**: Calibration scores remain flat (3.1–3.6/5.0) across all conditions and models. SIPS improves hypothesis tracking but does not elicit better-calibrated uncertainty expression.

---

## Citation

```bibtex
@article{wang2026measuring,
  title={Measuring the Unmeasurable: A Diagnostic Sensor for AI Reasoning Pathology in Sequential Clinical Decision-Making},
  author={Wang, Stella X.},
  year={2026},
  doi={10.64898/2026.03.27.26349583},
  url={https://medrxiv.org/cgi/content/short/2026.03.27.26349583v1},
  note={medRxiv preprint}
}
```

---

## Setup

```bash
pip install anthropic openai python-dotenv

# Set API keys
cp .env.example .env
# Edit .env with your keys

# Run ablation (C1 baseline, N=10 cases)
python3 ablation/ablation_runner.py --condition C1 --n 10
```

---

## License

Code: MIT
Data: CC BY 4.0 (scoring outputs only; raw case text follows original PMC licensing)

---

*Stella X. · info@innospring.net · linkedin.com/in/stellaxa · March 2026*
