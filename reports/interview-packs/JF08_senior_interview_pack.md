# Live JD-Backed Interview Pack — JF08 · Robotics & Physical AI

- **Seniority Tier:** Senior
- **Total Loop Duration:** 225 minutes (5 rounds)
- **Live Corpus Matches:** 129 postings in `JF08`
- **Top 4 Observed Stacks:** Python (90), PyTorch (33), TensorFlow / JAX (25), Kubernetes / Docker (17)
- **Top 3 Observed Hiring Companies:** FieldAI (6), NVIDIA (5), Agilerobotsse (4)
- **Calibration Scope:** a multi-service production system with strict latency, accuracy, and cost SLAs

## Round 1: System Design — Closed-Loop VLA Perception & Real-Time Robot Control Stack (50 min)

**Prompt:** Design a tabletop manipulation stack combining a Vision-Language-Action (VLA) or diffusion policy with a real-time ROS 2 / C++ arm controller using Python, PyTorch, TensorFlow / JAX. Address frequency separation (10–20 Hz policy vs. 500–1000 Hz servo loop), camera-to-base calibration, action chunking, and deterministic hardware e-stop safety. [Senior calibration: scope this for a multi-service production system with strict latency, accuracy, and cost SLAs. Emphasize failure-domain isolation, concrete latency/cost budgets, automated release gates, and cross-team tradeoffs.]

**Strong-Hire Signals:**
- Decouples high-level policy inference from the deterministic low-level impedance/PD control loop via smoothed action chunking.
- Handles timestamp synchronization across cameras, joint encoders, and gripper state to eliminate phase lag.
- Enforces hard kinematic, torque, velocity, and workspace-boundary clamps inside the real-time controller regardless of policy output.

**Common Red Flag:** Feeds raw neural-network joint commands directly to motors without rate limiting, collision bounds, or a watchdog heartbeat.

## Round 2: Production Debugging / Incident War-Room — Sim-to-Real Grasp Failure & Sensor-Latency Jitter (45 min)

**Prompt:** A manipulation policy achieves 94% success in MuJoCo/Isaac Sim, but drops to 38% on the physical robot arm with frequent gripper misses and oscillating wrist motion. Walk through your systematic debugging plan across calibration, contact dynamics, latency, and domain randomization. [Senior calibration: scope this for a multi-service production system with strict latency, accuracy, and cost SLAs. Emphasize failure-domain isolation, concrete latency/cost budgets, automated release gates, and cross-team tradeoffs.]

**Strong-Hire Signals:**
- Checks hand-eye extrinsics, camera latency/frame drops, and joint-offset/gripper-width calibration before retraining.
- Replays synchronized telemetry (`.mcap` / rosbag) comparing commanded vs. actual joint trajectories and contact forces.
- Identifies unmodeled friction, compliance, actuator lag, or lighting/texture shift and validates targeted domain randomization.

**Common Red Flag:** Immediately collects 10x more random demos without verifying calibration, control-loop latency, or actuator tracking error.

## Round 3: Coding / Architecture Implementation — Real-Time Safety Watchdog & Smooth Trajectory Interpolator (45 min)

**Prompt:** Implement a deterministic Python/C++ trajectory safety filter that accepts incoming 20 Hz target joint waypoints, clamps joint position/velocity/acceleration limits, smoothly interpolates to 200 Hz control ticks, and triggers a safe damped hold if the upstream policy heartbeat stalls for >150ms. [Senior calibration: scope this for a multi-service production system with strict latency, accuracy, and cost SLAs. Emphasize failure-domain isolation, concrete latency/cost budgets, automated release gates, and cross-team tradeoffs.]

**Strong-Hire Signals:**
- Enforces per-joint position, velocity, and acceleration bounds deterministically on every control tick.
- Avoids heap allocations or blocking I/O in the control step and transitions smoothly on watchdog timeout without sudden jerks.
- Includes unit tests verifying step-response clamping, stale-heartbeat fallback, and NaN/Inf command rejection.

**Common Red Flag:** Allows NaN targets or sudden discontinuous jumps when a new waypoint arrives or when the policy process stalls.

## Round 4: Evaluation, Safety & Governance — Perturbation-Tier Simulation Gauntlet & Physical Safety Signoff (45 min)

**Prompt:** Before deploying a new robot policy to a factory or hospital floor, design an automated verification gauntlet and physical safety governance process covering lighting/pose perturbations, collision-force limits, deterministic telemetry recording, and ISO/regulatory signoff. [Senior calibration: scope this for a multi-service production system with strict latency, accuracy, and cost SLAs. Emphasize failure-domain isolation, concrete latency/cost budgets, automated release gates, and cross-team tradeoffs.]

**Strong-Hire Signals:**
- Evaluates policies across progressive perturbation tiers (nominal, pose/friction shift, lighting/clutter, sensor delay) with paired seeds.
- Grades physical safety separately from task completion (peak contact force, self-collision, boundary violations = automatic fail).
- Maintains signed telemetry logs, hardware e-stop verification, and staged shadow-to-supervised field rollout gates.

**Common Red Flag:** Reports only average success rate on clean nominal scenes while ignoring worst-case collision forces or tail failures.

## Round 5: Tradeoffs & Business Impact — Onboard Edge-Compute BOM vs. Cloud Offload & Field Reliability (40 min)

**Prompt:** Your robotics product team must decide between putting a $1,200 edge GPU on every robot unit versus streaming camera frames to an on-prem/cloud server for VLA inference. Analyze the latency, Wi-Fi dropout, unit-BOM margin, and fleet-maintenance tradeoffs. [Senior calibration: scope this for a multi-service production system with strict latency, accuracy, and cost SLAs. Emphasize failure-domain isolation, concrete latency/cost budgets, automated release gates, and cross-team tradeoffs.]

**Strong-Hire Signals:**
- Splits safety-critical perception/reflexes (must run locally on-robot) from optional high-level planning (can tolerate network jitter).
- Models 3-year per-unit hardware BOM + thermal/battery impact against site networking reliability and cloud egress/GPU costs.
- Quantifies customer downtime cost if a warehouse Wi-Fi drop halts an entire fleet.

**Common Red Flag:** Assumes zero-jitter Wi-Fi for closed-loop manipulation or ignores battery/thermal budgets on mobile edge hardware.

