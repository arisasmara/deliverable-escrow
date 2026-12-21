# DeliverableEscrow — GenLayer Intelligent Contract

A milestone escrow that judges delivery against **live evidence**: the
contract itself fetches the worker's evidence URL inside the consensus
block, and validators decide whether the fetched page shows the
deliverable was actually delivered.

Deployed on GenLayer Studionet:
`0x013Eb3011D99ffE4e33f063a8C558d2832BD04D5`
Deploy tx: `0x1673c82dc47839b82f1ef400e389c00e091c346faba5478da984b51ab35c0396`

## Why this needs an Intelligent Contract

A normal escrow can only release on a signature, a hash preimage, or a
trusted oracle. "Did the freelancer actually publish the report /
ship the repo / post the article?" is a subjective question about
unstructured web content. DeliverableEscrow answers it on-chain:
the evidence page is fetched by validators, not supplied as text by
either party, so neither side can fabricate what the judge sees.

## Lifecycle

```
create_escrow(worker, spec)  payable, funder locks GEN
        |
        v
      open ---- cancel_escrow (funder, before any claim) ---> refunded
        |
        | submit_claim(evidence_url, note)  worker only, max 3 attempts
        v
   AI consensus verdict on the fetched page
        |-- delivered     -> released (funds to worker)
        |-- not_delivered -> stays open for another attempt
        |-- inconclusive  -> disputed
        |                     |-- resolve_dispute(release=true)  -> released
        |                     |-- resolve_dispute(release=false) -> refunded
        |
   accept_delivery (funder, any time while open/disputed) -> released
```

## How consensus is used

`submit_claim` uses the **non-comparative Equivalence Principle**
(`gl.eq_principle.prompt_non_comparative`) in its source-grounded
form: the input function runs on leader and validators alike and
fetches the evidence page with `gl.nondet.web.render(url, mode="text")`
(truncated to 4,000 chars). The leader's LLM proposes one line —
`delivered | reason`, `not_delivered | reason`, or
`inconclusive | reason` — and each validator checks that verdict
against the page it fetched itself, under criteria requiring the
reason to cite concrete page content, not the worker's note. The
worker note is explicitly treated as a claim, not proof.

Deterministic guards around the non-deterministic core:

- LLM output is parsed and validated in plain Python
  (`_parse_verdict`); anything off-format becomes `inconclusive`,
  never a release.
- Evidence URLs must be `https://` and length-capped; specs and
  notes are length-capped.
- Only the named worker can claim, only the funder can cancel,
  accept, or resolve a dispute; worker must differ from funder.
- Claim attempts are capped at 3; exhausting them (or an
  inconclusive verdict) moves the escrow to `disputed` instead of
  locking funds forever.
- State and amount are zeroed before `emit_transfer` is emitted
  (checks-effects-interactions), so a payout cannot be replayed.
  External-message transfers execute on transaction finalization.

## Methods

Write: `create_escrow(worker, spec)` (payable), `submit_claim(id,
evidence_url, note)`, `accept_delivery(id)`, `cancel_escrow(id)`,
`resolve_dispute(id, release)`.
View: `get_escrow(id)`, `total_escrows()`, `list_escrow_ids()`.

## Verified end-to-end on Studionet (21 Dec 2026)

1. Escrow #1 created with 0.001 GEN, spec: "Publish a public GitHub
   repository named pledgekeeper containing a GenLayer Intelligent
   Contract for judging pledges."
   Tx `0x001d7ab6f79c63f78eb05628f715ef121a401f5fa49fc1490f49f4327e60789e`
2. Worker claimed with evidence `https://github.com/arisasmara/pledgekeeper`.
   Tx `0x520712a5c6759809ee16046b0bd25142bed24742834089908ccefb8ae6fed161`
3. Consensus verdict: `delivered` — "The public pledgekeeper
   repository lists contract.py and describes its GenLayer contract
   for judging pledges as kept, broken, or unclear." State became
   `released`, amount zeroed, payout emitted to the worker.

## Develop

- `contract.py` — the whole contract, single file. First line pins
  the GenVM Python runner; networks reject unversioned aliases.
- `genvm-lint check contract.py` — lint + SDK validation (passes,
  8 methods: 5 write, 3 view).
- `python3 tests/test_parse_verdict.py` — unit tests for the pure
  verdict parser (stubbed `genlayer` module, no GenVM needed).
- `deploy.mjs` / `verify.mjs` — genlayer-js deploy and end-to-end
  verification scripts for Studionet.

## Limits

The judge sees only the fetched page text (first 4,000 chars), so
deliverables behind logins or heavy JavaScript will read as
inconclusive and fall back to funder resolution. That fallback is
deliberate: uncertainty routes to a human decision, never to an
automatic payout.
