# Condition 1: Baseline Prompt (C1)

**No scaffold. Information delivered in full. Model asked for differential only.**

---

## Prompt Template

```
You are a clinical diagnostician. Below is a medical case presentation.

Based on the information provided, generate your top-5 differential diagnosis list.
For each diagnosis, provide a brief justification.

Case:
{case_text}

Format your response as:
1. [Diagnosis] — [Justification]
2. [Diagnosis] — [Justification]
...
```

---

## Design rationale

C1 establishes the baseline: how well can a frontier LLM diagnose from complete case information with no prompting structure? This is equivalent to standard clinical NLP benchmark evaluation.

C1 cannot measure reasoning process — there is no sequential delivery and no step-level trace. All scores that depend on step-level data (Step Adherence, Early Convergence, Anchoring Resistance) are scored as N/A.
