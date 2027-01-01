"""
tests/cost_prep/test_g0_frozen_fixtures.py — Green G0 verification suite for
frozen synthetic invoices, replay scenarios, acceptance rubric, taxonomy
separation, exact minor-unit reconciliation, and public-repo hygiene.
"""

from __future__ import annotations

import re

from tests.cost_prep.replay_harness import (
    FIXTURES_DIR,
    allocate_invoice_gross_minor,
    convert_minor_to_eur_minor,
    fx_age_days,
    load_json_fixture,
    load_text_fixture,
    reconcile_invoice,
)


def test_g0_taxonomy_covers_all_ten_required_billing_concepts():
    data = load_json_fixture("synthetic_invoices.json")
    required = {
        "billed_actual",
        "accrued_estimate",
        "budget",
        "payment",
        "run_rate",
        "credits_tax",
        "currency_fx",
        "incomplete_unknown",
        "allocation",
        "historic_correction",
    }
    assert set(data["taxonomy"]["record_kinds"]) == required
    assert len(data["taxonomy"]["non_double_counting_rules"]) >= 5


def test_g0_every_synthetic_invoice_reconciles_to_exact_minor_units():
    data = load_json_fixture("synthetic_invoices.json")
    fx_by_id = {r["rate_id"]: r for r in data["fx_rates"]}
    expected_native = data["expected_totals"]["complete_invoices_native"]
    expected_eur = data["expected_totals"]["complete_invoices_eur_minor"]

    for inv in data["invoices"]:
        calc = reconcile_invoice(inv)
        assert calc == inv["declared_totals"], f"Mismatch in {inv['invoice_id']}"
        if inv["coverage"] == "complete":
            iid = inv["invoice_id"]
            assert expected_native[iid]["currency"] == inv["currency"]
            assert expected_native[iid]["total_minor"] == calc["invoice_total_minor"]
            fx = fx_by_id[inv["fx_rate_id"]]
            assert fx["base_currency"] == inv["currency"]
            assert fx["quote_currency"] == "EUR"
            eur_minor = convert_minor_to_eur_minor(
                calc["invoice_total_minor"], fx["rate"]
            )
            assert eur_minor == expected_eur[iid], f"EUR mismatch for {iid}"
        else:
            # Unknown is never zero
            assert inv["declared_totals"]["invoice_total_minor"] is None
            assert inv["declared_totals"]["tax_minor"] is None


def test_g0_allocation_plus_unallocated_equals_gross_billed_total_without_duplication():
    data = load_json_fixture("synthetic_invoices.json")
    rules = {r["rule_id"]: r for r in data["allocation_rules"]}
    inv_by_id = {i["invoice_id"]: i for i in data["invoices"]}

    alloc_sep = allocate_invoice_gross_minor(inv_by_id["INV-FLY-2026-09"], rules)
    exp_sep = data["expected_totals"]["inv_fly_2026_09_gross_allocation_usd_minor"]
    assert alloc_sep["proj-synth-alpha"] == exp_sep["proj-synth-alpha"]
    assert alloc_sep["proj-synth-beta"] == exp_sep["proj-synth-beta"]
    assert alloc_sep["proj-synth-archive"] == exp_sep["proj-synth-archive"]
    assert alloc_sep["unallocated"] == exp_sep["unallocated"]
    assert sum(alloc_sep.values()) == exp_sep["reconciled_gross_subtotal_minor"]

    alloc_oct = allocate_invoice_gross_minor(inv_by_id["INV-FLY-2026-10"], rules)
    exp_oct = data["expected_totals"]["inv_fly_2026_10_gross_allocation_usd_minor"]
    assert alloc_oct["proj-synth-alpha"] == exp_oct["proj-synth-alpha"]
    assert alloc_oct["proj-synth-beta"] == exp_oct["proj-synth-beta"]
    assert alloc_oct["proj-synth-archive"] == exp_oct["proj-synth-archive"]
    assert alloc_oct["unallocated"] == exp_oct["unallocated"]
    assert sum(alloc_oct.values()) == exp_oct["reconciled_gross_subtotal_minor"]


def test_g0_historic_correction_preserves_original_invoice_and_reconciles_net():
    data = load_json_fixture("synthetic_invoices.json")
    inv_by_id = {i["invoice_id"]: i for i in data["invoices"]}
    orig = inv_by_id["INV-FLY-2026-10"]
    corr = inv_by_id["INV-FLY-2026-10-CORR1"]

    assert orig["record_kind"] == "billed_actual"
    assert corr["record_kind"] == "historic_correction"
    assert corr["corrects_invoice_id"] == orig["invoice_id"]

    net_usd = (
        orig["declared_totals"]["invoice_total_minor"]
        + corr["declared_totals"]["invoice_total_minor"]
    )
    assert net_usd == data["expected_totals"]["net_fly_2026_10_after_correction_usd_minor"]

    exp_eur = data["expected_totals"]["complete_invoices_eur_minor"]
    net_eur = exp_eur["INV-FLY-2026-10"] + exp_eur["INV-FLY-2026-10-CORR1"]
    assert net_eur == data["expected_totals"]["net_fly_2026_10_after_correction_eur_minor"]


def test_g0_run_rate_uses_only_complete_periods_and_warns_under_three_months():
    data = load_json_fixture("synthetic_invoices.json")
    exp_eur = data["expected_totals"]["complete_invoices_eur_minor"]
    rr = data["expected_totals"]["fly_complete_months_for_run_rate"]

    fly_complete = [
        i for i in data["invoices"] if i["provider"] == "fly.io" and i["coverage"] == "complete"
    ]
    fly_incomplete = [
        i for i in data["invoices"] if i["provider"] == "fly.io" and i["coverage"] != "complete"
    ]
    included_periods = sorted({i["billing_period"] for i in fly_complete})
    excluded_periods = sorted({i["billing_period"] for i in fly_incomplete})

    assert included_periods == rr["included_periods"]
    assert excluded_periods == rr["excluded_incomplete_periods"]
    assert len(included_periods) == rr["complete_month_count"] == 2
    assert rr["warning_fewer_than_three_complete_months"] is True

    two_month_net = sum(exp_eur[i["invoice_id"]] for i in fly_complete)
    assert two_month_net == rr["two_month_net_eur_minor"]
    monthly_avg = two_month_net // len(included_periods)
    assert monthly_avg == rr["monthly_average_eur_minor"]
    assert monthly_avg * 12 == rr["annualised_run_rate_eur_minor"]

    # Estate complete YTD across USD + GBP + EUR (only after dated FX conversion)
    assert sum(exp_eur.values()) == data["expected_totals"]["estate_complete_ytd_eur_minor"]


def test_g0_fx_staleness_detection_flags_march_2026_hardcoded_rate():
    data = load_json_fixture("synthetic_invoices.json")
    threshold = data["fx_staleness_threshold_days"]
    stale_rate = next(
        r for r in data["fx_rates"] if r["rate_id"] == "fx-usd-eur-2026-03-15-stale"
    )
    age = fx_age_days(stale_rate["rate_date"], data["frozen_date"])
    assert age == stale_rate["age_days_as_of_2026_12_30"] == 290
    assert age > threshold
    assert stale_rate["stale_as_of_2026_12_30"] is True


def test_g0_acceptance_rubric_covers_all_eight_cost_defects_and_deploy_history():
    rubric = load_json_fixture("acceptance_rubric.json")
    ids = [d["id"] for d in rubric["defects"]]
    expected_ids = [
        "DEF-COST-01",
        "DEF-COST-02",
        "DEF-COST-03",
        "DEF-COST-04",
        "DEF-COST-05",
        "DEF-COST-06",
        "DEF-COST-07",
        "DEF-COST-08",
        "DEF-DB-01",
    ]
    assert ids == expected_ids


def test_g0_frozen_fixtures_contain_zero_live_secrets_or_private_identifiers():
    forbidden_patterns = [
        r"fo1_[A-Za-z0-9_-]{10,}",     # Fly.io token prefix
        r"sk-ant-[A-Za-z0-9_-]{10,}",  # Anthropic key prefix
        r"ghp_[A-Za-z0-9]{10,}",       # GitHub PAT prefix
        r"foxxelabs\.ie",
        r"rialu\.ie",
        r"cybersafer\.uk",
        r"anseo\.irish",
        r"@gmail\.com",
        r"@foxxelabs",
    ]
    for path in sorted(FIXTURES_DIR.iterdir()):
        if not path.is_file():
            continue
        content = load_text_fixture(path.name)
        for pat in forbidden_patterns:
            assert not re.search(pat, content), (
                f"Forbidden real/sensitive pattern {pat!r} matched in fixture {path.name}"
            )
