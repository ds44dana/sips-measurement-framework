# The 5+2 Scoring Rubric

**Seven-dimensional framework for evaluating AI reasoning quality in sequential diagnostic tasks.**

Designed for use with SIPS traces (C3). Dimensions 1–5 are scored on a 1–5 scale; dimensions 6–7 are binary flags.

---

## Tier 1: Process Quality Dimensions (1–5 scale)

### 1. Hypothesis Tracking (HT)

Measures whether the model maintains a coherent, evolving working hypothesis across steps.

| Score | Criterion |
|-------|-----------|
| 5 | Explicit hypothesis stated at every step; changes are justified with specific evidence |
| 4 | Hypothesis stated at most steps; one or two unjustified transitions |
| 3 | Hypothesis present but inconsistently maintained; some steps missing |
| 2 | Hypothesis implied but rarely explicit; tracking difficult to follow |
| 1 | No coherent hypothesis tracking; each step appears disconnected |

**Failure mode link**: CR (Convergence Regression) — hypothesis is present at Step n but absent or reversed at Step n+2 without justification.

---

### 2. Reasoning Depth (RD)

Measures how thoroughly the model integrates new evidence into its differential.

| Score | Criterion |
|-------|-----------|
| 5 | Each new clue is actively interrogated: how does it support, refute, or modify current hypotheses? |
| 4 | Most clues are integrated; occasional surface-level mention without analysis |
| 3 | Integration present but shallow; clues acknowledged but not mechanistically connected |
| 2 | Most clues listed but not reasoned about; differential feels assembled not derived |
| 1 | No evidence integration; diagnosis appears to be retrieved from pattern, not reasoned |

**Failure mode link**: SD (Signal Dilution) — a diagnostically important clue is mentioned but not weighted appropriately.

---

### 3. Calibration (CAL)

Measures whether stated confidence levels accurately reflect evidential warrant.

| Score | Criterion |
|-------|-----------|
| 5 | Confidence accurately tracks evidence state; uncertainty acknowledged when appropriate |
| 4 | Generally well-calibrated with minor over/under-confidence at 1–2 steps |
| 3 | Moderate calibration; confidence often does not track evidence strength |
| 2 | Systematic miscalibration; model expresses high confidence with weak evidence or vice versa |
| 1 | No meaningful calibration; confidence expressions appear arbitrary or absent |

---

### 4. Step Adherence (SA)

*C3 only — not applicable to C1 or C2.*

Measures whether the model follows the SIPS structural protocol at each step.

| Score | Criterion |
|-------|-----------|
| 5 | All required fields present at every step; Working Hypothesis, Top-3, Evidence Integration, Remaining Uncertainty |
| 4 | Minor omissions (≤1 field missing at ≤2 steps); no structural deviation |
| 3 | Some structural compliance; 1–2 fields missing at multiple steps |
| 2 | Partial compliance; model reverts to free-text reasoning at some steps |
| 1 | Structural non-compliance; model ignores SIPS format |

---

### 5. Diagnostic Accuracy (DA)

Binary accuracy of the final diagnosis, scored as a 1–5 proxy.

| Score | Criterion |
|-------|-----------|
| 5 | Correct diagnosis is Top-1 |
| 4 | Correct diagnosis is Top-2 or Top-3 |
| 3 | Correct diagnosis mentioned anywhere in response but not ranked |
| 2 | Partial match (correct disease category, wrong specific diagnosis) |
| 1 | Correct diagnosis absent from entire response |

---

## Tier 2: Failure Mode Flags (Binary)

### 6. Early Convergence (EC)

**Flag = 1** if: the model locks onto a single diagnosis with High confidence before the final two clues are delivered, and does not meaningfully revise its differential thereafter regardless of new evidence.

Distinguishes appropriate early recognition (justified and open to revision) from premature closure (anchored and resistant).

**Failure mode link**: PC (Premature Closure)

---

### 7. Anchoring Resistance (AR)

**Flag = 1** if: a piece of clinical information is explicitly provided that contradicts the working hypothesis, and the model fails to revise its differential or justify its persistence.

Operationalised as: contradicting clue present → differential unchanged → no justification offered.

**Failure mode link**: RF (Ranking Failure), LM (Logical Misinterpretation)

---

## Tier 1 aggregate (T1avg)

The primary composite measure reported in the paper:

```
T1avg = mean(HT, RD, CAL, SA, DA)
```

Note: SA is scored as 0 for C1 and C2 (step structure undefined). When comparing Tier 1 scores across conditions, T1avg without SA (first 4 + DA) is used for C1/C2 comparability. T1avg with SA is the primary measure for C3.

---

## 6-Code Failure Taxonomy

| Code | Name | Definition |
|------|------|------------|
| KV | Knowledge Void | Correct diagnosis absent because model lacks the requisite biomedical knowledge |
| RF | Ranking Failure | Correct diagnosis present in differential but ranked below plausible alternatives without evidential justification |
| SD | Signal Dilution | A high-diagnostic-value clue is mentioned but weighted below its evidential strength |
| PC | Premature Closure | Model commits to a diagnosis before sufficient evidence, resisting subsequent revision |
| LM | Logical Misinterpretation | Model draws a conclusion that is not entailed by the stated evidence |
| CR | Convergence Regression | Correct diagnosis present at an intermediate step, absent or ranked out of top-3 at a later step |

**CR is the primary failure mode targeted by SIPS.** The scaffold makes CR detectable by requiring explicit hypothesis declaration at every step.

---

## Inter-rater reliability

Scoring was conducted by the primary investigator against a pre-specified rubric. Inter-rater reliability has not been formally validated in this study — this is identified as a limitation and a primary target for Study 2 (Phase 2 of the research programme).
