"""R123: the Trust & Seals price lines exist under the codes trust.py asks for, with no amount and OFF."""
from app import price_book as P


def test_trust_lines_have_the_codes_trust_reads_and_start_off():
    codes = {P.code_of(s, n) for s, _a, n, _r, _f in P.SEED if s == "trust"}
    assert {"trust.realmark.spark.1m.glow", "trust.realmark.nova.12m.both", "trust.seal_check.maker", "trust.trustcheck.local"} <= codes and len(codes) == 56
    assert all(len(c) <= 60 and P.status_of("trust", c) == "proposed" for c in codes)
    assert len(P.seed_codes()) == len(P.SEED)      # no two lines share a code
