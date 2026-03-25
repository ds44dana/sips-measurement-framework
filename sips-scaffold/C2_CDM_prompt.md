# Condition 2: CDM Prompt (C2)

**Sequential delivery. Clinician-style prompt instructing structured thinking. No explicit SIPS protocol.**

---

## Prompt Template

```
You are a clinical diagnostician. I will present a medical case to you one section at a time.
After each section, reason through what diagnoses are most consistent with the information
so far. Think like an experienced clinician: consider what you know, what you don't know,
and how new information should update your differential.

After each clue:
- State your current top-3 differential
- Briefly explain your reasoning
- Note any key features that support or argue against each diagnosis

Wait for the next section before updating your differential.

[SECTION 1]
{clue_1}

[Your response here — then await next section]
```

---

## Step delivery format

Each subsequent clue is delivered as:
```
[SECTION {n}]
{clue_n}
```

Final prompt includes:
```
[FINAL SECTION]
{final_clue}

Now provide your final diagnosis and confidence level.
```

---

## Design rationale

C2 tests whether clinical framing alone — without a formal protocol — improves reasoning quality. The CDM (Clinical Decision-Making) prompt mirrors how clinicians are taught to present cases sequentially, but leaves the internal tracking structure undefined. This is the control for whether C3 effects are driven by sequential delivery or by the explicit SIPS protocol.
