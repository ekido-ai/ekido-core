# Ekido

**Train on spare GPUs. Pay only for what works.**

*Formerly GPUChain.* The name comes from the Japanese *ekiden*, a relay race where a sash passes from runner to runner: here, a training job passes from device to device without losing its work. The escrow contract deployed on Base Sepolia keeps its original name, `GPUChainEscrow`, because the name is part of its signatures. So do the signed message kinds (`gpuchain.*.v1`), so that earlier jobs and records still verify.

Ekido is a prototype GPU network for model training with three guarantees:

- **Survives:** when a provider's GPU dies mid-run, the job moves to another GPU from its last trusted checkpoint, adapting micro-batch, gradient accumulation and precision to the new GPU's memory while keeping every logical training step the same.
- **Refuses:** a statistical quality test, fixed by hash before training starts, refuses bad work before anyone is paid. Two of three verifiers must sign.
- **Settles:** the client's USDC budget waits in an escrow contract on Base Sepolia. Each provider is paid per accepted step, an 8% protocol fee applies only to accepted work, and the rest is refunded. Anyone can recompute every payout from the chain in their own browser.

Live on the Base Sepolia testnet: <https://ekido.xyz> (test USDC only; unaudited contracts).

## Repositories

Ekido is split into one public repository per part, all in the [`ekido-ai`](https://github.com/ekido-ai) organisation. This one holds the shared library (`packages/ekido_core`), the API contract and schemas (`docs/api`, `docs/schemas`), the design and security docs, and the evidence behind every number (`experiments/results`).

| Repository | Language / port | What it holds |
|---|---|---|
| [ekido-core](https://github.com/ekido-ai/ekido-core) | Python | Shared library (`packages/ekido_core`), API contract and schemas (`docs/api`, `docs/schemas`), design and security docs, evidence (`experiments/results`) |
| [ekido-coordinator](https://github.com/ekido-ai/ekido-coordinator) | Python, port 8003 | Schedules training across devices: recovery, checkpoints, quality checks, settlement |
| [ekido-platform](https://github.com/ekido-ai/ekido-platform) | Python, port 8010 | Accounts, teams, API keys, quotes, Razorpay test-mode payments and plans |
| [ekido-inference](https://github.com/ekido-ai/ekido-inference) | Rust, port 8020 | Serves finished models |
| [ekido-workers](https://github.com/ekido-ai/ekido-workers) | Python | What providers run: the agent, the training runtime, the verifier, the provider kit |
| [ekido-web](https://github.com/ekido-ai/ekido-web) | TypeScript (Next.js, port 3101); Rust/Wasm (`pii/`) | The web app and in-browser personal data remover |
| [ekido-contracts](https://github.com/ekido-ai/ekido-contracts) | Solidity | The escrow and anchoring contracts |
| [ekido-infra](https://github.com/ekido-ai/ekido-infra) | Shell / Python / YAML | Server setup, deploys (`deploy.live.json`), end-to-end tests, full-stack experiments, Kubernetes files (`k8s/`), the RUNBOOK |
| [.github](https://github.com/ekido-ai/.github) | Markdown | Organisation page |

Each service installs this library from a pinned tag. Their history up to `v0.4.0` is also in this repository's history.

## What has actually run

Every number here traces to a raw file in [`experiments/results/`](experiments/results/).

| Result | Where it ran | Source |
|---|---|---|
| Provider killed mid-run: noticed in 0.6 s, training resumed elsewhere 65 s later, 8 of 400 steps lost, final accuracy 90.7% on 2,000 test examples | RTX 3060 Laptop, local chain | `recording_job_4f605443_20261104/` |
| A replacement returned junk (24.8% vs 89.2%); it was refused and paid 0 | same run | same |
| 3 of 3 kill-and-recover rounds settled cleanly | RTX 3060 Laptop, local chain | `rehearsal_20261109_190928.json` |
| One run handed Tesla T4 → RTX 3060 → T4, accuracy 89.6% → 90.6% → 90.5%, canary loss matched | two machines | `external_t4_leg1_20261105/`, `leg2_3060_20261107/`, `external_vaibhav_leg3_20261107/` |
| Resuming with micro-batch 32 → 8: mean change +0.09 points, 95% CI [−0.16, +0.34], 5 seeds | Tesla T4 | `external_vaibhav_t4_20261106/` |
| A real settlement: 0.15 test USDC locked, 0.12 paid, 0.03 refunded | Base Sepolia (a small CPU verification job) | escrow `0x1BF65f755457a92850009c88AFb337Ec57745a22` |

Not shown: recovery between GPUs live on stage, independent (non-team) verifiers, private training data, an audit.

## Reliability: what happens when a GPU fails

Spare GPUs go away without warning: a laptop sleeps, a driver crashes, a cloud instance is reclaimed. Ekido treats that as the normal case.

| Failure | How it is noticed | What the system does |
|---|---|---|
| Provider process or machine dies | Heartbeats stop; the coordinator's lease on the provider runs out | The job moves to another provider and resumes from the last checkpoint the verifiers accepted |
| Network drops | The agent's connection closes | Same failover; a fencing token stops the old provider's late work from being accepted |
| Out of memory on the new GPU | A memory probe before training | Micro-batch, accumulation and precision change; every logical step stays the same |
| Crash while writing a checkpoint, or a corrupt checkpoint | Content hash and parent link on every checkpoint | The checkpoint is refused and the run fails over, so the chain of checkpoints cannot break |
| Provider returns bad work | Verifiers re-evaluate on held-out data; two of three must sign | The work is refused and that provider is paid 0 |
| Agent restarts with a new key | Every key a provider has used is kept | Accepted work is still paid |

Measured on one run (RTX 3060 Laptop, local chain, raw files in `experiments/results/`):

- Failure noticed in **0.6 s**; training resumed on another provider **65 s** later.
- **8 of 400** steps lost; final accuracy 90.7% on 2,000 test examples.
- 3 of 3 kill-and-recover rounds settled with the right payouts.

What this does not show yet: these are single runs on one seed; six fault types are covered by end-to-end tests on CPU ([`ekido-infra/e2e/test_e2e_faults.py`](https://github.com/ekido-ai/ekido-infra/blob/main/e2e/test_e2e_faults.py)) but have not all been run on a GPU; recovery between two physical GPUs has run as a handed-over job, not live in front of an audience.

## How it fits together

```
Client (web app + wallet) ──► Coordinator ◄──WSS── GPU providers (agent + runtime)
                                  │  ▲
                                  ▼  │
                       Verifiers (2 of 3, EIP-712)
                                  │
                                  ▼
            GPUChainEscrow + ProviderRegistry on Base Sepolia
```

The chain holds the money and the rules; the coordinator orchestrates recovery, scheduling and settlement; the browser re-checks everything against the chain. Full analysis: [`docs/system-design.md`](docs/system-design.md).

## Repository layout

| Path | What it is |
|---|---|
| `packages/ekido_core/` | Shared Python library: schemas, canonical JSON, signing, checkpoints (GPCK), elastic compiler, quality statistics, protocol fee |
| [`ekido-contracts/`](https://github.com/ekido-ai/ekido-contracts) | Foundry project (Solidity): `GPUChainEscrow`, `ProviderRegistry`, and `ProofAnchor` |
| [`ekido-workers/runtime/`](https://github.com/ekido-ai/ekido-workers/tree/main/runtime) | Training runtime (Python): logical-step training loop, checkpoints, memory probe |
| [`ekido-workers/agent/`](https://github.com/ekido-ai/ekido-workers/tree/main/agent) | Provider agent (Python): join, telemetry, process/Docker spawning, signing, on-chain listing |
| [`ekido-workers/verifier/`](https://github.com/ekido-ai/ekido-workers/tree/main/verifier) | Independent evaluation, payout recomputation and EIP-712 signing (Python) |
| [`ekido-coordinator/`](https://github.com/ekido-ai/ekido-coordinator) | FastAPI coordinator (Python, port 8003): jobs, recovery, scheduler, artifacts, settlement, chain indexer, rate limits |
| [`ekido-platform/`](https://github.com/ekido-ai/ekido-platform) | Platform API (Python, port 8010): accounts, teams, API keys, quotes, Razorpay test-mode payments and plans |
| [`ekido-inference/`](https://github.com/ekido-ai/ekido-inference) | Model serving gateway (Rust, port 8020) |
| [`ekido-web/`](https://github.com/ekido-ai/ekido-web) | Next.js web app (TypeScript, port 3101) and in-browser PII remover (Rust/WebAssembly, `pii/`): landing, mission control, on-chain books, accounts, provider onboarding |
| [`ekido-workers/provider-kit/`](https://github.com/ekido-ai/ekido-workers/tree/main/provider-kit), [`ekido-workers/docker/`](https://github.com/ekido-ai/ekido-workers/tree/main/docker) | Provider kit and worker Docker files |
| [`ekido-infra/server/`](https://github.com/ekido-ai/ekido-infra/tree/main/server), [`ekido-infra/k8s/`](https://github.com/ekido-ai/ekido-infra/tree/main/k8s) | Server deployment, ops (backups, monitoring), and Kubernetes manifests (not used on live yet) |
| `experiments/` (and [`ekido-infra/experiments/`](https://github.com/ekido-ai/ekido-infra/tree/main/experiments)) | Spikes, benchmarks and the raw results behind every claim (`experiments/results/` here; cross-service scripts in `ekido-infra/experiments/`) |
| [`ekido-infra/e2e/`](https://github.com/ekido-ai/ekido-infra/tree/main/e2e) | End-to-end and fault scenarios |
| `docs/` | Design, security and privacy, market research, business model, API contract, schemas |

## Running it

- **Rent out a GPU:** download the provider kit from the website's *Rent out your GPU* page, or build it with `python provider-kit/build_kit.py` in `ekido-workers/`, then follow `ekido-workers/provider-kit/README.md`.
- **Tests:** contracts with `forge test` in `ekido-contracts/`; Python packages with `pytest` in `packages/ekido_core/`, `ekido-coordinator/`, and `ekido-workers/{agent,runtime,verifier}`; the web app with `npx vitest run` in `ekido-web/`.
- **Local demo:** in `ekido-infra/`, `python experiments/demo_stack.py --help` lists the GPU path and the CPU fallback (`--cpu --no-docker`).
- **Deploys:** merging into `main` does not reach live. The live server runs the exact commits in [`ekido-infra/deploy.live.json`](https://github.com/ekido-ai/ekido-infra/blob/main/deploy.live.json); `python tools/promote.py` in `ekido-infra` prepares a promotion through a reviewed pull request, and reverting that pull request rolls back. There is one environment (`live`); staging was retired on 27 December 2026. The live server runs systemd services, not Kubernetes yet (`ekido-infra/k8s` holds the Kubernetes files). See the [RUNBOOK in ekido-infra](https://github.com/ekido-ai/ekido-infra/blob/main/RUNBOOK.md).

Never commit `.env` files or private keys. Use testnet-only wallets.

## Limitations

This is a prototype on a test network. Contracts are unaudited. Verifiers and the dispute arbiter are run by the team, so verification is permissioned, not trustless. Providers can read job data in GPU memory, so only public data should be used. A pass from the quality test means no degradation was detected beyond the agreed margin, not that two models are identical.

## Team

| | Role |
|---|---|
| Piyush Garg | Team lead: coordinator, recovery, settlement, infrastructure and integration |
| Vaibhav Parmar | ML runtime: training runtime, checkpoints, cross-GPU runs on T4 and RTX 3060 |
| Arvind Kushwaha | Smart contracts: escrow and registry contracts, verifiers, Base Sepolia deployment |
| Prateek Sharma | Product design: web app, UI/UX, the demo |

Built for a hackathon in November 2026 and continued as a personal project.

## License

All rights reserved. The source is here to read; using, copying or deploying it needs written permission. See [`LICENSE`](LICENSE).
