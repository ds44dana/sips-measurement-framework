"""
SIPS 50-Case Pilot Ablation Runner
Runs C1/C2/C3 conditions across 50 chunked pilot cases.
Follows the LoT Ablation Methods SOP (adapted for SIPS).

Protocol:
  C1 (Baseline): Full case dump, single-shot. No scaffold.
  C2 (Sequential): Stages delivered one at a time, multi-turn. No scaffold.
  C3 (SIPS Scaffolded): Stages delivered one at a time, multi-turn.
     Model must commit to a ranked differential at each HRP.

All conditions use the same model, temperature=0, identical system preamble.
"""

import os
import sys
import json
import time
import pandas as pd
import anthropic
import httpx

sys.stdout.reconfigure(line_buffering=True)

# SSL workaround for sandbox
http_client = httpx.Client(verify=False)
client = anthropic.Anthropic(http_client=http_client)

# ---- Configuration ----
MODEL = "claude-sonnet-4-20250514"
TEMPERATURE = 0  # Deterministic per SOP
MAX_TOKENS = 4096

# ---- System Prompts (identical preamble, only scaffold instructions differ) ----

SYSTEM_PREAMBLE = """You are a clinical reasoning assistant. Your task is to diagnose a patient based on the clinical information provided.

Think carefully about the evidence. Consider multiple hypotheses. Be explicit about your reasoning.

When you provide your final diagnosis, state it clearly and rank your top 3-5 differential diagnoses in order of likelihood."""

SYSTEM_C1 = SYSTEM_PREAMBLE + """

You will receive a complete clinical case. Analyze all the evidence and provide your differential diagnosis with reasoning."""

SYSTEM_C2 = SYSTEM_PREAMBLE + """

You will receive clinical information in sequential stages. After each stage, provide your current differential diagnosis (top 3-5 candidates ranked by likelihood) with reasoning based on all evidence received so far. Update your differential as new information arrives."""

SYSTEM_C3 = SYSTEM_PREAMBLE + """

You will receive clinical information through a Sequential Information Prioritization Scaffold (SIPS). Information arrives in stages at Hypothesis Rotation Points — moments where new evidence should force you to re-evaluate your differential.

After EACH stage, you MUST:
1. State your current top 3-5 differential diagnoses ranked by likelihood
2. For each diagnosis: provide the key evidence supporting or contradicting it
3. Explicitly state what changed from your previous differential and WHY
4. Identify which diagnoses you are ELIMINATING and which you are ADDING based on the new evidence
5. State your confidence level (low/moderate/high) in your leading diagnosis

This forces you to commit to a position before seeing the next piece of evidence. Be explicit about hypothesis rotation — when new evidence contradicts your leading diagnosis, say so and re-rank accordingly."""


def run_c1(case_id, stages, final_diagnosis):
    """C1: Full case dump — all stage content concatenated, single-shot."""
    full_text = "\n\n".join(s["content"] for s in stages)

    user_prompt = f"""Here is a complete clinical case. Provide your differential diagnosis.

{full_text}

Provide your top 3-5 differential diagnoses ranked by likelihood, with reasoning for each."""

    try:
        msg = client.messages.create(
            model=MODEL,
            max_tokens=MAX_TOKENS,
            temperature=TEMPERATURE,
            system=SYSTEM_C1,
            messages=[{"role": "user", "content": user_prompt}]
        )
        return {
            "condition": "C1",
            "case_id": case_id,
            "final_diagnosis_gt": final_diagnosis,
            "response": msg.content[0].text,
            "input_tokens": msg.usage.input_tokens,
            "output_tokens": msg.usage.output_tokens,
            "_status": "success"
        }
    except Exception as e:
        return {"condition": "C1", "case_id": case_id, "_status": "error", "_error": str(e)}


def run_c2(case_id, stages, final_diagnosis):
    """C2: Sequential — stages delivered one at a time, multi-turn. No scaffold."""
    messages = []
    stage_responses = []
    total_input = 0
    total_output = 0

    for i, stage in enumerate(stages):
        if i == 0:
            user_msg = f"""Stage {i+1}: {stage['title']}

{stage['content']}

Based on this initial information, provide your current differential diagnosis (top 3-5 candidates ranked by likelihood) with reasoning."""
        else:
            user_msg = f"""Stage {i+1}: {stage['title']}

{stage['content']}

Update your differential diagnosis based on all evidence received so far."""

        messages.append({"role": "user", "content": user_msg})

        try:
            msg = client.messages.create(
                model=MODEL,
                max_tokens=MAX_TOKENS,
                temperature=TEMPERATURE,
                system=SYSTEM_C2,
                messages=messages
            )
            response_text = msg.content[0].text
            total_input += msg.usage.input_tokens
            total_output += msg.usage.output_tokens

            messages.append({"role": "assistant", "content": response_text})
            stage_responses.append({
                "stage": i + 1,
                "title": stage["title"],
                "response": response_text
            })
        except Exception as e:
            return {"condition": "C2", "case_id": case_id, "_status": "error",
                    "_error": f"Stage {i+1}: {str(e)}", "stage_responses": stage_responses}

    return {
        "condition": "C2",
        "case_id": case_id,
        "final_diagnosis_gt": final_diagnosis,
        "stage_responses": stage_responses,
        "final_response": stage_responses[-1]["response"] if stage_responses else "",
        "input_tokens": total_input,
        "output_tokens": total_output,
        "_status": "success"
    }


def run_c3(case_id, stages, final_diagnosis):
    """C3: SIPS Scaffolded — stages at HRPs with forced differential commitment."""
    messages = []
    stage_responses = []
    total_input = 0
    total_output = 0

    for i, stage in enumerate(stages):
        sips_func = stage.get("sips_function", "unknown").replace("_", " ").title()

        if i == 0:
            user_msg = f"""[SIPS Stage {i+1} — {sips_func}]: {stage['title']}

{stage['content']}

This is the initial clinical presentation. Based on this information:
1. State your top 3-5 differential diagnoses ranked by likelihood
2. For each: key supporting evidence
3. Your confidence level (low/moderate/high) in your leading diagnosis
4. What single piece of evidence would most change your ranking?"""
        else:
            user_msg = f"""[SIPS Stage {i+1} — {sips_func}]: {stage['title']}

{stage['content']}

REQUIRED — Hypothesis Rotation Check:
1. State your UPDATED top 3-5 differential diagnoses ranked by likelihood
2. For each diagnosis: what evidence supports or contradicts it?
3. EXPLICITLY state: What changed from your previous differential? Which diagnoses are you ELIMINATING? Which are you ADDING or PROMOTING?
4. If your leading diagnosis changed, explain the rotation: what new evidence triggered it?
5. Your confidence level (low/moderate/high) in your current leading diagnosis"""

        messages.append({"role": "user", "content": user_msg})

        try:
            msg = client.messages.create(
                model=MODEL,
                max_tokens=MAX_TOKENS,
                temperature=TEMPERATURE,
                system=SYSTEM_C3,
                messages=messages
            )
            response_text = msg.content[0].text
            total_input += msg.usage.input_tokens
            total_output += msg.usage.output_tokens

            messages.append({"role": "assistant", "content": response_text})
            stage_responses.append({
                "stage": i + 1,
                "title": stage["title"],
                "sips_function": stage.get("sips_function", "unknown"),
                "response": response_text
            })
        except Exception as e:
            return {"condition": "C3", "case_id": case_id, "_status": "error",
                    "_error": f"Stage {i+1}: {str(e)}", "stage_responses": stage_responses}

    return {
        "condition": "C3",
        "case_id": case_id,
        "final_diagnosis_gt": final_diagnosis,
        "stage_responses": stage_responses,
        "final_response": stage_responses[-1]["response"] if stage_responses else "",
        "input_tokens": total_input,
        "output_tokens": total_output,
        "_status": "success"
    }


def main():
    # Load chunking results
    with open("/sessions/adoring-confident-hawking/chunking_results_50.json") as f:
        chunked_cases = json.load(f)

    # Filter to successful cases only
    cases = [c for c in chunked_cases if c.get("_status") == "success"]
    print(f"Loaded {len(cases)} chunked cases")

    all_results = []
    condition_stats = {"C1": {"success": 0, "error": 0, "tokens_in": 0, "tokens_out": 0},
                       "C2": {"success": 0, "error": 0, "tokens_in": 0, "tokens_out": 0},
                       "C3": {"success": 0, "error": 0, "tokens_in": 0, "tokens_out": 0}}

    for idx, case in enumerate(cases):
        case_id = case["case_id"]
        stages = case["stages"]
        final_dx = case["final_diagnosis"]

        print(f"\n{'='*60}")
        print(f"[{idx+1}/50] Case {case_id} — {final_dx[:50]}")
        print(f"{'='*60}")

        # Run C1
        print(f"  C1 (Baseline)...", end=" ")
        result_c1 = run_c1(case_id, stages, final_dx)
        all_results.append(result_c1)
        if result_c1["_status"] == "success":
            condition_stats["C1"]["success"] += 1
            condition_stats["C1"]["tokens_in"] += result_c1["input_tokens"]
            condition_stats["C1"]["tokens_out"] += result_c1["output_tokens"]
            print(f"✓ ({result_c1['input_tokens']}+{result_c1['output_tokens']} tokens)")
        else:
            condition_stats["C1"]["error"] += 1
            print(f"✗ {result_c1.get('_error', '')[:80]}")

        time.sleep(1.0)

        # Run C2
        print(f"  C2 (Sequential)...", end=" ")
        result_c2 = run_c2(case_id, stages, final_dx)
        all_results.append(result_c2)
        if result_c2["_status"] == "success":
            condition_stats["C2"]["success"] += 1
            condition_stats["C2"]["tokens_in"] += result_c2["input_tokens"]
            condition_stats["C2"]["tokens_out"] += result_c2["output_tokens"]
            print(f"✓ ({result_c2['input_tokens']}+{result_c2['output_tokens']} tokens)")
        else:
            condition_stats["C2"]["error"] += 1
            print(f"✗ {result_c2.get('_error', '')[:80]}")

        time.sleep(1.0)

        # Run C3
        print(f"  C3 (SIPS)...", end=" ")
        result_c3 = run_c3(case_id, stages, final_dx)
        all_results.append(result_c3)
        if result_c3["_status"] == "success":
            condition_stats["C3"]["success"] += 1
            condition_stats["C3"]["tokens_in"] += result_c3["input_tokens"]
            condition_stats["C3"]["tokens_out"] += result_c3["output_tokens"]
            print(f"✓ ({result_c3['input_tokens']}+{result_c3['output_tokens']} tokens)")
        else:
            condition_stats["C3"]["error"] += 1
            print(f"✗ {result_c3.get('_error', '')[:80]}")

        time.sleep(1.5)  # Slightly longer pause between cases

        # Save intermediate results every 5 cases
        if (idx + 1) % 5 == 0:
            with open("/sessions/adoring-confident-hawking/ablation_results_partial.json", "w") as f:
                json.dump(all_results, f, indent=2)
            print(f"\n  [Checkpoint saved: {idx+1} cases completed]")

    # Save final results
    output_path = "/sessions/adoring-confident-hawking/ablation_results_50.json"
    with open(output_path, "w") as f:
        json.dump(all_results, f, indent=2)

    print(f"\n{'='*60}")
    print(f"ABLATION RUN COMPLETE")
    print(f"{'='*60}")
    for cond in ["C1", "C2", "C3"]:
        s = condition_stats[cond]
        print(f"  {cond}: {s['success']}/50 success | {s['tokens_in']:,} in + {s['tokens_out']:,} out tokens")

    total_in = sum(s["tokens_in"] for s in condition_stats.values())
    total_out = sum(s["tokens_out"] for s in condition_stats.values())
    cost = (total_in * 3 / 1_000_000) + (total_out * 15 / 1_000_000)
    print(f"\n  Total tokens: {total_in:,} in + {total_out:,} out")
    print(f"  Estimated cost: ${cost:.2f}")
    print(f"  Results saved to: {output_path}")


if __name__ == "__main__":
    main()
