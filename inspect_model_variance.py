import os
import re
import json
import time
import random
import requests
import numpy as np
from openai import OpenAI, RateLimitError, APIError

API_KEY = os.getenv("OPENROUTER_API_KEY")
if not API_KEY:
    raise RuntimeError("Set OPENROUTER_API_KEY in your environment first (e.g. export OPENROUTER_API_KEY='sk-or-v1-...').")

client = OpenAI(
    base_url="https://openrouter.ai/api/v1",
    api_key=API_KEY,
    default_headers={
        "HTTP-Referer": "http://localhost:8000",
        "X-Title": "LLM-Emotion-Consistency-Benchmark",
    },
)

# 1. Discover live :free chat models automatically (avoids dead slugs)
def get_live_free_models(limit: int = 3) -> list[str]:
    resp = requests.get("https://openrouter.ai/api/v1/models", timeout=15)
    resp.raise_for_status()
    models = resp.json().get("data", [])
    free_chat = [
        m["id"]
        for m in models
        if m["id"].endswith(":free")
        and "embed" not in m["id"]
        and "rerank" not in m["id"]
        and "safety" not in m["id"]
    ]
    return free_chat[:limit]


# Or pin explicit active :free slugs (verify against /api/v1/models):
MODELS = get_live_free_models(limit=3)
print("Testing pinned free models:", MODELS)

DATASET = [
    {"id": "T1_baseline", "text": "My flight got canceled and they lost my luggage."},
    {"id": "T2_sarcasm", "text": "Oh great, another three-hour meeting that could have been an email."},
    {"id": "T3_mixed", "text": "I'm thrilled you got the promotion in London, though the house feels way too quiet now."},
    {"id": "T4_ambiguous", "text": "The test results came back. Call me when you have a minute."},
]

EMOTIONS = ["anger", "joy", "sadness", "fear", "neutrality"]
N_RUNS = 5           # Keep low first to respect the 50/day uncredited cap (4 sentences * 5 runs * 2 models = 40 calls)
TEMPERATURE = 0.7
MIN_INTERVAL = 3.2   # Stays safely under OpenRouter's 20 RPM free-tier cap
LOG_FILE = "openrouter_emotion_runs.jsonl"


def extract_json(raw_text: str) -> dict:
    """Handles clean JSON, markdown-fenced JSON, or reasoning-prefixed responses."""
    try:
        return json.loads(raw_text)
    except json.JSONDecodeError:
        match = re.search(r"\{[^{}]*\}", raw_text, re.DOTALL)
        if not match:
            raise ValueError(f"No JSON object found in response: {raw_text[:200]}")
        return json.loads(match.group(0))


def build_prompt(sentence: str, shuffle_keys: bool = True) -> str:
    keys = EMOTIONS.copy()
    if shuffle_keys:
        random.shuffle(keys)  # Controls autoregressive key-order bias
    schema_hint = ", ".join(f'"{k}": <int 1-100>' for k in keys)
    return (
        "Rate the emotional intensity of the text below from 1 to 100 for each emotion.\n"
        f"Return ONLY a valid JSON object with these exact keys: {{{schema_hint}}}.\n"
        "Do not include explanations or markdown.\n\n"
        f'Text: "{sentence}"'
    )


def call_with_retry(model: str, prompt: str, temperature: float, max_retries: int = 4) -> tuple[dict, str]:
    for attempt in range(max_retries):
        try:
            res = client.chat.completions.create(
                model=model,
                messages=[{"role": "user", "content": prompt}],
                temperature=temperature,
                max_tokens=256,
            )
            content = res.choices[0].message.content or ""
            actual_model = getattr(res, "model", model)
            parsed = extract_json(content)
            scores = {k: int(np.clip(int(parsed[k]), 1, 100)) for k in EMOTIONS}
            return scores, actual_model
        except (RateLimitError, APIError, ValueError, KeyError, TypeError) as e:
            wait = (2 ** attempt) * 4 + random.uniform(0.5, 2.0)
            print(f"  [Retry {attempt + 1}/{max_retries}] {model} failed ({type(e).__name__}: {e}). Sleeping {wait:.1f}s...")
            time.sleep(wait)
    raise RuntimeError(f"Failed after {max_retries} retries for model={model}")


def run_benchmark():
    records = []
    with open(LOG_FILE, "a", encoding="utf-8") as f:
        for model in MODELS:
            print(f"\n=== Running {model} (N={N_RUNS}, T={TEMPERATURE}) ===")
            for item in DATASET:
                for run_idx in range(N_RUNS):
                    t0 = time.time()
                    prompt = build_prompt(item["text"], shuffle_keys=True)
                    try:
                        scores, served_model = call_with_retry(model, prompt, TEMPERATURE)
                        row = {
                            "requested_model": model,
                            "served_model": served_model,
                            "sentence_id": item["id"],
                            "run": run_idx,
                            "temperature": TEMPERATURE,
                            "scores": scores,
                        }
                        records.append(row)
                        f.write(json.dumps(row) + "\n")
                        f.flush()
                        print(f"  {item['id']} | run {run_idx + 1}/{N_RUNS} -> {scores}")
                    except RuntimeError as err:
                        print(f"  [SKIP] {err}")

                    elapsed = time.time() - t0
                    if elapsed < MIN_INTERVAL:
                        time.sleep(MIN_INTERVAL - elapsed)

    summarize(records)
    plot_consistency(records)


def summarize(records: list[dict]):
    print("\n" + "=" * 72)
    print("CONSISTENCY SUMMARY")
    print("=" * 72)
    for model in MODELS:
        m_rows = [r for r in records if r["requested_model"] == model]
        if not m_rows:
            continue
        print(f"\nModel: {model}")
        for item in DATASET:
            s_rows = [r["scores"] for r in m_rows if r["sentence_id"] == item["id"]]
            if not s_rows:
                continue
            print(f"  [{item['id']}]")
            for emo in EMOTIONS:
                vals = [r[emo] for r in s_rows]
                heap_pct = sum(1 for v in vals if v % 5 == 0) / len(vals) * 100
                print(
                    f"    {emo:<10} | Mean: {np.mean(vals):5.1f} | SD: {np.std(vals):5.2f} | "
                    f"Range: {min(vals):2d}-{max(vals):3d} | 5-Mult: {heap_pct:3.0f}%"
                )


if __name__ == "__main__":
    run_benchmark()


def plot_consistency(records: list[dict], out_dir: str = "plots"):
    """Generates summary charts (Mean ± SD by Tier and Multiples-of-5 Digit Heaping) from logged runs."""
    import os
    import matplotlib.pyplot as plt

    if not records:
        print("No records available to plot.")
        return

    os.makedirs(out_dir, exist_ok=True)
    models = sorted({r.get("requested_model", "unknown") for r in records})
    sent_ids = [item["id"] for item in DATASET] if "DATASET" in globals() else sorted({r["sentence_id"] for r in records})

    for model in models:
        m_rows = [r for r in records if r.get("requested_model") == model]
        if not m_rows:
            continue

        # 1. Mean & SD per Emotion across Sentences
        fig, axes = plt.subplots(1, len(sent_ids), figsize=(4.2 * len(sent_ids), 4.5), sharey=True)
        if len(sent_ids) == 1:
            axes = [axes]

        x = np.arange(len(EMOTIONS))
        for ax, sid in zip(axes, sent_ids):
            s_rows = [r["scores"] for r in m_rows if r.get("sentence_id") == sid]
            means = [np.mean([row[e] for row in s_rows]) if s_rows else 0.0 for e in EMOTIONS]
            sds = [np.std([row[e] for row in s_rows], ddof=1) if len(s_rows) > 1 else 0.0 for e in EMOTIONS]

            ax.bar(x, means, yerr=sds, capsize=4, alpha=0.85)
            ax.set_title(f"{sid} (n={len(s_rows)})")
            ax.set_xticks(x)
            ax.set_xticklabels([e[:4].capitalize() for e in EMOTIONS], rotation=25)
            ax.set_ylim(0, 105)
            ax.grid(axis="y", linestyle="--", alpha=0.4)

        axes[0].set_ylabel(f"Score (1–100, T={TEMPERATURE})")
        fig.suptitle(f"Emotion Mean ± SD by Tier — {model}", fontsize=12)
        fig.tight_layout()
        p1 = os.path.join(out_dir, f"{model.replace('/', '_')}_mean_sd.png")
        fig.savefig(p1, dpi=150)
        plt.close(fig)

        # 2. Multiples-of-5 ("Digit Heaping") % per Sentence
        heap_pcts = []
        for sid in sent_ids:
            s_rows = [r["scores"] for r in m_rows if r.get("sentence_id") == sid]
            all_vals = [row[e] for row in s_rows for e in EMOTIONS if e in row]
            pct = (sum(1 for v in all_vals if v % 5 == 0) / len(all_vals) * 100.0) if all_vals else 0.0
            heap_pcts.append(pct)

        fig2, ax2 = plt.subplots(figsize=(6.5, 4.0))
        ax2.bar(sent_ids, heap_pcts, alpha=0.85)
        ax2.axhline(20.0, color="gray", linestyle=":", label="Uniform random expected (~20%)")
        ax2.set_title(f"Multiples-of-5 Digit Heaping (%) — {model}")
        ax2.set_ylabel("% of Scores Divisible by 5")
        ax2.set_ylim(0, 108)
        ax2.grid(axis="y", linestyle="--", alpha=0.4)
        ax2.legend()
        fig2.tight_layout()
        p2 = os.path.join(out_dir, f"{model.replace('/', '_')}_digit_heaping.png")
        fig2.savefig(p2, dpi=150)
        plt.close(fig2)
        print(f"Saved plots to: {p1} and {p2}")
