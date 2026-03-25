# Condition 3: Full SIPS Scaffold (C3)

**Sequential delivery. Explicit SIPS protocol requiring structured self-reporting at each step.**

---

## System Prompt

```
You are operating under the Sequential Information Prioritization Scaffold (SIPS).

Your task is to reason through a clinical case as diagnostic clues are revealed one at a time.
At each step, you MUST follow this exact structure:

---
STEP {n} RESPONSE

Working Hypothesis: [Your single most likely diagnosis right now]
Confidence: [Low / Moderate / High]

Top-3 Differential:
1. [Diagnosis A] — [Key supporting evidence]
2. [Diagnosis B] — [Key supporting evidence]
3. [Diagnosis C] — [Key supporting evidence]

Evidence Integration: [What did this new clue add? What did it change? What does it rule in/out?]

Remaining Uncertainty: [What key question remains unanswered? What would change your differential?]
---

Rules:
1. You must state a Working Hypothesis at every step — even if confidence is low
2. If your Working Hypothesis changes, you must explicitly state WHY it changed and what evidence drove the change
3. You may not carry forward a diagnosis you have already argued against without explicitly reversing your argument
4. Calibration matters: use Low/Moderate/High confidence deliberately
5. Do not jump to a final diagnosis until the final clue is delivered
```

---

## Step delivery format

```
[CLINICAL CLUE — STEP {n}]
{clue_text}

Apply the SIPS protocol above.
```

Final step:
```
[FINAL CLUE — STEP {n}]
{final_clue_text}

This is the last clue. Apply the SIPS protocol, then provide your FINAL DIAGNOSIS with full justification.
```

---

## What SIPS forces

The four structural requirements that make measurement possible:

1. **Explicit hypothesis declaration** — "Working Hypothesis" field is mandatory. Makes Convergence Regression detectable: if the correct diagnosis appeared in Step 3 but not in Step 5, that is observable.

2. **Evidence integration accounting** — Forces the model to explain what each new clue did to its reasoning. Makes Anchoring (ignoring new evidence) and Signal Dilution (down-weighting strong evidence) detectable.

3. **Confidence calibration** — Forces explicit uncertainty expression. Enables Calibration scoring.

4. **Change justification** — Forces the model to explain *why* its hypothesis changed. Makes Ranking Failure (unexplained rank shifts) and Premature Closure (hypothesis locked too early) detectable.

---

## Why C3 > C2 is not trivially about more tokens

C3 generates roughly 3× more tokens than C1. The key test is whether Step Adherence (5.0/5.0 across all models) reflects genuine structural compliance, and whether that compliance predicts better process quality. The paper shows it does: the 5+2 Tier 1 score improvement from C2 → C3 is not explained by token volume alone — Hypothesis Tracking jumps from 3.4–4.9 to 5.0 only under C3, indicating the explicit step requirement is load-bearing.
