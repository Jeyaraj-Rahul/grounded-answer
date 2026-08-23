"""
Day 2 test suite — Amendment No. 2026-01 date-aware policy reasoning.

All 12 scenarios test deterministic short-circuit handlers (no Ollama calls needed)
or verify that the correct refusal/conflict is returned.

Clause IDs used come exclusively from the policy manual and Amendment No. 2026-01:
  §4.3.2  — change-of-circumstances reporting deadline
  §5.Transitional — Amendment §5 transitional provisions
  §6.4.1  — earnings disregard
  §6.4.2  — disregard applies once per household
  §6.6.1  — income thresholds table
  §7.4.3  — apportionment for periods less than one month
  §9.1.4  — overpayment waiver reporting period
  §10.5.2 — sanction rate
  §10.5.3A — new sanction exception (failure to report that would increase award)
"""
from __future__ import annotations

import pytest

from app.config import Settings
from app.main import answer, build_retriever, render
from app.models import Status

# Build the retriever once for the entire module (loads both manual + amendment)
_settings = Settings()
_retriever = build_retriever(_settings)

S = chr(0xA7)  # § symbol helper


# ---------------------------------------------------------------------------
# 1. Pre-amendment earnings disregard
#    §5.1: determination date governs — before 1 Mar 2026 → $120/month (§6.4.1)
# ---------------------------------------------------------------------------
def test_earnings_disregard_pre_amendment():
    q = "How much employment income is disregarded for a claim determined on 15 February 2026?"
    resp = answer(q, _retriever, _settings)
    assert resp.status is Status.ANSWERED
    cited = {c.clause_id for c in resp.citations}
    assert S + "6.4.1" in cited
    assert "$120" in resp.answer


# ---------------------------------------------------------------------------
# 2. Post-amendment earnings disregard
#    §5.1: determination on or after 1 Mar 2026 → $175/month (amended §6.4.1)
# ---------------------------------------------------------------------------
def test_earnings_disregard_post_amendment():
    q = "How much employment income is disregarded for a claim determined on 10 March 2026?"
    resp = answer(q, _retriever, _settings)
    assert resp.status is Status.ANSWERED
    cited = {c.clause_id for c in resp.citations}
    assert S + "6.4.1" in cited
    assert "$175" in resp.answer


# ---------------------------------------------------------------------------
# 3. Missing date for earnings disregard → DATE_REQUIRED refusal
#    The system must not guess which version applies without a determination date.
# ---------------------------------------------------------------------------
def test_earnings_disregard_missing_date_refuses():
    q = "Which earnings disregard applies to my claim, $120 or $175?"
    resp = answer(q, _retriever, _settings)
    assert resp.status is Status.REFUSED
    assert resp.refusal_reason == "DATE_REQUIRED"


# ---------------------------------------------------------------------------
# 4. Pre-amendment reporting deadline (change before 1 Mar 2026)
#    §5.2: change date governs → 10 calendar days (§4.3.2 original)
# ---------------------------------------------------------------------------
def test_reporting_deadline_pre_amendment():
    q = ("My change of circumstances occurred on 10 February 2026. "
         "How many days do I have to report it?")
    resp = answer(q, _retriever, _settings)
    assert resp.status is Status.ANSWERED
    cited = {c.clause_id for c in resp.citations}
    assert S + "4.3.2" in cited
    assert "10" in resp.answer


# ---------------------------------------------------------------------------
# 5. Post-amendment reporting deadline (change on/after 1 Mar 2026)
#    §5.2: change date governs → 14 calendar days (amended §4.3.2)
# ---------------------------------------------------------------------------
def test_reporting_deadline_post_amendment():
    q = ("My change of circumstances occurred on 5 March 2026. "
         "How many days do I have to report it?")
    resp = answer(q, _retriever, _settings)
    assert resp.status is Status.ANSWERED
    cited = {c.clause_id for c in resp.citations}
    assert S + "4.3.2" in cited
    assert "14" in resp.answer


# ---------------------------------------------------------------------------
# 6. Undated reporting question still produces CONFLICT (Day-1 preservation)
#    §4.3.2 (10 days) vs §9.1.4 (30 days) is a genuine base-manual conflict
#    when no date is provided. Must NOT be resolved by the deadline helper.
# ---------------------------------------------------------------------------
def test_undated_reporting_deadline_still_conflicts():
    q = "How long do I have to report a change of circumstances?"
    resp = answer(q, _retriever, _settings)
    assert resp.status is Status.CONFLICT
    cited = {c.clause_id for c in resp.citations}
    assert S + "4.3.2" in cited
    assert S + "9.1.4" in cited


# ---------------------------------------------------------------------------
# 7. Pre-amendment income threshold (determined before 1 Mar 2026)
#    §5.1: determination date governs → original §6.6.1 table
# ---------------------------------------------------------------------------
def test_income_threshold_pre_amendment():
    q = ("What is the income threshold for a household with 3 members "
         "for a determination made on 1 January 2026?")
    resp = answer(q, _retriever, _settings)
    assert resp.status is Status.ANSWERED
    cited = {c.clause_id for c in resp.citations}
    assert S + "6.6.1" in cited
    assert "$2,000" in resp.answer  # original 3-person threshold


# ---------------------------------------------------------------------------
# 8. Post-amendment income threshold (determined on/after 1 Mar 2026)
#    §5.1: determination date governs → amended §6.6.1 table
# ---------------------------------------------------------------------------
def test_income_threshold_post_amendment():
    q = ("What is the income threshold for a household with 3 members "
         "for a determination made on 15 March 2026?")
    resp = answer(q, _retriever, _settings)
    assert resp.status is Status.ANSWERED
    cited = {c.clause_id for c in resp.citations}
    assert S + "6.6.1" in cited
    assert "$2,075" in resp.answer  # amended 3-person threshold


# ---------------------------------------------------------------------------
# 9. Spanning claim — income threshold
#    §5.3: both versions apply per day; §7.4.3 apportionment
# ---------------------------------------------------------------------------
def test_income_threshold_spanning_claim():
    q = ("What income threshold applies to a household with 2 members "
         "for a claim spanning from 15 February 2026 to 15 April 2026?")
    resp = answer(q, _retriever, _settings)
    assert resp.status is Status.ANSWERED
    cited = {c.clause_id for c in resp.citations}
    assert S + "6.6.1" in cited
    assert S + "5.Transitional" in cited
    assert S + "7.4.3" in cited
    # Both figures should appear
    assert "$1,590" in resp.answer  # original 2-person threshold
    assert "$1,650" in resp.answer  # amended 2-person threshold


# ---------------------------------------------------------------------------
# 10. Pre-amendment sanction rate
#     §5.1: determination date governs → 20% (§10.5.2 original)
# ---------------------------------------------------------------------------
def test_sanction_rate_pre_amendment():
    q = ("By what percentage is the award reduced under a sanction "
         "for a determination made on 1 February 2026?")
    resp = answer(q, _retriever, _settings)
    assert resp.status is Status.ANSWERED
    cited = {c.clause_id for c in resp.citations}
    assert S + "10.5.2" in cited
    assert "20" in resp.answer


# ---------------------------------------------------------------------------
# 11. Post-amendment sanction rate + new §10.5.3A exception
#     §5.1: determination date governs → 15% (amended §10.5.2)
#     §10.5.3A must be cited as the new exception
# ---------------------------------------------------------------------------
def test_sanction_rate_post_amendment_with_new_exception():
    q = ("By what percentage is the award reduced under a sanction "
         "for a determination made on 20 March 2026?")
    resp = answer(q, _retriever, _settings)
    assert resp.status is Status.ANSWERED
    cited = {c.clause_id for c in resp.citations}
    assert S + "10.5.2" in cited
    assert S + "10.5.3A" in cited
    assert "15" in resp.answer


# ---------------------------------------------------------------------------
# 12. Old-vs-new clauses for same clause_id do NOT produce a conflict
#     §6.4.1 appears in both base manual and amendment with different values.
#     When a determination date is given, the correct version is selected and
#     no false conflict is raised.
# ---------------------------------------------------------------------------
def test_old_and_new_clause_not_treated_as_conflict():
    # Post-amendment determination: only amended §6.4.1 should be selected
    q = "How much employment income is disregarded for a claim determined on 5 April 2026?"
    resp = answer(q, _retriever, _settings)
    # Must be ANSWERED — not CONFLICT — because date filtering resolved the version
    assert resp.status is Status.ANSWERED
    # Must not contain the old figure in the answer
    assert "$120" not in resp.answer
    assert "$175" in resp.answer
