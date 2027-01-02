# Live JD-Backed Interview Pack — JF06 · GPU Kernels, Compilers & Training Infra

- **Seniority Tier:** Senior
- **Total Loop Duration:** 225 minutes (5 rounds)
- **Live Corpus Matches:** 35 postings in `JF06`
- **Top 4 Observed Stacks:** CUDA / Triton Kernels (19), PyTorch (18), Python (17), TensorFlow / JAX (9)
- **Top 3 Observed Hiring Companies:** NVIDIA (4), Qualcomm (3), Luminal (2)
- **Calibration Scope:** a multi-service production system with strict latency, accuracy, and cost SLAs

## Round 1: System Design — Fused Attention / Quantized GEMM Kernel & Cluster Comm Architecture (50 min)

**Prompt:** Design a high-throughput kernel and runtime optimization plan for a transformer inference/training workload using CUDA / Triton Kernels, PyTorch, Python. Walk through roofline analysis (compute-bound prefill vs. memory-bandwidth-bound decode), SRAM tiling, and overlapping NCCL all-reduce collectives with GEMM execution. [Senior calibration: scope this for a multi-service production system with strict latency, accuracy, and cost SLAs. Emphasize failure-domain isolation, concrete latency/cost budgets, automated release gates, and cross-team tradeoffs.]

**Strong-Hire Signals:**
- Computes arithmetic intensity (FLOPs/byte) to classify prefill vs. decode kernels against H100/B200 HBM bandwidth and Tensor Core peaks.
- Designs tiled shared-memory/register layouts that minimize HBM round-trips via operator fusion (e.g., RMSNorm + Quant + GEMM).
- Overlaps communication and computation using double-buffered streams or async TMA/warp-specialized pipelines.

**Common Red Flag:** Optimizes FLOP count on a memory-bandwidth-bound decode kernel without analyzing HBM traffic or occupancy.

## Round 2: Production Debugging / Incident War-Room — Nsight Compute Occupancy Drop & Multi-Node NCCL Straggler (45 min)

**Prompt:** A newly merged Triton/CUDA kernel is 2.2x slower than theoretical roofline on H100, and multi-node step time regressed 35% at 64 GPUs. Walk through your Nsight Compute / Nsight Systems profiling workflow to pinpoint register spills, shared-memory bank conflicts, warp stalls, or network stragglers. [Senior calibration: scope this for a multi-service production system with strict latency, accuracy, and cost SLAs. Emphasize failure-domain isolation, concrete latency/cost budgets, automated release gates, and cross-team tradeoffs.]

**Strong-Hire Signals:**
- Inspects Nsight Compute Speed-of-Light, warp stall reasons (long scoreboard, barrier), register pressure, and L2/HBM hit rates.
- Uses Nsight Systems timelines to expose host-side Python launch overhead, unintended CUDA stream syncs, or single-node network stalls.
- Isolates collective bottlenecks with standalone `nccl-tests` and checks NVLink/InfiniBand topology and PCIe fallback.

**Common Red Flag:** Guesses block sizes blindly without reading hardware counters or separating kernel latency from host-launch/sync overhead.

## Round 3: Coding / Architecture Implementation — Tiled Fused Softmax or RMSNorm+Residual Kernel in Triton/CUDA (45 min)

**Prompt:** Write a fused online-softmax or RMSNorm + residual-add kernel in Triton (or CUDA C++), minimizing HBM reads/writes to a single pass where possible. Include vectorized/coalesced memory access, FP32 accumulation for numerical stability, and a PyTorch benchmark + correctness harness. [Senior calibration: scope this for a multi-service production system with strict latency, accuracy, and cost SLAs. Emphasize failure-domain isolation, concrete latency/cost budgets, automated release gates, and cross-team tradeoffs.]

**Strong-Hire Signals:**
- Ensures coalesced global memory loads/stores, boundary masking for non-power-of-two hidden sizes, and FP32 variance/max accumulation.
- Avoids writing intermediate residual tensors back to HBM before normalization.
- Benchmarks achieved GB/s against theoretical HBM bandwidth using CUDA events and verifies `allclose` across shapes and dtypes.

**Common Red Flag:** Accumulates sums in FP16 (causing overflow/precision loss) or times kernels with CPU wall-clock without `torch.cuda.synchronize()`.

## Round 4: Evaluation, Safety & Governance — Numerical Precision Validation & Deterministic Kernel CI (45 min)

**Prompt:** Low-precision kernels (FP8/BF16) and atomic reductions can introduce subtle accuracy drift or non-determinism across GPU architectures. Design a kernel verification and governance suite covering ULP/error tolerances, edge-shape fuzzing, and regression-blocking performance CI. [Senior calibration: scope this for a multi-service production system with strict latency, accuracy, and cost SLAs. Emphasize failure-domain isolation, concrete latency/cost budgets, automated release gates, and cross-team tradeoffs.]

**Strong-Hire Signals:**
- Tests adversarial shapes (odd sequence lengths, unaligned strides, extreme dynamic ranges, NaN/Inf inputs) against FP64/FP32 references.
- Separates unit-level numerical error bounds from end-to-end model perplexity/task-eval acceptance gates.
- Pins driver/CUDA/compiler versions in CI and tracks roofline efficiency regressions per commit.

**Common Red Flag:** Tests only one neat power-of-two shape on random normal tensors and skips edge-case masking or precision drift checks.

## Round 5: Tradeoffs & Business Impact — Custom Hand-Tuned Kernels vs. Compiler Portability (`torch.compile`/MLIR) (40 min)

**Prompt:** Maintaining hand-written CUDA/PTX kernels for every new model architecture and GPU generation is slowing feature velocity. How do you decide which 5% of operators deserve custom CUDA/CUTLASS kernels versus Triton or compiler lowering, and how do you quantify the engineering ROI? [Senior calibration: scope this for a multi-service production system with strict latency, accuracy, and cost SLAs. Emphasize failure-domain isolation, concrete latency/cost budgets, automated release gates, and cross-team tradeoffs.]

**Strong-Hire Signals:**
- Profiles end-to-end step/request time first (Amdahl's Law) so custom engineering targets only dominant hotspots (>10% runtime).
- Uses Triton or `torch.compile` as the default fast-iteration tier and reserves CUDA/CUTLASS for peak Tensor Core/TMA bottlenecks.
- Weighs engineering maintenance cost and hardware-generation portability against annualized cluster dollar savings.

**Common Red Flag:** Rewrites minor elementwise ops in raw PTX for a 1% end-to-end gain while creating a high maintenance burden.

