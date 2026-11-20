"""Smoke test du squelette ; pas un test de fonctionnalités non implémentées."""


def test_import():
    import financial_data

    assert financial_data.__version__ == "0.0.1"
