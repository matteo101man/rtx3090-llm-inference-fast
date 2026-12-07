"""Reproducible RTX 3090 benchmark harness for NInfer-3090 v0.24.0 and llama-cpp-dflash2."""

import json
import os
import subprocess
import sys
import time
import urllib.request

ROOT = os.environ.get("AIMODELS_ROOT", r"F:\AIModels")
PORT = int(os.environ.get("BENCH_PORT", "18088"))

CODE_PROMPT = (
    "Refactor this Python lock-free ring buffer class into a complete, production-ready "
    "C++20 template `SpscRingBuffer<T, Capacity>` with `std::atomic`, cache-line alignment "
    "`alignas(64)`, `try_push`, `try_pop`, `size_approx`, and a `main()` benchmark harness "
    "that verifies FIFO integrity across 1,000,000 items. Return only the full C++20 code.\n\n"
    "```python\n"
    "class Ring:\n"
    "    def __init__(self, cap): self.buf=[None]*cap; self.h=0; self.t=0; self.cap=cap\n"
    "    def push(self, x): self.buf[self.t%self.cap]=x; self.t+=1\n"
    "    def pop(self): v=self.buf[self.h%self.cap]; self.h+=1; return v\n"
    "```"
)

PROSE_PROMPT = (
    "Write a clear, detailed technical explanation of how FlashAttention reduces HBM memory traffic "
    "on NVIDIA Ampere GPUs using SRAM tiling and online softmax. Keep the explanation concise and structured."
)


def gpu_stats():
    out = subprocess.check_output(
        [
            "nvidia-smi",
            "--query-gpu=memory.used,memory.free,memory.total,temperature.gpu,power.draw",
            "--format=csv,noheader,nounits",
        ],
        text=True,
    ).strip()
    parts = [p.strip() for p in out.split(",")]
    return {
        "vram_used_mib": int(parts[0]),
        "vram_free_mib": int(parts[1]),
        "vram_total_mib": int(parts[2]),
        "temp_c": int(parts[3]),
        "power_w": float(parts[4]),
    }


def wait_health(proc, timeout_s=120):
    t0 = time.time()
    while time.time() - t0 < timeout_s:
        if proc.poll() is not None:
            raise RuntimeError(f"Server exited early with code {proc.returncode}")
        try:
            with urllib.request.urlopen(f"http://127.0.0.1:{PORT}/health", timeout=2) as r:
                if r.status == 200:
                    return r.read().decode("utf-8", "replace")
        except Exception:
            time.sleep(1)
    raise RuntimeError("Server did not respond on /health before timeout")


def run_prompts(model_id, extra_payload):
    results = {}
    prompts = [
        ("warmup", "Say hello in five words.", 32),
        ("code_1", CODE_PROMPT, 768),
        ("code_2", CODE_PROMPT, 768),
        ("prose_1", PROSE_PROMPT, 512),
    ]
    for name, prompt, max_tok in prompts:
        payload = {
            "model": model_id,
            "messages": [{"role": "user", "content": prompt}],
            "temperature": 0.0,
            "max_tokens": max_tok,
        }
        payload.update(extra_payload)
        req = urllib.request.Request(
            f"http://127.0.0.1:{PORT}/v1/chat/completions",
            data=json.dumps(payload).encode("utf-8"),
            headers={"Content-Type": "application/json"},
        )
        t0 = time.time()
        with urllib.request.urlopen(req, timeout=180) as r:
            res = json.loads(r.read().decode("utf-8"))
        wall_s = time.time() - t0
        timings = res.get("timings", {})
        results[name] = {
            "wall_s": round(wall_s, 3),
            "usage": res.get("usage", {}),
            "predicted_per_second": round(timings.get("predicted_per_second", 0.0), 2),
            "prompt_per_second": round(timings.get("prompt_per_second", 0.0), 2),
            "draft_n": timings.get("draft_n", 0),
            "draft_n_accepted": timings.get("draft_n_accepted", 0),
            "gpu": gpu_stats(),
        }
        print(
            f"  {name:8s}: {results[name]['predicted_per_second']:6.2f} tok/s | "
            f"draft {results[name]['draft_n_accepted']}/{results[name]['draft_n']} | "
            f"VRAM free {results[name]['gpu']['vram_free_mib']} MiB | "
            f"{results[name]['gpu']['power_w']:.1f} W",
            flush=True,
        )
    return results


def bench_inkling():
    print("\n=== Inkling-2-Mini-Unbound v3.1 + DFlash2 (llama-cpp-dflash2) ===")
    env = os.environ.copy()
    env["GGML_CUDA_GRAPH_OPT"] = "1"
    cmd = [
        os.path.join(ROOT, "engines", "llama-cpp-dflash2", "llama-server.exe"),
        "-m", os.path.join(ROOT, "models", "inkling-2-mini-unbound", "Inkling-2-Mini-Unbound-v3.1-Q4_K_M.gguf"),
        "--mmproj", os.path.join(ROOT, "models", "inkling-2-mini-unbound", "mmproj-Inkling-2-Mini-Q8_0.gguf"),
        "--spec-draft-model", os.path.join(ROOT, "models", "inkling-2-mini-unbound", "Inkling-2-Mini-DFlash2-Draft-Q4_K_M.gguf"),
        "--spec-type", "draft-dflash2",
        "--spec-draft-n-max", "7",
        "--spec-draft-n-min", "0",
        "--alias", "inkling-2-mini-unbound-v3.1",
        "--host", "127.0.0.1", "--port", str(PORT),
        "-ngl", "99", "-fa", "on", "-ctk", "q8_0", "-ctv", "q8_0",
        "-c", "131072", "-b", "512", "-ub", "512",
        "--jinja", "--temp", "0.0", "--top-p", "1.0", "--parallel", "1",
    ]
    proc = subprocess.Popen(cmd, env=env, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    try:
        wait_health(proc)
        return run_prompts("inkling-2-mini-unbound-v3.1", {"cache_prompt": False})
    finally:
        proc.terminate()
        proc.wait(timeout=15)


def bench_ninfer(label, profile_name, extra_args):
    print(f"\n=== Qwen3.8-27B {label} (NInfer-3090 v0.24.0) ===")
    cmd = [
        os.path.join(ROOT, "engines", "ninfer-3090", "ninfer-serve.exe"),
        os.path.join(ROOT, "models", "qwen38-27b-abliterated-ninfer", "swift_1_5_qwen3_8_27b.ninfer"),
        "--config", os.path.join(ROOT, "engines", "ninfer-3090", "profiles", profile_name),
        "--model-id", "qwen38-27b",
        "--host", "127.0.0.1", "--port", str(PORT),
        "--vision", "--vision-residency", "overlay",
        "--auto-host-cache", "--host-cache-reserve-mib", "8192", "--host-cache-max-mib", "4096",
        "--context-store", os.path.join(ROOT, ".cache", "ninfer-ctx"),
        "--context-store-max-gib", "16", "--context-store-idle-seconds", "10",
        "--kv-dtype", "rk4v4x12,int8x4",
        "--kv-value-means", "auto",
        "--reasoning-loop", "conclude",
        "--tolerant-tool-calls",
        "--fit-context", "32768",
    ] + extra_args
    proc = subprocess.Popen(cmd, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    try:
        wait_health(proc)
        return run_prompts("qwen38-27b", {"enable_thinking": False})
    finally:
        proc.terminate()
        proc.wait(timeout=15)


def main():
    targets = sys.argv[1:] or ["inkling", "dflash2", "mtp5"]
    summary = {}
    if "inkling" in targets:
        summary["inkling_dflash2"] = bench_inkling()
        time.sleep(3)
    if "dflash2" in targets:
        summary["qwen27b_dflash2"] = bench_ninfer(
            "DFlash2",
            "qwen38-27b-tuned-dflash2.json",
            ["--max-context", "188416", "--max-concurrency", "1", "--ngram-draft-tokens", "15"],
        )
        time.sleep(3)
    if "mtp5" in targets:
        summary["qwen27b_mtp5"] = bench_ninfer(
            "MTP-5",
            "qwen38-27b-tuned-mtp.json",
            ["--max-context", "262144", "--max-concurrency", "2", "--draft-tokens", "5"],
        )
    out_path = os.path.join(ROOT, ".cache", "tmp", "benchmark_summary.json")
    os.makedirs(os.path.dirname(out_path), exist_ok=True)
    with open(out_path, "w", encoding="utf-8") as f:
        json.dump(summary, f, indent=2)
    print(f"\nSaved benchmark summary to {out_path}")


if __name__ == "__main__":
    main()
