<img src="https://raw.githubusercontent.com/ekido-ai/.github/main/profile/banner.svg" alt="Ekido: train on spare GPUs, pay only for what works" width="100%">

# ekido-core

**The shared library, API contract and evidence behind Ekido, which trains small AI models on spare GPUs.**

[![Tests](https://github.com/ekido-ai/ekido-core/actions/workflows/tests.yml/badge.svg)](https://github.com/ekido-ai/ekido-core/actions/workflows/tests.yml)
![Licence](https://img.shields.io/badge/licence-all%20rights%20reserved-131E29)
![Language](https://img.shields.io/badge/language-Python%203.12-FE5000)

Status: prototype. Payments run in Razorpay test mode. Chain settlement runs on Base Sepolia (testnet). Contracts are unaudited. Verifiers are run by the team, so verification is permissioned.

*Formerly GPUChain.* Existing on-chain contract names (`GPUChainEscrow`), checkpoint format tags (`GPCK`), and message type tags (`gpuchain.*.v1`) are preserved for signature and record compatibility.

## What it does

- Provides `packages/ekido_core`, imported by Ekido services at pinned Git tags.
- Defines canonical JSON, signing helpers, checkpoint formats (`GPCK`), elastic training helpers, quality statistics, and protocol fee math.
- Holds the API contract (`docs/api/`), JSON schemas and test vectors (`docs/schemas/`), and system design docs (`docs/`).
- Stores reproducible experiment scripts and raw result records (`experiments/results/`).

## How it fits in Ekido

```mermaid
flowchart LR
  web[ekido-web] --> platform[ekido-platform]
  platform --> coord[ekido-coordinator]
  workers[ekido-workers] <--> coord
  coord --> contracts[ekido-contracts]
  coord --> core[ekido-core]
  contracts -.-> core
  inference[ekido-inference] --> platform
  platform -.-> devices[ekido-devices]
  infra[ekido-infra] -.-> coord
  style core fill:#FE5000,stroke:#131E29,color:#FFFFFF
```

| Repository | Role |
| --- | --- |
| [ekido-coordinator](https://github.com/ekido-ai/ekido-coordinator) | Job scheduling, recovery, checkpoints, and settlement (Python) |
| [ekido-platform](https://github.com/ekido-ai/ekido-platform) | Accounts, teams, API keys, quotes, and test-mode payments (Python) |
| [ekido-workers](https://github.com/ekido-ai/ekido-workers) | Provider agent, training runtime, verifier, and provider kit (Python) |
| [ekido-inference](https://github.com/ekido-ai/ekido-inference) | Model serving gateway (Rust) |
| [ekido-devices](https://github.com/ekido-ai/ekido-devices) | Small pieces of AI work on phones, and the Windows app; early stage (Rust, Kotlin) |
| [ekido-web](https://github.com/ekido-ai/ekido-web) | Web app and in-browser PII remover (TypeScript, Rust/Wasm) |
| [ekido-contracts](https://github.com/ekido-ai/ekido-contracts) | Escrow, provider registry, and proof anchor contracts (Solidity) |
| [ekido-infra](https://github.com/ekido-ai/ekido-infra) | Deployment configs, end-to-end tests, and operations runbook |
| [.github](https://github.com/ekido-ai/.github) | Organisation profile |

## Quick start

Use Python 3.12. Install the dependencies used in `.github/workflows/tests.yml`:

```bash
python -m pip install --upgrade pip
pip install torch --index-url https://download.pytorch.org/whl/cpu
pip install safetensors numpy eth-account eth-utils jsonschema "pyyaml==6.0.2" "pyrage>=1.4,<2"
```

To use the library from another service, install it from a pinned tag:

```bash
pip install "ekido-core @ git+https://github.com/ekido-ai/ekido-core@v0.4.7#subdirectory=packages/ekido_core"
```

## Tests

Run the core library suite:

```bash
cd packages/ekido_core
PYTHONPATH=. python -m unittest discover -s tests
```

Run the experiments suite from the repository root:

```bash
cd experiments
PYTHONPATH=. python -m unittest discover -s tests
```

## Layout

| Path | Contents |
| --- | --- |
| `packages/ekido_core/` | Shared Python library |
| `docs/api/` | Service API specifications |
| `docs/schemas/` | JSON schemas and signing test vectors |
| `docs/` | System design, business model, market, and readiness docs |
| `experiments/` | Validation scripts, recipes, and raw result logs |

## Limitations

This prototype runs on Base Sepolia with test funds. Contracts are unaudited. Verifiers and the dispute arbiter are run by the team, so verification is permissioned. Providers can inspect job data in GPU memory, so use public datasets. A passing quality check indicates no degradation beyond the configured margin, not identical models.

## Contributing

See [`CONTRIBUTING.md`](CONTRIBUTING.md) and [`CODE_OF_CONDUCT.md`](CODE_OF_CONDUCT.md). Open a pull request using `.github/pull_request_template.md`. The Gate workflow checks pull request reports before merge.

## Licence

All rights reserved. See [`LICENSE`](LICENSE).
