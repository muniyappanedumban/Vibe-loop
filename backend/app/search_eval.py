"""FSI-9 · Search / recommendation quality metrics (spec §16). Pure functions, used by the acceptance test
(tests/test_fsi_evaluation.py) on a controlled dataset and reported in docs/FSI_EVALUATION.md.
  precision_at_k, recall_at_k, ndcg_at_k (binary relevance), exact_match_success, zero_result_rate"""
import math


def precision_at_k(got: list, relevant: set, k: int) -> float:
    top = got[:k]; return (sum(1 for x in top if x in relevant) / len(top)) if top else 0.0

def recall_at_k(got: list, relevant: set, k: int) -> float:
    return (sum(1 for x in got[:k] if x in relevant) / len(relevant)) if relevant else 1.0

def ndcg_at_k(got: list, relevant: set, k: int) -> float:
    dcg = sum(1 / math.log2(i + 2) for i, x in enumerate(got[:k]) if x in relevant)
    ideal = sum(1 / math.log2(i + 2) for i in range(min(k, len(relevant))))
    return dcg / ideal if ideal else 1.0

def exact_match_success(cases: list[tuple[list, object]]) -> float:
    """Share of queries whose exact target is ranked first."""
    return sum(1 for got, target in cases if got and got[0] == target) / len(cases) if cases else 1.0

def zero_result_rate(results: list[list]) -> float:
    return sum(1 for r in results if not r) / len(results) if results else 0.0
