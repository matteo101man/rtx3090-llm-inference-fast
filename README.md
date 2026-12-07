# RTX 3090 Local LLM Inference: Benchmarks, Tuning, and Formal Proofs

This repository contains the configuration files, launcher scripts, benchmark harness, and Lean 4 proofs for local LLM inference on one NVIDIA GeForce RTX 3090 (24 GB VRAM).

All tests run at the stock `350 W` GPU power limit on Windows 11 with CUDA 12.x (`sm_86`). Every speed gain in this repository keeps the exact output distribution of the target model (`0.0 KL` speculative rejection sampling) or improves KV cache precision.

---

## Measured Results (RTX 3090, 24 GB VRAM, 350 W)

| Model and Mode | Engine | Max Context | KV Cache Format | C++20 Code (`768` tok, `thinking=off`) | Technical Prose (`512` tok, `thinking=off`) | Draft Accept Rate | Free VRAM (Loaded) | Output Integrity |
|---|---|---:|---|---:|---:|---|---:|---|
| **Qwen3.8-27B DFlash2** (`+ngram 15`, NVMe cache) | [NInfer-3090 v0.24.0](https://github.com/ashalliants/ninfer-3090/releases/tag/v0.24.0-rtx3090) | **187,392** | `rk4v4x12,int8x4` + mean-centered | **181.7–182.1 tok/s** | **95.2 tok/s** | `66.4%` code, `28.6%` prose | `1.12 GiB` | `0.0 KL` + top 4 layers INT8 |
| **Qwen3.8-27B MTP-5** (`--draft-tokens 5`, 2 lanes) | [NInfer-3090 v0.24.0](https://github.com/ashalliants/ninfer-3090/releases/tag/v0.24.0-rtx3090) | **262,144** | `rk4v4x12,int8x4` + mean-centered | **153.6–155.3 tok/s** | **87.1 tok/s** | `73.0%` code, `42.2%` prose | `1.11 GiB` | `0.0 KL` + top 4 layers INT8 |
| **Inkling-2-Mini-Unbound v3.1 + DFlash2** (`n_max=7`) | [llama.cpp `ee467158`](https://github.com/ggml-org/llama.cpp) (`sm_86` build) | **131,072** | Full `q8_0` | **93.2–93.7 tok/s** (`+26.4%` vs no draft) | **79.3 tok/s** | `39.0%` code, `30.7%` prose | `1.09 GiB` | `0.0 KL` + full 8-bit KV |

### Before-and-After Gains Measured on the Same Prompts

| Change | Model and Mode | Before | After | Net Gain |
|---|---|---:|---:|---:|
| Add lossless DFlash2 draft (`300 MB` Q4_K_M) | Inkling-2-Mini-Unbound v3.1 (`131K` `q8_0` KV) | `73.91 tok/s` | `93.68 tok/s` | **+26.4% speed**, `0.0 KL` |
| Switch KV from `rk4v4` to `rk4v4x12,int8x4` (`thinking=on` A/B) | Qwen3.8-27B DFlash2 (`187K` ctx) | `134.5 tok/s` | `140.6 tok/s` | **+4.5% speed** + higher precision |
| Switch KV from `rk4v4` to `rk4v4x12,int8x4` (`thinking=on` A/B) | Qwen3.8-27B MTP-5 (`262K` ctx) | `88.3 tok/s` | `99.8 tok/s` | **+11.9% speed** + higher precision |
| Upgrade NInfer `v0.22.0` to `v0.24.0` (`--kv-value-means auto`) | Qwen3.8-27B (`12` `rk4v4` layers) | Uncentered 4-bit KV | Mean-centered 4-bit KV | Lower KV quantization error at zero speed cost |

See [docs/RESULTS.md](docs/RESULTS.md) for full run logs, prefill speeds, time-to-first-token (TTFT) values, power draw, and temperatures.

---

## Hardware and Software Testbed

| Component | Specification |
|---|---|
| GPU | NVIDIA GeForce RTX 3090 (24 GB GDDR6X, `936.2 GB/s`, `sm_86`) |
| GPU Power Cap | `350 W` (stock limit) |
| Operating System | Windows 11 (x64) |
| Build Toolchain | Visual Studio 2022 Build Tools (MSVC 19.39), CUDA 12.x, CMake, Ninja |
| Formal Proof Checker | [Lean 4.10.0](https://github.com/leanprover/lean4/releases/tag/v4.10.0) |

---

## Why These Changes Work

Each setting in this repository targets a specific hardware limit of the RTX 3090. Every mathematical claim below has a machine-checked proof in [formal/RTX3090InferenceProofs.lean](formal/RTX3090InferenceProofs.lean).

### 1. Memory Bandwidth Roofline and Speculative Decoding
- The RTX 3090 moves at most `936.2 GB/s` from GDDR6X memory.
- One plain decode step of Qwen3.8-27B reads at least `15.11 GB` of weights.
- Therefore, plain autoregressive decode cannot reach `62 tok/s` (`936.2 / 15.11 < 62`).
- Speculative decoding breaks this single-token limit. On Ampere (`sm_86`), FP16 tensor cores stay memory-bound for batch sizes up to `B = 37` tokens in W4A16 verification.
- As a result, the GPU verifies `5` to `8` draft tokens in almost the same time as `1` token.
- Rejection sampling guarantees `0.0 KL` divergence from the target model.

### 2. Parallel Block Drafting (DFlash2) vs. Sequential Drafting
- Sequential drafters run `K` serial forward passes to propose `K` tokens.
- DFlash2 runs one parallel block forward pass (`block_size = 8`, `7` draft tokens) to propose the whole block at once.
- On Qwen3.8-27B, DFlash2 with 15-token n-gram copy drafting reaches `182.1 tok/s` on C++20 code.
- On Inkling-2-Mini-Unbound v3.1, the `300 MB` DFlash2 draft model raises C++20 code speed from `73.91 tok/s` to `93.68 tok/s` (`+26.4%`) while fitting in the remaining `2.65 GiB` of free VRAM.

### 3. Mixed-Precision Per-Layer KV Cache (`rk4v4x12,int8x4`)
- Qwen3.8-27B has 16 full-attention layers. The last 4 layers hold larger activation outliers than the earlier 12 layers.
- Setting `--kv-dtype rk4v4x12,int8x4` keeps the first 12 layers in 4-bit rotated format (`rk4v4`) and upgrades the last 4 layers to `INT8`.
- By the rearrangement inequality (proved in Lean 4), placing higher precision on the highest-error layers minimizes total quantization error for a fixed VRAM budget.
- On live RTX 3090 tests, `rk4v4x12,int8x4` also runs faster than uniform `rk4v4` (`+4.5%` on DFlash2, `+11.9%` on MTP-5) because `INT8` skips the 4-bit Hadamard rotation kernels on those 4 layers.

### 4. Mean-Centered KV Cache (`--kv-value-means auto`)
- NInfer `v0.24.0` subtracts the per-channel mean before 4-bit KV quantization and restores it during attention.
- Centering a vector at its mean strictly reduces or preserves its squared energy ($\sum (x_i - \mu)^2 \le \sum x_i^2$).
- Smaller signal range gives tighter quantization bins on the 12 `rk4v4` layers with no extra VRAM or decode latency.

### 5. VRAM Budget Controls (No OOM at Long Context)
- **Inkling-2-Mini (`-b 512 -ub 512`):** Lowering the prompt batch buffer from `2048` to `512` saves `384 MiB` of `kq_mask` VRAM with zero output change. This headroom keeps full `q8_0` KV at `131,072` tokens plus Vision (`mmproj-Q8_0`) and DFlash2 inside `24 GiB`.
- **Qwen3.8-27B (`--hot-embedding-rows 8192`):** Keeping the top `8,192` token rows in VRAM (`21 MiB`) and reading rare token rows from pinned RAM frees `622 MiB` of VRAM. That extra VRAM holds `36,395` additional KV tokens.
- **Vision Overlay (`--vision-residency overlay`):** The vision encoder stays in host RAM and borrows GPU memory only while encoding an image.

---

## Repository Layout

```text
.
├── README.md
├── LICENSE
├── configs/
│   └── opencode.json                       # Local OpenAI-compatible client config
├── docs/
│   └── RESULTS.md                          # Complete benchmark metrics and A/B logs
├── formal/
│   └── RTX3090InferenceProofs.lean         # 25 machine-checked Lean 4.10.0 theorems
└── scripts/
    ├── benchmark_rtx3090.py                # Reproducible benchmark runner
    ├── build-llama-cpp-dflash2.bat         # Custom sm_86 CUDA build of llama.cpp ee467158
    ├── download-dflash2-and-ninfer24.py    # Resumable + SHA-256 verified downloader
    ├── start-inkling2-unbound-dflash2.bat  # Inkling-2-Mini + Q8_0 KV + DFlash2 launcher
    ├── start-qwen27b-ninfer-dflash2.bat    # Qwen3.8-27B DFlash2 (187K ctx) launcher
    └── start-qwen27b-ninfer-mtp5.bat       # Qwen3.8-27B MTP-5 (262K ctx, 2 lanes) launcher
```

---

## Reproduce Step by Step (Windows + RTX 3090)

Every script reads `AIMODELS_ROOT` and defaults to `F:\AIModels`. Set `AIMODELS_ROOT` first if you use another folder.

### Step 1: Install Prerequisites
1. Install Python 3.10 or newer.
2. Install Git.
3. Install NVIDIA Driver + CUDA Toolkit 12.x.
4. Install Visual Studio 2022 Build Tools (Desktop development with C++), CMake, and Ninja (required only to build `llama.cpp`).

### Step 2: Download Engines and Draft Model
Run the resumable downloader to fetch `NInfer-3090 v0.24.0` (SHA-256 verified) and the `300 MB` Inkling-2-Mini DFlash2 draft model:

```powershell
$env:AIMODELS_ROOT = "F:\AIModels"
python scripts\download-dflash2-and-ninfer24.py
```

### Step 3: Download the Base Models
Place the model files in the folders below:

1. **Qwen3.8-27B (`swift_1_5_qwen3_8_27b.ninfer`, 18.98 GB)**
   - Source: [wacomctl672/Swift-1.5-Qwen3.8-27B-Uncensored-ninfer3090](https://huggingface.co/wacomctl672/Swift-1.5-Qwen3.8-27B-Uncensored-ninfer3090)
   - Target path: `%AIMODELS_ROOT%\models\qwen38-27b-abliterated-ninfer\swift_1_5_qwen3_8_27b.ninfer`
2. **Inkling-2-Mini-Unbound v3.1 (`Q4_K_M` + Vision `mmproj`)**
   - Source: [nokeepai/Inkling-2-Mini-Unbound-GGUF](https://huggingface.co/nokeepai/Inkling-2-Mini-Unbound-GGUF)
   - Target paths:
     - `%AIMODELS_ROOT%\models\inkling-2-mini-unbound\Inkling-2-Mini-Unbound-v3.1-Q4_K_M.gguf`
     - `%AIMODELS_ROOT%\models\inkling-2-mini-unbound\mmproj-Inkling-2-Mini-Q8_0.gguf`

### Step 4: Build `llama.cpp` for `sm_86` with DFlash2 and All FlashAttention Quants
Run the build script to compile commit `ee467158` with native CUDA Inkling-2 fused kernels, DFlash2 support, and `Q8_0` FlashAttention:

```powershell
scripts\build-llama-cpp-dflash2.bat
```

### Step 5: Start a Server
Run one of the three launchers:

```powershell
# Fastest single-stream Qwen3.8-27B (DFlash2 + n-gram 15, 187K ctx)
scripts\start-qwen27b-ninfer-dflash2.bat

# Max-context Qwen3.8-27B (MTP-5, 262K ctx, 2 concurrent lanes)
scripts\start-qwen27b-ninfer-mtp5.bat

# Inkling-2-Mini-Unbound v3.1 (DFlash2 + full Q8_0 KV, 131K ctx)
scripts\start-inkling2-unbound-dflash2.bat
```

All three launchers expose an OpenAI-compatible API at `http://127.0.0.1:8088/v1`. Copy [configs/opencode.json](configs/opencode.json) to connect OpenCode.

### Step 6: Run the Benchmark Suite
Stop any running inference server, then run the benchmark script:

```powershell
python scripts\benchmark_rtx3090.py
```

The script tests Inkling-2-Mini DFlash2, Qwen3.8-27B DFlash2, and Qwen3.8-27B MTP-5 on identical C++20 code and technical prose prompts, then writes a JSON report to `%AIMODELS_ROOT%\.cache\tmp\benchmark_summary.json`.

---

## Verify the Lean 4 Formal Proofs

1. Download [Lean 4.10.0](https://github.com/leanprover/lean4/releases/tag/v4.10.0).
2. Run the Lean compiler on [formal/RTX3090InferenceProofs.lean](formal/RTX3090InferenceProofs.lean):

```powershell
lean formal\RTX3090InferenceProofs.lean
```

Expected result: exit code `0`, `0` warnings, `0` `sorry` placeholders, and `0` custom axioms (`#print axioms` prints only standard Lean core axioms `propext` and `Quot.sound`).

### Summary of the 25 Verified Theorems

| Section | Core Theorems | What They Prove |
|---|---|---|
| 1. Roofline Bounds | `qwen27b_plain_cannot_reach_62_tps`, `inkling_131k_roofline_bound` | Exact GDDR6X `936.2 GB/s` throughput ceilings for plain decode. |
| 2. VRAM Safety | `inkling_nbatch_512_saves_384_mib`, `inkling_131k_vram_safe`, `ninfer_hot_embedding_extra_context` | No-OOM budgets inside `24 GiB`, `-b 512` saving `384 MiB`, and `+36,395` KV tokens from hot embeddings. |
| 3. Kernel Fusion | `vstack_matVec_top`, `vstack_matVec_bot`, `inkling_pairwise_coalescing_saves_96_launches` | Exact algebraic equivalence of vertical weight stacking (`-96` CUDA launches per token). |
| 4. Rotated KV (`WHT-2^k`) | `HMat_symm`, `HMat_sq`, `rademacherWHT_symm`, `rademacherWHT_sq`, `rademacherWHT_dot_invariant`, `rademacherWHT_l2_norm_preserved` | Inductive orthogonality ($T^2 = 2^k I$), dot-product invariance, and $\ell_2$-norm preservation for all $k$ (including $k = 7 \Rightarrow 128$). |
| 5. Mean-Centered KV | `mean_centering_identity`, `mean_centering_reduces_energy` | Exact attention reconstruction and strictly lower or equal signal energy after mean subtraction. |
| 6. Speculative Sampling | `speculative_pointwise_exact`, `speculative_rejection_mass_exact`, `specExpectedScaled_closed_form`, `rtx3090_speculative_regimes` | Exact `0.0 KL` target distribution preservation and geometric expected-tokens closed form. |
| 7. Mixed-Precision KV | `qwen27b_mixed_kv_vram_safe`, `mixed_kv_rearrangement_optimal` | `rk4v4x12,int8x4` fits in VRAM and minimizes error by placing INT8 on the highest-outlier layers. |
| 8. Residual Inner Products | `turboquant_inner_product_residual_decomp` | Exact inner-product decomposition into quantized and residual terms. |
| 9. Parallel Drafting | `dflash2_dominates_sequential_draft` | Condition under which parallel block drafting strictly beats sequential drafting. |
| 10. Ampere Ridge Point | `rtx3090_speculative_verify_memory_bound` | W4A16 verification stays memory-bandwidth bound up to `B = 37` tokens on RTX 3090 FP16 tensor cores. |

---

## References and Links

### Engines and Tools
- **NInfer-3090 (`v0.24.0-rtx3090`):** https://github.com/ashalliants/ninfer-3090 ([v0.24.0 release](https://github.com/ashalliants/ninfer-3090/releases/tag/v0.24.0-rtx3090))
- **llama.cpp (`ee467158`):** https://github.com/ggml-org/llama.cpp
- **construct-llama-hive (`866720c`, WHT-128 KV4 reference):** https://github.com/godspede/construct-llama-hive
- **Lean 4 (`v4.10.0`):** https://github.com/leanprover/lean4/releases/tag/v4.10.0

### Models
- **Qwen3.8-27B NInfer (`Swift-1.5-Qwen3.8-27B-Uncensored-ninfer3090`):** https://huggingface.co/wacomctl672/Swift-1.5-Qwen3.8-27B-Uncensored-ninfer3090
- **Inkling-2-Mini-Unbound v3.1 GGUF (`Q4_K_M` + `mmproj-Q8_0`):** https://huggingface.co/nokeepai/Inkling-2-Mini-Unbound-GGUF
- **Inkling-2-Mini DFlash2 Draft GGUF (`Q4_K_M`, 300 MB):** https://huggingface.co/maternion/Inkling-2-Mini-DFlash2-GGUF

### Research Papers
- **Speculative Decoding (Leviathan et al., 2023):** https://arxiv.org/abs/2211.17192
- **QuaRot (Ashkboos et al., 2024):** https://arxiv.org/abs/2404.00456
- **SpinQuant (Liu et al., 2024):** https://arxiv.org/abs/2405.16406
- **QJL (Zandieh et al., 2024):** https://arxiv.org/abs/2406.03482
- **PolarQuant (Han et al., 2025):** https://arxiv.org/abs/2502.02617
- **TurboQuant (Zandieh et al., ICLR 2026):** https://arxiv.org/abs/2504.19874
- **DFlash / Block Diffusion Speculative Decoding (2026):** https://arxiv.org/abs/2602.06036

---

## Hardware Safety Note

All benchmarks in this repository run at the stock `350 W` power limit of the RTX 3090. During speculative verification (`B = 5` to `8`), the card draws `342 W` to `349 W`. Keep the power cap at `350 W` unless your power supply and cooling can handle higher transient loads safely.
