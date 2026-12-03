"""Offline tests for manually maintained local CSV series."""

import pytest

import financial_data as fd


def test_manual_series_import_idempotence_revision_and_sync_skip(tmp_path, monkeypatch):
    monkeypatch.setenv("FINANCIAL_DATA_HOME", str(tmp_path))
    fd.init()

    csv_file = tmp_path / "euro_fund.csv"
    csv_file.write_text("Date,VL\n2025-12-31,100.0\n2026-01-01,100.01\n", encoding="utf-8")

    fd.register_manual_series(
        "TEST_EURO_FUND",
        "Test Euro Fund (reconstructed daily)",
        frequency="D",
        unit="index points",
        currency="EUR",
        value_kind="reconstructed euro fund index level",
        adjustment="annual declared return interpolated daily",
    )

    first = fd.import_manual_csv("TEST_EURO_FUND", csv_file)
    assert first["status"] == "success" and first["rows_new"] == 2 and first["rows_modified"] == 0

    # Idempotent re-import
    repeat = fd.import_manual_csv("TEST_EURO_FUND", csv_file)
    assert repeat["rows_new"] == 0 and repeat["rows_modified"] == 0 and repeat["rows_ignored"] == 2

    # Revision + new date
    csv_file.write_text("Date,VL\n2025-12-31,100.0\n2026-01-01,100.02\n2026-01-02,100.03\n", encoding="utf-8")
    updated = fd.import_manual_csv("TEST_EURO_FUND", csv_file)
    assert updated["rows_new"] == 1 and updated["rows_modified"] == 1 and updated["rows_ignored"] == 1
    s = fd.get("TEST_EURO_FUND")
    assert s.loc["2026-01-01"] == pytest.approx(100.02)
    assert s.loc["2026-01-02"] == pytest.approx(100.03)

    # Automatic sync() / sync(due_only=True) skips manual series without error
    assert fd.sync() == []
    assert fd.sync(due_only=True) == []

    # Explicit remote sync of a manual series reports clear error
    explicit = fd.sync(["TEST_EURO_FUND"])[0]
    assert explicit["status"] == "error"
    assert "import_manual_csv" in explicit["error"]
