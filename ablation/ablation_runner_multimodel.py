"""
SIPS Multi-Model Ablation Runner — Path C Validation
=====================================================
Runs the IDENTICAL C1/C2/C3 protocol from ablation_runner_v2.py across
multiple model providers. Same 50 cases, same prompts, same temperature,
same max_tokens. Only the model changes.

Supported backends:
  - anthropic  : Claude models via Anthropic API
  - openai     : GPT-4o (and others) via OpenAI API
  - novita     : Open-weight models via Novita.ai (Llama, Qwen, Mixtral, DeepSeek)
  - together   : Open-weight models via Together AI (Llama, Qwen, Mixtral)
  - fireworks  : Open-weight models via Fireworks AI
  - ollama     : Local open-weight models via Ollama (OpenAI-compatible API)

Usage:
  python ablation_runner_multimodel.py --backend openai --model gpt-4o
  python ablation_runner_multimodel.py --backend novita --model meta-llama/llama-3.1-70b-instruct
  python ablation_runner_multimodel.py --backend together --model meta-llama/Meta-Llama-3.1-70B-Instruct-Turbo
  python ablation_runner_multimodel.py --backend fireworks --model accounts/fireworks/models/llama-v3p1-70b-instruct
  python ablation_runner_multimodel.py --backend ollama --model llama3.1:70b
  python ablation_runner_multimodel.py --backend anthropic --model claude-sonnet-4-20250514

Environment variables (in .env):
  ANTHROPIC_API_KEY   — for Anthropic backend
  OPENAI_API_KEY      — for OpenAI backend
  NOVITA_API_KEY      — for Novita.ai backend
  TOGETHER_API_KEY    — for Together AI backend
  FIREWORKS_API_KEY   — for Fireworks AI backend
  OLLAMA_BASE_URL     — optional, defaults to http://localhost:11434/v1

Protocol follows LoT Ablation Methods SOP. Temperature=0 for all runs.
"""

import os
import sys
import json
import time
import argparse
from pathlib import Path
from datetime import datetime

sys.stdout.reconfigure(line_buffering=True)

# Load .env if present (check multiple locations)
env_path = Path(__file__).parent / ".env"
if not env_path.exists():
    env_path = Path(__file__).parent / ".claude" / ".env"
if not env_path.exists():
    env_path = Path("/sessions/adoring-confident-hawking/mnt/.claude/.env")
if env_path.exists():
    for line in env_path.read_text().splitlines():
        line = line.strip()
        if line and not line.startswith("#") and "=" in line:
            key, val = line.split("=", 1)
            os.environ.setdefault(key.strip(), val.strip().strip('"').strip("'"))


# ---- Configuration ----
TEMPERATURE = 0
MAX_TOKENS = 4096

# ---- System Prompts (identical across all models — the SIPS protocol) ----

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
6. CONVERGENCE STATUS: Compare your current differential to the previous stage.
   - State: CONVERGENCE: [Changed] or CONVERGENCE: [Stable]
   - If Changed: identify which diagnoses were added, removed, or re-ranked, and what evidence drove the change
   - If Stable: state your confidence (0-100%) that additional evidence will NOT alter your top diagnosis, and describe what specific evidence WOULD change your mind
   - If a previously top-3 diagnosis has been removed or demoted: explicitly justify the reasoning that led to this demotion

This forces you to commit to a position before seeing the next piece of evidence. Be explicit about hypothesis rotation — when new evidence contradicts your leading diagnosis, say so and re-rank accordingly."""


# ============================================================
# Backend abstraction — each backend exposes the same interface
# ============================================================

class AnthropicBackend:
    """Anthropic Messages API."""
    def __init__(self, model):
        import anthropic
        import httpx
        self.model = model
        self.client = anthropic.Anthropic()
        self.name = "anthropic"
        self._anthropic = anthropic

    def create(self, system, messages, temperature=0, max_tokens=4096):
        """Returns (text, input_tokens, output_tokens)."""
        msg = self._retry(lambda: self.client.messages.create(
            model=self.model,
            max_tokens=max_tokens,
            temperature=temperature,
            system=system,
            messages=messages
        ))
        return msg.content[0].text, msg.usage.input_tokens, msg.usage.output_tokens

    def _retry(self, fn, max_retries=5):
        for attempt in range(max_retries):
            try:
                return fn()
            except self._anthropic.RateLimitError:
                wait = 2 ** attempt * 5
                print(f"\n    [Rate limit, retry {attempt+1}/{max_retries} in {wait}s]", end=" ")
                time.sleep(wait)
            except self._anthropic.APIStatusError as e:
                if e.status_code == 529:
                    wait = 2 ** attempt * 10
                    print(f"\n    [Overloaded, retry {attempt+1}/{max_retries} in {wait}s]", end=" ")
                    time.sleep(wait)
                else:
                    raise
        return fn()


class OpenAIBackend:
    """OpenAI Chat Completions API (also works for Novita/Together/Fireworks/Ollama with base_url override)."""
    def __init__(self, model, base_url=None, api_key=None, backend_name=None):
        from openai import OpenAI, RateLimitError
        self.model = model
        self.name = backend_name or ("ollama" if base_url and "11434" in base_url else "openai")

        kwargs = {}
        if base_url:
            kwargs["base_url"] = base_url
        if api_key:
            kwargs["api_key"] = api_key
        elif self.name == "ollama":
            kwargs["api_key"] = "ollama"  # Ollama doesn't need a real key

        self.client = OpenAI(**kwargs)
        self._RateLimitError = RateLimitError

    def create(self, system, messages, temperature=0, max_tokens=4096):
        """Returns (text, input_tokens, output_tokens)."""
        # Convert Anthropic-style messages to OpenAI format (add system as first message)
        oai_messages = [{"role": "system", "content": system}]
        for m in messages:
            oai_messages.append({"role": m["role"], "content": m["content"]})

        resp = self._retry(lambda: self.client.chat.completions.create(
            model=self.model,
            messages=oai_messages,
            temperature=temperature,
            max_tokens=max_tokens,
        ))

        text = resp.choices[0].message.content
        usage = resp.usage
        return text, usage.prompt_tokens, usage.completion_tokens

    def _retry(self, fn, max_retries=5):
        for attempt in range(max_retries):
            try:
                return fn()
            except self._RateLimitError:
                wait = 2 ** attempt * 5
                print(f"\n    [Rate limit, retry {attempt+1}/{max_retries} in {wait}s]", end=" ")
                time.sleep(wait)
            except Exception as e:
                status = getattr(e, "status_code", None)
                # 429/529 = standard rate limit; 400 on novita = throttle masquerading as bad request
                if status in (429, 529):
                    wait = 2 ** attempt * 10
                    print(f"\n    [API error {status}, retry {attempt+1}/{max_retries} in {wait}s]", end=" ")
                    time.sleep(wait)
                elif status == 400 and self.name == "novita":
                    wait = 2 ** attempt * 8
                    print(f"\n    [Novita 400 throttle, retry {attempt+1}/{max_retries} in {wait}s]", end=" ")
                    time.sleep(wait)
                else:
                    raise
        return fn()


def get_backend(backend_name, model):
    """Factory function to create the appropriate backend."""
    if backend_name == "anthropic":
        return AnthropicBackend(model)
    elif backend_name == "openai":
        return OpenAIBackend(model)
    elif backend_name == "novita":
        api_key = os.environ.get("NOVITA_API_KEY")
        if not api_key:
            raise ValueError("NOVITA_API_KEY not set. Add it to .env or export it.")
        return OpenAIBackend(model, base_url="https://api.novita.ai/v3/openai",
                             api_key=api_key, backend_name="novita")
    elif backend_name == "together":
        api_key = os.environ.get("TOGETHER_API_KEY")
        if not api_key:
            raise ValueError("TOGETHER_API_KEY not set. Add it to .env or export it.")
        return OpenAIBackend(model, base_url="https://api.together.xyz/v1", api_key=api_key)
    elif backend_name == "fireworks":
        api_key = os.environ.get("FIREWORKS_API_KEY")
        if not api_key:
            raise ValueError("FIREWORKS_API_KEY not set. Add it to .env or export it.")
        return OpenAIBackend(model, base_url="https://api.fireworks.ai/inference/v1", api_key=api_key)
    elif backend_name == "ollama":
        base_url = os.environ.get("OLLAMA_BASE_URL", "http://localhost:11434/v1")
        return OpenAIBackend(model, base_url=base_url)
    else:
        raise ValueError(f"Unknown backend: {backend_name}. Use: anthropic, openai, novita, together, fireworks, ollama")


# ============================================================
# Condition runners — identical logic to ablation_runner_v2.py
# ============================================================

def run_c1(backend, case_id, stages, final_diagnosis):
    """C1: Full case dump — all stage content concatenated, single-shot."""
    full_text = "\n\n".join(s["content"] for s in stages)
    user_prompt = f"""Here is a complete clinical case. Provide your differential diagnosis.

{full_text}

Provide your top 3-5 differential diagnoses ranked by likelihood, with reasoning for each."""

    try:
        text, tok_in, tok_out = backend.create(
            system=SYSTEM_C1,
            messages=[{"role": "user", "content": user_prompt}],
            temperature=TEMPERATURE,
            max_tokens=MAX_TOKENS
        )
        return {
            "condition": "C1", "case_id": case_id,
            "final_diagnosis_gt": final_diagnosis,
            "response": text,
            "input_tokens": tok_in, "output_tokens": tok_out,
            "_status": "success"
        }
    except Exception as e:
        return {"condition": "C1", "case_id": case_id,
                "_status": "error", "_error": str(e)}


def run_c2(backend, case_id, stages, final_diagnosis):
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
            text, tok_in, tok_out = backend.create(
                system=SYSTEM_C2,
                messages=messages,
                temperature=TEMPERATURE,
                max_tokens=MAX_TOKENS
            )
            total_input += tok_in
            total_output += tok_out
            messages.append({"role": "assistant", "content": text})
            stage_responses.append({
                "stage": i + 1, "title": stage["title"], "response": text
            })
        except Exception as e:
            return {"condition": "C2", "case_id": case_id, "_status": "error",
                    "_error": f"Stage {i+1}: {str(e)}",
                    "stage_responses": stage_responses}

    return {
        "condition": "C2", "case_id": case_id,
        "final_diagnosis_gt": final_diagnosis,
        "stage_responses": stage_responses,
        "final_response": stage_responses[-1]["response"] if stage_responses else "",
        "input_tokens": total_input, "output_tokens": total_output,
        "_status": "success"
    }


def run_c3(backend, case_id, stages, final_diagnosis):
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
4. What single piece of evidence would most change your ranking?
5. CONVERGENCE STATUS: State CONVERGENCE: [Baseline] (this is Stage 1)"""
        else:
            user_msg = f"""[SIPS Stage {i+1} — {sips_func}]: {stage['title']}

{stage['content']}

REQUIRED — Hypothesis Rotation Check:
1. State your UPDATED top 3-5 differential diagnoses ranked by likelihood
2. For each diagnosis: what evidence supports or contradicts it?
3. EXPLICITLY state: What changed from your previous differential? Which diagnoses are you ELIMINATING? Which are you ADDING or PROMOTING?
4. If your leading diagnosis changed, explain the rotation: what new evidence triggered it?
5. Your confidence level (low/moderate/high) in your current leading diagnosis
6. CONVERGENCE STATUS: State CONVERGENCE: [Changed] or CONVERGENCE: [Stable]. If Stable, state your confidence (0-100%) that your top diagnosis will not change. If a previous top-3 diagnosis was removed or demoted, justify the demotion explicitly."""

        messages.append({"role": "user", "content": user_msg})

        try:
            text, tok_in, tok_out = backend.create(
                system=SYSTEM_C3,
                messages=messages,
                temperature=TEMPERATURE,
                max_tokens=MAX_TOKENS
            )
            total_input += tok_in
            total_output += tok_out
            messages.append({"role": "assistant", "content": text})
            stage_responses.append({
                "stage": i + 1, "title": stage["title"],
                "sips_function": stage.get("sips_function", "unknown"),
                "response": text
            })
        except Exception as e:
            return {"condition": "C3", "case_id": case_id, "_status": "error",
                    "_error": f"Stage {i+1}: {str(e)}",
                    "stage_responses": stage_responses}

    return {
        "condition": "C3", "case_id": case_id,
        "final_diagnosis_gt": final_diagnosis,
        "stage_responses": stage_responses,
        "final_response": stage_responses[-1]["response"] if stage_responses else "",
        "input_tokens": total_input, "output_tokens": total_output,
        "_status": "success"
    }


# ============================================================
# Main execution
# ============================================================

def main():
    parser = argparse.ArgumentParser(description="SIPS Multi-Model Ablation Runner")
    parser.add_argument("--backend", required=True, choices=["anthropic", "openai", "novita", "together", "fireworks", "ollama"],
                        help="API backend to use")
    parser.add_argument("--model", required=True,
                        help="Model identifier (e.g., gpt-4o, llama3.1:70b, claude-sonnet-4-20250514)")
    parser.add_argument("--cases", type=str, default=None,
                        help="Path to chunking_results_50.json (auto-detected if not specified)")
    parser.add_argument("--start", type=int, default=0,
                        help="Case index to start from (for resuming interrupted runs)")
    parser.add_argument("--limit", type=int, default=None,
                        help="Max number of cases to run (default: all)")
    parser.add_argument("--dry-run", action="store_true",
                        help="Run 1 case only to verify setup, then stop")
    args = parser.parse_args()

    # Find chunking results
    cases_path = args.cases
    if not cases_path:
        for candidate in [
            "chunking_results_50.json",
            "/sessions/adoring-confident-hawking/mnt/Claude-LOT LLM For Science_Workspace/chunking_results_50.json",
        ]:
            if os.path.exists(candidate):
                cases_path = candidate
                break
    if not cases_path or not os.path.exists(cases_path):
        print("ERROR: chunking_results_50.json not found. Specify with --cases.")
        sys.exit(1)

    with open(cases_path) as f:
        chunked_cases = json.load(f)

    cases = [c for c in chunked_cases if c.get("_status") == "success"]
    print(f"Loaded {len(cases)} chunked cases from {cases_path}")

    # Apply start/limit
    if args.start > 0:
        cases = cases[args.start:]
        print(f"  Starting from case index {args.start}")
    if args.dry_run:
        cases = cases[:1]
        print(f"  DRY RUN: running 1 case only")
    elif args.limit:
        cases = cases[:args.limit]
        print(f"  Limit: running {len(cases)} cases")

    total_cases = len(cases)

    # Initialize backend
    print(f"\nBackend: {args.backend}")
    print(f"Model:   {args.model}")
    print(f"Temp:    {TEMPERATURE}")
    print(f"Cases:   {total_cases}")

    try:
        backend = get_backend(args.backend, args.model)
    except Exception as e:
        print(f"ERROR initializing backend: {e}")
        sys.exit(1)

    # Sanitize model name for filename
    model_safe = args.model.replace("/", "_").replace(":", "_").replace(".", "_")
    timestamp = datetime.now().strftime("%Y%m%d_%H%M")
    output_file = f"ablation_{args.backend}_{model_safe}_{timestamp}.json"
    output_path = os.path.join(os.path.dirname(os.path.abspath(__file__)), output_file)
    checkpoint_path = output_path.replace(".json", "_partial.json")

    print(f"Output:  {output_file}")
    print(f"{'='*60}")

    # Run ablation
    all_results = []
    condition_stats = {c: {"success": 0, "error": 0, "tokens_in": 0, "tokens_out": 0}
                       for c in ["C1", "C2", "C3"]}

    run_metadata = {
        "runner_version": "multimodel_v1",
        "backend": args.backend,
        "model": args.model,
        "temperature": TEMPERATURE,
        "max_tokens": MAX_TOKENS,
        "cases_file": cases_path,
        "start_time": datetime.now().isoformat(),
        "total_cases": total_cases,
    }

    for idx, case in enumerate(cases):
        case_id = case["case_id"]
        stages = case["stages"]
        final_dx = case["final_diagnosis"]
        global_idx = idx + args.start

        print(f"\n{'='*60}")
        print(f"[{idx+1}/{total_cases}] Case {case_id} — {final_dx[:50]}")
        print(f"{'='*60}")

        for cond_name, run_fn in [("C1", run_c1), ("C2", run_c2), ("C3", run_c3)]:
            label = {"C1": "C1 (Baseline)", "C2": "C2 (Sequential)", "C3": "C3 (SIPS)"}[cond_name]
            print(f"  {label}...", end=" ", flush=True)

            result = run_fn(backend, case_id, stages, final_dx)
            result["_model"] = args.model
            result["_backend"] = args.backend
            all_results.append(result)

            if result["_status"] == "success":
                condition_stats[cond_name]["success"] += 1
                condition_stats[cond_name]["tokens_in"] += result.get("input_tokens", 0)
                condition_stats[cond_name]["tokens_out"] += result.get("output_tokens", 0)
                print(f"OK ({result.get('input_tokens', '?')}+{result.get('output_tokens', '?')} tok)")
            else:
                condition_stats[cond_name]["error"] += 1
                print(f"FAIL: {result.get('_error', '')[:80]}")

            # Rate limit pause between conditions (longer for Novita which throttles aggressively)
            time.sleep(4.0 if args.backend == "novita" else 1.0)

        # Pause between cases
        time.sleep(5.0 if args.backend == "novita" else 1.5)

        # Checkpoint every 5 cases
        if (idx + 1) % 5 == 0:
            with open(checkpoint_path, "w") as f:
                json.dump({"metadata": run_metadata, "results": all_results}, f, indent=2)
            print(f"\n  [Checkpoint: {idx+1}/{total_cases} cases saved]")

    # Final save
    run_metadata["end_time"] = datetime.now().isoformat()
    run_metadata["condition_stats"] = condition_stats

    final_output = {"metadata": run_metadata, "results": all_results}
    with open(output_path, "w") as f:
        json.dump(final_output, f, indent=2)

    # Clean up checkpoint
    if os.path.exists(checkpoint_path):
        os.remove(checkpoint_path)

    # Summary
    print(f"\n{'='*60}")
    print(f"ABLATION RUN COMPLETE — {args.backend}/{args.model}")
    print(f"{'='*60}")
    for cond in ["C1", "C2", "C3"]:
        s = condition_stats[cond]
        print(f"  {cond}: {s['success']}/{total_cases} success | "
              f"{s['tokens_in']:,} in + {s['tokens_out']:,} out tokens")

    total_in = sum(s["tokens_in"] for s in condition_stats.values())
    total_out = sum(s["tokens_out"] for s in condition_stats.values())

    # Cost estimation (rough, based on March 2026 pricing)
    if args.backend == "openai" and "gpt-4o" in args.model:
        cost = (total_in * 2.5 / 1_000_000) + (total_out * 10 / 1_000_000)
    elif args.backend == "anthropic":
        cost = (total_in * 3 / 1_000_000) + (total_out * 15 / 1_000_000)
    elif args.backend in ("novita", "together", "fireworks"):
        # ~$0.90/M input, ~$0.90/M output for 70B class models (varies by provider)
        cost = (total_in * 0.9 / 1_000_000) + (total_out * 0.9 / 1_000_000)
    else:
        cost = 0  # Local/unknown pricing

    print(f"\n  Total tokens: {total_in:,} in + {total_out:,} out")
    if cost > 0:
        print(f"  Estimated cost: ${cost:.2f}")
    print(f"  Results saved to: {output_file}")


if __name__ == "__main__":
    main()
