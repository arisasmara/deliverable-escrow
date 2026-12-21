# { "Depends": "py-genlayer:1jb45aa8ynh2a9c9xn3b7qqh8sm5q93hwfp7jqmwsfhh8jpz09h6" }
from genlayer import *
from dataclasses import dataclass


@gl.evm.contract_interface
class _Recipient:
    class View:
        pass

    class Write:
        pass


@allow_storage
@dataclass
class Escrow:
    funder: Address
    worker: Address
    spec: str
    amount: u256
    state: str
    attempts: u256
    evidence_url: str
    verdict: str
    reason: str


MAX_ATTEMPTS = 3
MAX_PAGE_CHARS = 4000


def _parse_verdict(raw) -> tuple:
    """Parse 'VERDICT | reason'; never trust raw LLM output."""
    if isinstance(raw, str) and "|" in raw:
        head, _, tail = raw.partition("|")
        candidate = head.strip().lower()
        if candidate in ("delivered", "not_delivered", "inconclusive"):
            return candidate, tail.strip()[:300]
    return "inconclusive", "Judge answer could not be parsed."


class DeliverableEscrow(gl.Contract):
    """Milestone escrow judged against live evidence.

    A funder locks GEN for a plain-language deliverable. The worker
    claims by submitting an evidence URL; the contract itself fetches
    that page inside the consensus block and validators judge, via the
    non-comparative Equivalence Principle, whether the fetched content
    shows the deliverable was actually delivered. Delivered releases
    the funds to the worker, not_delivered keeps the escrow open for
    another attempt, and inconclusive moves it to a disputed state
    where the funder decides. The funder can also accept manually at
    any time, or cancel before any claim is made.
    """

    escrows: TreeMap[str, Escrow]
    escrow_ids: DynArray[str]
    next_id: u256

    def __init__(self):
        self.next_id = u256(1)

    @gl.public.write.payable
    def create_escrow(self, worker: str, spec: str) -> str:
        amount = gl.message.value
        if amount == u256(0):
            raise gl.vm.UserError("escrow must be funded")
        cleaned = spec.strip()
        if len(cleaned) == 0:
            raise gl.vm.UserError("spec must not be empty")
        if len(cleaned) > 1000:
            raise gl.vm.UserError("spec too long")
        worker_addr = Address(worker)
        if worker_addr == gl.message.sender_address:
            raise gl.vm.UserError("worker must differ from funder")
        escrow_id = str(self.next_id)
        self.next_id = self.next_id + u256(1)
        self.escrows[escrow_id] = Escrow(
            funder=gl.message.sender_address,
            worker=worker_addr,
            spec=cleaned,
            amount=amount,
            state="open",
            attempts=u256(0),
            evidence_url="",
            verdict="",
            reason="",
        )
        self.escrow_ids.append(escrow_id)
        return escrow_id

    @gl.public.write
    def cancel_escrow(self, escrow_id: str) -> str:
        escrow = self._get(escrow_id)
        if gl.message.sender_address != escrow.funder:
            raise gl.vm.UserError("only the funder can cancel")
        if escrow.state != "open" or escrow.attempts != u256(0):
            raise gl.vm.UserError("escrow can no longer be cancelled")
        amount = escrow.amount
        escrow.amount = u256(0)
        escrow.state = "refunded"
        escrow.verdict = "cancelled"
        self.escrows[escrow_id] = escrow
        _Recipient(escrow.funder).emit_transfer(value=amount)
        return "refunded"

    @gl.public.write
    def accept_delivery(self, escrow_id: str) -> str:
        escrow = self._get(escrow_id)
        if gl.message.sender_address != escrow.funder:
            raise gl.vm.UserError("only the funder can accept")
        if escrow.state not in ("open", "disputed"):
            raise gl.vm.UserError("escrow is not awaiting acceptance")
        return self._release(escrow_id, escrow, "accepted_by_funder")

    @gl.public.write
    def resolve_dispute(self, escrow_id: str, release: bool) -> str:
        escrow = self._get(escrow_id)
        if gl.message.sender_address != escrow.funder:
            raise gl.vm.UserError("only the funder resolves disputes")
        if escrow.state != "disputed":
            raise gl.vm.UserError("escrow is not disputed")
        if release:
            return self._release(escrow_id, escrow, "dispute_released")
        amount = escrow.amount
        escrow.amount = u256(0)
        escrow.state = "refunded"
        escrow.verdict = "dispute_refunded"
        self.escrows[escrow_id] = escrow
        _Recipient(escrow.funder).emit_transfer(value=amount)
        return "refunded"

    @gl.public.write
    def submit_claim(self, escrow_id: str, evidence_url: str, note: str) -> str:
        escrow = self._get(escrow_id)
        if gl.message.sender_address != escrow.worker:
            raise gl.vm.UserError("only the worker can claim")
        if escrow.state != "open":
            raise gl.vm.UserError("escrow is not open for claims")
        if escrow.attempts >= u256(MAX_ATTEMPTS):
            raise gl.vm.UserError("claim attempts exhausted")
        url = evidence_url.strip()
        if not url.startswith("https://"):
            raise gl.vm.UserError("evidence URL must start with https://")
        if len(url) > 500:
            raise gl.vm.UserError("evidence URL too long")
        cleaned_note = note.strip()[:500]
        spec = escrow.spec

        def get_input() -> str:
            page = gl.nondet.web.render(url, mode="text")
            return (
                "DELIVERABLE SPEC:\n" + spec + "\n\n"
                + "WORKER NOTE:\n" + cleaned_note + "\n\n"
                + "EVIDENCE PAGE (" + url + "):\n"
                + page[:MAX_PAGE_CHARS]
            )

        raw = gl.eq_principle.prompt_non_comparative(
            get_input,
            task=(
                "You are an impartial escrow judge. Decide strictly "
                "from the fetched evidence page whether the "
                "deliverable spec has been delivered. The worker "
                "note is a claim, not proof. Answer delivered only "
                "if the page content itself clearly shows the "
                "deliverable exists and matches the spec, "
                "not_delivered if the page clearly shows it does "
                "not, or inconclusive if the page is unreachable, "
                "empty, or too vague to judge. Reply with exactly "
                "one line: VERDICT | one short sentence explaining "
                "why. VERDICT is one of: delivered, not_delivered, "
                "inconclusive."
            ),
            criteria=(
                "One line only: delivered, not_delivered, or "
                "inconclusive, then ' | ' and one short sentence. "
                "The verdict must be a defensible reading of the "
                "fetched evidence page against the spec, and the "
                "sentence must refer to concrete page content, not "
                "to the worker note alone."
            ),
        )
        verdict, reason = _parse_verdict(raw)
        escrow.attempts = escrow.attempts + u256(1)
        escrow.evidence_url = url
        escrow.verdict = verdict
        escrow.reason = reason
        if verdict == "delivered":
            return self._release(escrow_id, escrow, "delivered")
        if verdict == "inconclusive" or escrow.attempts >= u256(MAX_ATTEMPTS):
            escrow.state = "disputed"
        self.escrows[escrow_id] = escrow
        return verdict

    @gl.public.view
    def get_escrow(self, escrow_id: str) -> str:
        if escrow_id not in self.escrows:
            return "not found"
        e = self.escrows[escrow_id]
        return (
            "id=" + escrow_id
            + " funder=" + str(e.funder)
            + " worker=" + str(e.worker)
            + " state=" + e.state
            + " amount=" + str(e.amount)
            + " attempts=" + str(e.attempts)
            + " spec=" + e.spec
            + " evidence_url=" + e.evidence_url
            + " verdict=" + e.verdict
            + " reason=" + e.reason
        )

    @gl.public.view
    def total_escrows(self) -> u256:
        return u256(len(self.escrow_ids))

    @gl.public.view
    def list_escrow_ids(self) -> str:
        out = ""
        for eid in self.escrow_ids:
            if out != "":
                out = out + ","
            out = out + eid
        return out

    def _get(self, escrow_id: str) -> Escrow:
        if escrow_id not in self.escrows:
            raise gl.vm.UserError("escrow not found")
        return self.escrows[escrow_id]

    def _release(self, escrow_id: str, escrow: Escrow, verdict: str) -> str:
        amount = escrow.amount
        escrow.amount = u256(0)
        escrow.state = "released"
        escrow.verdict = verdict
        self.escrows[escrow_id] = escrow
        if amount != u256(0):
            _Recipient(escrow.worker).emit_transfer(value=amount)
        return "released"
