"""Unit tests for the pure verdict parser (no GenVM needed).

Run: python3 -m pytest tests/  (or plain python3 tests/test_parse_verdict.py)
The genlayer module only exists inside GenVM, so a minimal stub is
injected before importing the contract source.
"""
import importlib.util
import sys
import types


def _load_contract():
    stub = types.ModuleType("genlayer")

    class _Any:
        def __init__(self, *a, **k):
            pass

        def __call__(self, *a, **k):
            return _Any()

        def __getattr__(self, name):
            return _Any()

    class _Gl:
        Contract = object

        def __getattr__(self, name):
            return _Any()

    stub.gl = _Gl()
    stub.Address = str
    stub.TreeMap = dict
    stub.DynArray = list
    stub.u256 = int
    stub.allow_storage = lambda cls: cls
    sys.modules["genlayer"] = stub
    spec = importlib.util.spec_from_file_location(
        "contract", "contract.py"
    )
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


contract = _load_contract()
parse = contract._parse_verdict


def test_delivered():
    verdict, reason = parse("delivered | Page shows the finished report.")
    assert verdict == "delivered"
    assert reason == "Page shows the finished report."


def test_not_delivered_case_insensitive():
    verdict, _ = parse("NOT_DELIVERED | Page is an empty placeholder.")
    assert verdict == "not_delivered"


def test_garbage_is_inconclusive():
    assert parse("sure, looks done!")[0] == "inconclusive"
    assert parse("")[0] == "inconclusive"
    assert parse(None)[0] == "inconclusive"
    assert parse("maybe | unclear wording")[0] == "inconclusive"


def test_reason_truncated():
    _, reason = parse("delivered | " + "x" * 500)
    assert len(reason) == 300


if __name__ == "__main__":
    test_delivered()
    test_not_delivered_case_insensitive()
    test_garbage_is_inconclusive()
    test_reason_truncated()
    print("all tests passed")
