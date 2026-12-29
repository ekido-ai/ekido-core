# Production readiness

What separates the current testnet prototype from a production service. Written 9 Nov 2026, reviewed 29 Dec 2026. "Done" means built and checked in this repo, not audited.

## Done

- **Payment rules on-chain.** An escrow on Base Sepolia pays out only with 2 of 3 verifier signatures. Payouts plus the refund must equal the budget. Refunds after a timeout are permissionless, and payments are pull-based. 99 contract tests, including fuzz and invariant tests.
- **Settlement recovery.** A lost receipt, an expired proposal or a near-expiry verdict is rebuilt or re-signed instead of getting stuck.
- **Public reads, locked writes.** The API guard opens GET requests and job streams; operator routes need loopback access or a bearer token.
- **Self-service provider join.** It's wallet-signed and rate-limited per real client address (proxy-aware). Names are unique and printable. Each address can add at most 5 providers, and the whole network at most 200.
- **Provider kit** for Windows, macOS and Linux, published with its SHA-256. It contains source only, no keys.
- **Signed provider kit** (29 Dec). The kit on the site has a signature made with a key that is never on the website or the server. The check is in `ekido-workers/provider-kit/README.md`.
- **Backups and a restore** (29 Dec). Nightly, encrypted, kept 30 days. A live backup was restored into a scratch database.
- **Customer datasets locked in the database** with a KMS key (Dec), so a copied database does not show them.
- **On-chain transparency.** Live proof of reserves, a double-entry journal rebuilt from events, and a five-way reconciliation, all run in the user's browser.
- **Web hardening.** No framing, `nosniff`, a strict referrer policy and a permissions policy. No cookies or trackers.
- **Policy pages.** Privacy, terms, security disclosure and help, plus a live status page.
- **Real-GPU evidence.** 3 of 3 clean kill-and-recover rounds on an RTX 3060 (9 Nov), and a T4 to RTX 3060 to T4 handover (7 Nov).

## Must do before real money

| Area | Gap | What production needs |
|---|---|---|
| Contracts | Unaudited | An independent audit, a fix round, then a public bug bounty |
| Contract admin | Owner, coordinator and arbiter are single keys | Owner and arbiter behind a multisig, such as a Safe, plus a timelock on verifier-set changes |
| Verifiers | All three are run by our team | Independent operators with their own infrastructure, and a stake that can be slashed for a provably wrong verdict |
| Keys | Testnet wallet keys live in root-only env files on one VM (job and dataset keys are already wrapped by KMS) | A KMS or HSM, rotation, and separate cloud accounts per role |
| Provider isolation | The kit runs jobs as normal processes | Docker or gVisor required by default, with process mode only for trusted machines; required before any custom code |
| Data privacy | Providers can read job data; the evaluation set is public | Client-private holdouts, and TEE attestation on hardware that supports it |
| Infrastructure | One VM, one coordinator, Postgres on the same server (`ekido.xyz` and `api.ekido.xyz`; systemd, not Kubernetes yet) | Managed Postgres with backups, at least two coordinator instances, and edge rate limits on every route |
| Monitoring | `/readyz`, 5-minute server monitor (`ekido-monitor.timer`), and 15-minute GitHub Actions uptime check emailing admins (includes low-gas check via `/readyz`), and a ticket opened when Uptime, End to end or Deploy fails; no central logs or failed-settlement alerts yet | Alerts on failed settlements, automatic gas top-up, central logs |
| Delivery | Public repos on GitHub with CI workflows; `deploy.live.json` promotes via reviewed PR. There is no staging server | A test environment to try a release on before live |
| Legal | Testnet only | Legal review of terms, privacy and payments for each country before mainnet or real USDC |

## Known limits we state openly

- Verification is statistical, not a proof that training happened as claimed.
- GPU details are self-reported.
- Demand on the test network is ours. Nobody external is paying for jobs yet.
