# Live JD-Backed Interview Pack — JF07 · AI Hardware & Custom Silicon

- **Seniority Tier:** Senior
- **Total Loop Duration:** 225 minutes (5 rounds)
- **Live Corpus Matches:** 7 postings in `JF07`
- **Top 4 Observed Stacks:** Python (5), AWS / Bedrock (2), PyTorch (2), ServiceNow (2)
- **Top 3 Observed Hiring Companies:** Sonarsource (2), Arago (1), Fieldguide (1)
- **Calibration Scope:** a multi-service production system with strict latency, accuracy, and cost SLAs

## Round 1: System Design — AI Accelerator Microarchitecture: Systolic Array, SRAM & HBM3e Balance (50 min)

**Prompt:** Architect an inference-focused AI accelerator tile targeting LLM decode and prefill workloads informed by Python, AWS / Bedrock, PyTorch. Specify the systolic/vector datapath, on-chip SRAM sizing, HBM3e memory controller bandwidth, and chiplet interconnect (UCIe/PCIe Gen6) under a 400W TDP envelope. [Senior calibration: scope this for a multi-service production system with strict latency, accuracy, and cost SLAs. Emphasize failure-domain isolation, concrete latency/cost budgets, automated release gates, and cross-team tradeoffs.]

**Strong-Hire Signals:**
- Balances TOPS against HBM bandwidth (bytes/FLOP) explicitly so LLM decode is not severely starved by memory bottlenecks.
- Explains dataflow (weight-stationary vs. output-stationary), double-buffered DMA transfers, and on-chip SRAM reuse for KV caches.
- Accounts for power delivery, thermal density, reticle-limit yield, and chiplet packaging tradeoffs.

**Common Red Flag:** Maximizes peak advertised TOPS on paper while starving the array with insufficient SRAM/HBM bandwidth or ignoring TDP.

## Round 2: Production Debugging / Incident War-Room — Post-Silicon Bring-Up Thermal Throttling & Timing Failure (45 min)

**Prompt:** First-silicon bring-up passes idle boot and small GEMMs, but sustained FP8 transformer workloads trigger thermal throttling within 12 seconds and intermittent memory-controller ECC errors under full HBM load. Walk through your root-cause triage across firmware, voltage/frequency curves, and RTL/PHY diagnostics. [Senior calibration: scope this for a multi-service production system with strict latency, accuracy, and cost SLAs. Emphasize failure-domain isolation, concrete latency/cost budgets, automated release gates, and cross-team tradeoffs.]

**Strong-Hire Signals:**
- Isolates power-virus hotspots, di/dt voltage droop, and clock-gating behavior using on-die telemetry and shmoo plots.
- Separates signal-integrity/PHY calibration issues on HBM channels from RTL coherence or ECC scrubbing bugs.
- Defines safe firmware workarounds (DVFS tables, power-capping, channel training) alongside A1/B0 metal-layer fix priorities.

**Common Red Flag:** Treats bring-up failures as purely software bugs without running voltage-frequency shmoos or isolating PHY vs. logic faults.

## Round 3: Coding / Architecture Implementation — Quantized MAC Datapath & Cycle-Accurate Throughput Estimator (45 min)

**Prompt:** Write a clean RTL/SystemVerilog (or Python cycle-accurate simulator) module for a pipelined FP8/INT8 multiply-accumulate (MAC) unit with FP32 accumulation, backpressure (`valid`/`ready`), and saturation/overflow handling, plus a directed testbench or verification scoreboard. [Senior calibration: scope this for a multi-service production system with strict latency, accuracy, and cost SLAs. Emphasize failure-domain isolation, concrete latency/cost budgets, automated release gates, and cross-team tradeoffs.]

**Strong-Hire Signals:**
- Implements clean handshake timing (`valid`/`ready`) with zero combinational loops and deterministic pipeline flush/reset.
- Handles exponent scaling, rounding modes, and NaN/Inf/saturation edge cases explicitly.
- Builds a golden reference scoreboard that checks cycle-level output ordering under randomized backpressure stalls.

**Common Red Flag:** Drops valid/ready stall handling or ignores accumulator bit-width and rounding edge cases.

## Round 4: Evaluation, Safety & Governance — Pre-Tapeout Verification Signoff, RAS & Silent Data Corruption (45 min)

**Prompt:** A single undetected bug in a custom accelerator tapeout costs $15M+ and 6 months of schedule slip. Design the verification and reliability governance gate covering UVM/formal coverage, emulation on real LLM graphs, ECC/RAS protection against silent data corruption, and supply-chain/export-control compliance. [Senior calibration: scope this for a multi-service production system with strict latency, accuracy, and cost SLAs. Emphasize failure-domain isolation, concrete latency/cost budgets, automated release gates, and cross-team tradeoffs.]

**Strong-Hire Signals:**
- Combines formal verification for control/arbiter deadlocks with hardware emulation running real compiler-lowered LLM workloads.
- Implements end-to-end parity/ECC on SRAM/HBM/interconnects plus telemetry for uncorrectable errors and silent data corruption.
- Enforces strict signoff checklists (functional coverage, CDC/RDC, timing closure, power integrity) before tapeout freeze.

**Common Red Flag:** Relies only on synthetic unit-level RTL tests without end-to-end compiler-to-emulation workload validation.

## Round 5: Tradeoffs & Business Impact — Custom Silicon Tapeout Economics vs. Merchant GPU Fleet (40 min)

**Prompt:** Executive leadership is debating whether to fund a next-gen custom inference ASIC ($120M NRE + 24-month timeline) versus negotiating multi-year merchant GPU capacity. Frame the TCO, software-ecosystem risk, and workload-volatility analysis. [Senior calibration: scope this for a multi-service production system with strict latency, accuracy, and cost SLAs. Emphasize failure-domain isolation, concrete latency/cost budgets, automated release gates, and cross-team tradeoffs.]

**Strong-Hire Signals:**
- Models NRE amortization, wafer/packaging COGS, rack power density, and 3-year fleet utilization against merchant GPU pricing.
- Highlights software-compiler maturity (PyTorch/vLLM support) and model-architecture churn risk (e.g., MoE/SSM shifts) as primary failure modes.
- Defines clear architectural flexibility boundaries (programmable vector units alongside matrix engines) to survive 24-month model evolution.

**Common Red Flag:** Evaluates silicon purely on peak datasheet TOPS/Watt while ignoring compiler engineering cost and 2-year model-shift risk.

