# Portal submission draft — Intelligent Contracts (copy-ready, English)

**Title:**
DeliverableEscrow — milestone escrow judged against live evidence URLs

**Description:**
DeliverableEscrow is a standalone Intelligent Contract primitive for
paying for plain-language deliverables. A funder locks GEN with
`create_escrow(worker, spec)`; the worker claims with
`submit_claim(id, evidence_url, note)`, and the contract itself
fetches the evidence page inside the consensus block
(`gl.nondet.web.render`) so neither party can fabricate what the
judge sees. Validators reach consensus via the source-grounded
non-comparative Equivalence Principle
(`gl.eq_principle.prompt_non_comparative`): the leader proposes
delivered / not_delivered / inconclusive with a one-sentence reason,
and validators check it against the page they fetched themselves,
with criteria requiring the reason to cite concrete page content
rather than the worker's note. Delivered releases the funds to the
worker via `emit_transfer`; not_delivered keeps the escrow open
(max 3 attempts); inconclusive or exhausted attempts move it to a
disputed state the funder resolves, so funds can never lock forever.
The funder can also accept manually or cancel before any claim.
Deterministic guards wrap the non-deterministic core: LLM output is
parsed and validated in plain Python (off-format becomes
inconclusive, never a release), URLs must be https and length-capped,
roles are enforced per method, and state is zeroed before payout is
emitted.

Deployed on GenLayer Studionet at
0x013Eb3011D99ffE4e33f063a8C558d2832BD04D5 and verified end-to-end:
escrow #1 (0.001 GEN) for publishing a public GitHub repository was
claimed with the repository URL as evidence, consensus returned
"delivered" citing the repository contents, and the escrow state
became released with the payout emitted to the worker.

**Evidence:**
- Contract: 0x013Eb3011D99ffE4e33f063a8C558d2832BD04D5 (Studionet)
- Deploy tx: 0x1673c82dc47839b82f1ef400e389c00e091c346faba5478da984b51ab35c0396
- Create escrow tx: 0x001d7ab6f79c63f78eb05628f715ef121a401f5fa49fc1490f49f4327e60789e
- Claim + verdict tx: 0x520712a5c6759809ee16046b0bd25142bed24742834089908ccefb8ae6fed161
- Source repo: https://github.com/arisasmara/deliverable-escrow
