"""Every operationId in the OpenAPI document is unique (the security scan imports it)."""
from collections import Counter
from app.main import app


def test_operation_ids_are_unique():
    ids = [op.get("operationId") for p in app.openapi()["paths"].values() for op in p.values() if isinstance(op, dict)]
    twice = sorted(k for k, n in Counter(ids).items() if n > 1)
    assert not twice, twice
