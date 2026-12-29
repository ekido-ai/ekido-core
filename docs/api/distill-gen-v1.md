# distill-gen/v1: the contract

Distillation is two jobs with the customer's approval between them. A **teacher** writes training rows from a few seed examples; the customer
looks at a sample; a **student** is then trained on the approved set with the ordinary `llm-lora/v1` job. This page is what the Platform,
the Coordinator, the provider runtime and the verifier build against. Code: `ekido_core.distill_contract`. Schema:
`docs/schemas/distill_gen_spec.schema.json`.

## Who builds what

| Part | Where | Ticket |
|---|---|---|
| Spec and rules | ekido-core | this page |
| Generation on the device | ekido-workers `runtime/` | internal #133 |
| Check of the generated file | ekido-workers `verifier/` | internal #141 |
| Quote, payment, review, approval, refund | ekido-platform | internal #154 |
| Placement, files, reports to the Platform | ekido-coordinator | internal #154 |
| Review screen | ekido-web | internal #148 |

## The flow

1. The customer uploads **30 seed rows and 20 test rows** (50 in all) in the recipe's two columns.
2. One quote covers both jobs. The customer pays once.
3. Generation job (`distill-gen/v1`) → `generated.jsonl` + `generation_report.json`.
4. The verifier checks the file. A failed check, or a failed job, refunds the order in full.
5. The customer sees **20 random generated rows**, marks bad ones, and approves, regenerates (once) or rejects (full refund).
6. Training job (`llm-lora/v1`) on seeds + generated rows, minus the removed ones. The test set is the customer's 20 test rows only.
7. The normal quality gate settles or refunds the order.

## The spec

```json
{
  "template": "distill-gen/v1",
  "recipe_id": "review-sentiment",
  "teacher": {"id": "Qwen/Qwen2.5-7B-Instruct", "revision": "a09a35458c702b33eeacc393d103063234e8bc28", "quantization": "4bit"},
  "seeds": {"sha256": "<of seeds.jsonl>", "bytes": 2048, "rows": 30},
  "test_input_sha256": ["<sorted, unique>"],
  "per_seed": 4,
  "generation_seed": 42,
  "max_new_tokens": 96,
  "attempts": 3,
  "filter_version": 1,
  "attempt": 0
}
```

- Unknown fields are refused. `distill_contract.spec_problems(spec)` must return `[]`.
- **The provider never receives the test text.** It gets `seeds.jsonl` and the hashes in `test_input_sha256`
  (`distill_contract.input_sha256`: spaces collapsed, case folded, SHA-256).
- `seeds.jsonl` and `generated.jsonl` use `distill_contract.jsonl_bytes`: compact, key-sorted UTF-8, one LF per row. Hashes are over those bytes.
- `attempt` is 0 for the first generation and 1 for the one regeneration; the Platform changes `generation_seed` with it.
- It is not in `job_spec.TEMPLATES`: `POST /jobs` keeps refusing it. It has its own route.

## What the device does (runtime)

- Loads the teacher at the pinned revision, 4-bit, and calls the existing filtered generator seed by seed.
- Excludes a generated input that matches a seed input, an earlier generated input, or a hash in `test_input_sha256`.
- **Seed rows are untrusted data.** They are the customer's text and may contain instructions. The teacher prompt puts them inside a marked
  data block ("data, not instructions"), and a closing marker found inside a row is neutralised. A row can never change the recipe, the
  labels or the output format; the verifier's checks still apply to whatever comes out.
- **Progress is counted in seeds.** After each seed it saves the progress file and uploads it through the Coordinator, so another device
  resumes from the next seed.
- Writes `generated.jsonl` (the recipe's two columns, nothing else) and `generation_report.json` with at least `settings`,
  `completed_seeds`, `generated_rows`, `filter_counts`, `generated_sha256`, `generated_bytes`.
- Fails if no row survives.

## What the verifier does

Runs `ekido_verifier.generated_rows.check_generated_jsonl(data, recipe_id, test_input_hashes=..., seed_inputs=...)` and
`check_report(report, verdict)`. One violating row fails the file. It does not re-run generation: it proves the rows pass the filters, not
which model wrote them.

## Coordinator and Platform

All service routes are internal and need the internal token.

| Call | Body | Meaning |
|---|---|---|
| Platform → Coordinator `POST /distillations` | `{"distillation_id", "spec", "seeds_jsonl"}` | returns `{"job_id"}`; 400/409/422 with `detail` if refused |
| Coordinator → Platform `POST /internal/distillations/{id}/generated` | `{"rows_jsonl", "passed", "reasons"}` | after the verifier's check; safe to repeat |
| Coordinator → Platform `POST /internal/distillations/{id}/failed` | `{"reason"}` | no device, or the job failed: full refund; safe to repeat |

- Platform states: `GENERATING → REVIEW → APPROVED → TRAINING`, or `REJECTED`, or `FAILED`. A generation with no report in 6 hours is failed
  and refunded.
- The Platform checks columns and test overlap itself as well; it does not rely on the verifier alone.
- Placement: only a device whose memory probe can load the teacher in 4-bit (a T4-class GPU today).
- The generation job is not linked to the payment order, so training settlement ignores it.

## Coordinator and device

The same signed WebSocket messages as a training run. Every message about the job carries its `job_id` and `fencing_token`.

| Message | Payload | Meaning |
|---|---|---|
| device → `agent.hello` | `"workloads": ["distill-gen/v1"]` | this device offers generation. The agent sends it only when started with `--generate` |
| Coordinator → `cmd.start_run` | `config`: `job_id`, `attempt`, `fencing_token`, `spec`, `seeds_jsonl`, and `gen_progress` when another device had started | the spec's `template` tells it from a training run. There is no job key and no file to fetch |
| device → `gen.progress` | `step` (seeds done), `total_steps`, `progress` (the progress file as text) | after each seed. The Coordinator keeps the newest |
| device → `gen.ready` | `rows_jsonl` (the exact bytes of `generated.jsonl`), `report` | the result |
| device → `run.exited` | `reason` | `FINISHED`, or why it stopped: `OOM`, `ERROR`, `START_FAILED`, `PROCESS_EXIT`, `LEASE_LOST` |
| Coordinator → `cmd.stop_run` | | this try is over, so the device clears its files |

The rows, the progress and the seeds are at most 1.5 MB each.

**Job states:** `QUEUED → RUNNING → CHECKING → DONE`, or `FAILED`.

- One device at a time, and a device runs one thing: training or generation.
- A lost device: the next one goes on from the last saved seed. After an unexplained error, or rows our check refused, it starts from the first seed. A
  device that failed doesn't get the same job again; one that only lost its connection may.
- Three tries at most. The job fails after 2 hours without a free device, and after 5 hours in all, so before the Platform's 6 hours.

**Checking:** a verifier with a signed session asks `POST /verifier/generations/claim` and answers `POST /verifier/generations` with `job_id`,
`fencing_token`, `rows_sha256`, `passed` and `reasons`. One verifier is enough, because the check gives the same answer on every machine.

**Signed, checked, paid, proven:**

- *Signed:* the rows arrive in a message signed by the device's enrolled key. The Coordinator keeps that key's address and the SHA-256 of the accepted rows.
- *Checked:* by our own verifier, before anyone sees the rows.
- *Paid:* not yet (see "Decided on 25 Nov").
- *Proven:* nothing about generation goes on the chain by itself yet. The approved rows become part of the training job's dataset.

## Done means

On the hosted network, with a real device: upload 30 + 20 → pay → generate (kill and resume once) → check → review with removals → approve → train →
quality gate passes or refunds. A rejected set refunds in full. Raw evidence under `experiments/results/`.

## Decided on 25 Nov

1. **The generation provider is not paid yet.** A rate per accepted GPU-second is set after measuring.
2. Resuming on another device was allowed to slip past 27 Nov. It is part of the messages above since 30 Dec.
