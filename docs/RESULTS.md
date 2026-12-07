# Complete Benchmark Results (RTX 3090 24 GB)

Date: `2026-12-06`  
GPU: NVIDIA GeForce RTX 3090 (`24,576 MiB` VRAM, stock `350 W` power limit, Windows 11 x64)  
Sampling: Greedy (`temperature = 0.0`) for exact reproducibility.

---

## 1. Benchmark Prompts

1. **C++20 Code (`768` output tokens):** Refactor a Python ring buffer into a C++20 `SpscRingBuffer<T, Capacity>` template using `std::atomic`, `alignas(64)`, and a 1,000,000-item FIFO test harness.
2. **Technical Prose (`512` output tokens):** Explain how FlashAttention reduces HBM memory traffic on NVIDIA Ampere GPUs using SRAM tiling and online softmax.

See [scripts/benchmark_rtx3090.py](../scripts/benchmark_rtx3090.py) for the exact prompt strings and request payloads.

---

## 2. Qwen3.8-27B on NInfer-3090 `v0.24.0-rtx3090+c43308f50`

Shared flags for both modes:
- `--kv-dtype rk4v4x12,int8x4`
- `--kv-value-means auto`
- `--vision --vision-residency overlay`
- `--hot-embedding-rows 8192` (`21 MiB` VRAM, `644 MiB` pinned RAM, `+622 MiB` VRAM freed for KV)
- `--auto-host-cache --host-cache-reserve-mib 8192 --host-cache-max-mib 4096`
- `--context-store` (16 GiB NVMe cap)
- `--reasoning-loop conclude --tolerant-tool-calls`

### Mode A: DFlash2 (`187,392` Context, `draft-tokens=7`, `ngram-draft-tokens=15`, 1 Lane)

| Run | Prompt Tokens (Cached) | Output Tokens | Prefill Speed | TTFT | Decode Speed | Draft Acceptance | GPU Temp / Power |
|---|---:|---:|---:|---:|---:|---|---:|
| `code_1` (`thinking=off`) | `188` (`0`) | `768` | `604.5 tok/s` | `340 ms` | **181.7 tok/s** | `634/955` (`66.4%`) + n-gram `17/45` (`37.8%`) | `61 °C` / `348.5 W` |
| `code_2` (`thinking=off`) | `188` (`179`) | `768` | `188.3 tok/s` | `72 ms` | **182.1 tok/s** | `634/955` (`66.4%`) + n-gram `17/45` (`37.8%`) | `62 °C` / `349.3 W` |
| `prose_1` (`thinking=off`) | `49` (`0`) | `512` | `374.6 tok/s` | `226 ms` | **95.2 tok/s** | `340/1187` (`28.6%`) | `63 °C` / `349.1 W` |

- Engine reported KV capacity: `187,392` tokens (`2,928` pages), `1.12 GiB` free VRAM.

### Mode B: MTP-5 (`262,144` Context, `draft-tokens=5`, 2 Concurrent Lanes)

| Run | Prompt Tokens (Cached) | Output Tokens | Prefill Speed | TTFT | Decode Speed | Draft Acceptance | GPU Temp / Power |
|---|---:|---:|---:|---:|---:|---|---:|
| `code_1` (`thinking=off`) | `188` (`0`) | `768` | `848.4 tok/s` | `252 ms` | **155.3 tok/s** | `601/823` (`73.0%`) | `63 °C` / `348.6 W` |
| `code_2` (`thinking=off`) | `188` (`179`) | `768` | `179.1 tok/s` | `51 ms` | **153.6 tok/s** | `601/823` (`73.0%`) | `64 °C` / `349.2 W` |
| `prose_1` (`thinking=off`) | `49` (`0`) | `512` | `332.5 tok/s` | `163 ms` | **87.1 tok/s** | `346/820` (`42.2%`) | `64 °C` / `347.5 W` |

- Engine reported KV capacity: `262,144` tokens (`4,096` active pages), `1.11 GiB` free VRAM.

### Controlled A/B Test: Uniform `rk4v4` vs. Mixed `rk4v4x12,int8x4` (`thinking=on`, C++20 Prompt)

| Mode | Uniform `rk4v4` | Mixed `rk4v4x12,int8x4` | Speed Change | Free VRAM |
|---|---:|---:|---:|---:|
| Qwen3.8-27B DFlash2 (`187K` ctx) | `134.5 tok/s` | **140.4–140.6 tok/s** | **+4.5%** | `1.18 GiB` |
| Qwen3.8-27B MTP-5 (`262K` ctx) | `88.3 tok/s` | **99.2–99.8 tok/s** | **+11.9%** | `1.18 GiB` |

---

## 3. Inkling-2-Mini-Unbound v3.1 on `llama-cpp-dflash2` (`ee467158`, `sm_86`)

Shared flags:
- `-ngl 99 -fa on -ctk q8_0 -ctv q8_0 -c 131072 -b 512 -ub 512 --parallel 1`
- Vision projector: `mmproj-Inkling-2-Mini-Q8_0.gguf`
- Environment: `GGML_CUDA_GRAPH_OPT=1`

### Baseline (No Speculative Draft Model)

| Run | KV Format | Decode Speed | Free VRAM |
|---|---|---:|---:|
| C++20 code (`q8_0` KV) | Full `q8_0` | `73.91 avg / 74.41 peak tok/s` | `2.65 GiB` |
| C++20 code (`q4_0` KV) | `q4_0` | `74.88 peak tok/s` | `> 3.5 GiB` |

### With Lossless DFlash2 Draft (`Inkling-2-Mini-DFlash2-Draft-Q4_K_M.gguf`, `block_size=8`, `n_max=7`)

| Run | Prompt Tokens | Output Tokens | Prefill Speed | Decode Speed | Draft Acceptance (Mean Block) | Free VRAM | GPU Temp / Power |
|---|---:|---:|---:|---:|---|---:|---:|
| `code_1` | `226` | `768` | `660.8 tok/s` | **93.68 tok/s** | `561/1439` (`39.0%`, `3.72` tok/step) | `1,115 MiB` | `64 °C` / `347.9 W` |
| `code_2` | `226` | `768` | `839.4 tok/s` | **93.17 tok/s** | `561/1439` (`39.0%`, `3.72` tok/step) | `1,087 MiB` | `63 °C` / `342.9 W` |
| `prose_1` | `56` | `512` | `289.9 tok/s` | **79.27 tok/s** | `347/1129` (`30.7%`, `3.13` tok/step) | `1,103 MiB` | `64 °C` / `342.6 W` |

- Net lossless speedup on C++20 code: **+26.4%** (`73.91 → 93.43 avg / 93.68 peak tok/s`).
- Note on draft alignment: `Inkling-2-Mini-Unbound v3.1` is a fine-tuned variant paired with the base `Inkling-2-Mini` DFlash2 draft model. Acceptance stays lossless (`0.0 KL`) but averages `39.0%` on code rather than the higher acceptance seen on the unedited base checkpoint.
