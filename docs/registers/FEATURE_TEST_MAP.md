# Feature → acceptance-test map (EM-25-023)

Generated from the code by `scripts/gen_feature_test_map.py`; do not edit the CSVs by hand.

- `FEATURE_TEST_MAP.csv`: every server switch in `config_resolver.BASE["features"]`, its default, and the backend tests that name it.
- `ROUTE_TEST_MAP.csv`: every API route (method + path), its module, and the backend tests that call it.

On develop at generation time: 42 of 78 switches are named by a test, and 1,146 of 1,325 routes are called by a test (f-string URLs like {c['id']} now matched).

This is a lower bound, based on mentions. A test that reaches a route through a helper, or turns a switch on indirectly, is not counted. Being mentioned does not prove the behaviour is covered. Rows marked `untested` are the work list for EM-25-023. Re-run the script after merges:

    backend/.venv/bin/python scripts/gen_feature_test_map.py
