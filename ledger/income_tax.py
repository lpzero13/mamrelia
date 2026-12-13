"""Deterministic German income tax forecast (§ 32a, § 32b, § 36 EStG + SolZG + KiSt)."""

from dataclasses import dataclass
from decimal import ROUND_DOWN, Decimal

# Official § 32a Abs. 1 EStG tariff parameters (Steuerfortentwicklungsgesetz)
# and SolZG exemption thresholds.
TARIFFS = {
    2025: {
        "gfb": 12096,
        "z2_max": 17443,
        "z2_a": Decimal("932.30"),
        "z2_b": Decimal("1400"),
        "z3_max": 68480,
        "z3_a": Decimal("176.64"),
        "z3_b": Decimal("2397"),
        "z3_c": Decimal("1015.13"),
        "z4_max": 277825,
        "z4_sub": Decimal("10911.92"),
        "z5_sub": Decimal("19246.67"),
        "solz_free": 19950,
        "label": "§ 32a EStG 2025 (gesetzlicher Tarif)",
    },
    2026: {
        "gfb": 12348,
        "z2_max": 17799,
        "z2_a": Decimal("914.51"),
        "z2_b": Decimal("1400"),
        "z3_max": 69878,
        "z3_a": Decimal("173.10"),
        "z3_b": Decimal("2397"),
        "z3_c": Decimal("1034.87"),
        "z4_max": 277825,
        "z4_sub": Decimal("11135.63"),
        "z5_sub": Decimal("19470.38"),
        "solz_free": 20350,
        "label": "§ 32a EStG 2026 (gesetzlicher Tarif)",
    },
}

EMPLOYEE_LUMP_SUM_CENTS = 1230 * 100  # Arbeitnehmer-Pauschbetrag (§ 9a Nr. 1a EStG)
SPECIAL_LUMP_SUM_CENTS = 36 * 100  # Sonderausgaben-Pauschbetrag (§ 10c EStG)


@dataclass
class ForecastInput:
    year: int
    married: bool = True
    business_owner: str = "a"  # "a" or "b"
    a_gross_wage_cents: int = 0
    a_work_expenses_cents: int = 0
    a_deductions_cents: int = 0
    a_wage_tax_paid_cents: int = 0
    a_progressions_cents: int = 0
    a_church_rate: int = 0
    b_gross_wage_cents: int = 0
    b_work_expenses_cents: int = 0
    b_deductions_cents: int = 0
    b_wage_tax_paid_cents: int = 0
    b_progressions_cents: int = 0
    b_church_rate: int = 0
    prepayments_cents: int = 0
    reserve_cents: int = 0
    profit_override_cents: int | None = None


def tariff_json_for_year(year):
    t, exact = tariff_for_year(year)
    return {
        "year": year,
        "exact": exact,
        "label": t["label"],
        "gfb": t["gfb"],
        "z2_max": t["z2_max"],
        "z2_a": float(t["z2_a"]),
        "z2_b": float(t["z2_b"]),
        "z3_max": t["z3_max"],
        "z3_a": float(t["z3_a"]),
        "z3_b": float(t["z3_b"]),
        "z3_c": float(t["z3_c"]),
        "z4_max": t["z4_max"],
        "z4_sub": float(t["z4_sub"]),
        "z5_sub": float(t["z5_sub"]),
        "solz_free": t["solz_free"],
    }


def tariff_for_year(year):
    if year in TARIFFS:
        return TARIFFS[year], True
    if year < 2025:
        return {
            **TARIFFS[2025],
            "label": f"Näherung mit Tarif 2025 (Jahr {year} nicht hinterlegt)",
        }, False
    return {
        **TARIFFS[2026],
        "label": f"Vorschau mit Tarif 2026 (Tarif {year} noch nicht gesetzlich hinterlegt)",
    }, False


def est_grundtarif_eur(zve_eur, year):
    """Exact § 32a Abs. 1 EStG formula returning full euros (abgerundet)."""
    x = int(max(0, zve_eur))
    t, _ = tariff_for_year(year)
    if x <= t["gfb"]:
        return 0
    if x <= t["z2_max"]:
        y = Decimal(x - t["gfb"]) / Decimal(10000)
        val = (t["z2_a"] * y + t["z2_b"]) * y
    elif x <= t["z3_max"]:
        z = Decimal(x - t["z2_max"]) / Decimal(10000)
        val = (t["z3_a"] * z + t["z3_b"]) * z + t["z3_c"]
    elif x <= t["z4_max"]:
        val = Decimal("0.42") * Decimal(x) - t["z4_sub"]
    else:
        val = Decimal("0.45") * Decimal(x) - t["z5_sub"]
    return int(val.to_integral_value(rounding=ROUND_DOWN))


def est_eur(zve_eur, year, prog_eur=0, splitting=False):
    """Income tax in full euros supporting Splitting (§ 32a Abs. 5) and Progressionsvorbehalt (§ 32b)."""
    zve = int(max(0, zve_eur))
    prog = int(max(0, prog_eur))
    if zve <= 0:
        return 0
    if prog == 0:
        if splitting:
            return 2 * est_grundtarif_eur(zve // 2, year)
        return est_grundtarif_eur(zve, year)
    # § 32b EStG: determine average tax rate on (zve + prog), apply to zve
    base = zve + prog
    base_tax = (
        (2 * est_grundtarif_eur(base // 2, year)) if splitting else est_grundtarif_eur(base, year)
    )
    if base_tax <= 0:
        return 0
    rate = Decimal(base_tax) / Decimal(base)
    return int((Decimal(zve) * rate).to_integral_value(rounding=ROUND_DOWN))


def solz_cents(est_amount_eur, year, splitting=False):
    """Solidarity surcharge in cents with statutory exemption & 11.9% mitigation zone."""
    t, _ = tariff_for_year(year)
    limit = t["solz_free"] * (2 if splitting else 1)
    if est_amount_eur <= limit:
        return 0
    full = Decimal(est_amount_eur) * Decimal("0.055")
    mild = Decimal(est_amount_eur - limit) * Decimal("0.119")
    chosen = min(full, mild)
    return int((chosen * Decimal(100)).to_integral_value(rounding=ROUND_DOWN))


def church_tax_cents(est_amount_eur, rate_pct):
    if not rate_pct or est_amount_eur <= 0:
        return 0
    val = Decimal(est_amount_eur) * Decimal(rate_pct)
    return int(val.to_integral_value(rounding=ROUND_DOWN))


def _person_taxable_cents(
    gross_wage_cents, work_expenses_cents, business_profit_cents, deductions_cents
):
    """Compute a person's taxable income (zvE) in cents using statutory lump-sum minimums."""
    if gross_wage_cents > 0:
        effective_work = min(gross_wage_cents, max(work_expenses_cents, EMPLOYEE_LUMP_SUM_CENTS))
        net_wage = gross_wage_cents - effective_work
    else:
        effective_work = 0
        net_wage = 0
    sum_income = net_wage + business_profit_cents
    effective_deductions = max(deductions_cents, SPECIAL_LUMP_SUM_CENTS) if sum_income > 0 else 0
    zve_cents = max(0, sum_income - effective_deductions)
    return {
        "net_wage_cents": net_wage,
        "effective_work_cents": effective_work,
        "effective_deductions_cents": effective_deductions,
        "zve_cents": zve_cents,
    }


def _calc_single_person(
    year,
    gross_wage_cents,
    work_expenses_cents,
    business_profit_cents,
    deductions_cents,
    progressions_cents,
    church_rate,
    wage_tax_paid_cents,
):
    parts = _person_taxable_cents(
        gross_wage_cents, work_expenses_cents, business_profit_cents, deductions_cents
    )
    zve_eur = parts["zve_cents"] // 100
    prog_eur = progressions_cents // 100
    est = est_eur(zve_eur, year, prog_eur=prog_eur, splitting=False)
    est_c = est * 100
    solz_c = solz_cents(est, year, splitting=False)
    kist_c = church_tax_cents(est, church_rate)
    total_c = est_c + solz_c + kist_c
    return {
        **parts,
        "zve_eur": zve_eur,
        "est_cents": est_c,
        "solz_cents": solz_c,
        "kist_cents": kist_c,
        "total_tax_cents": total_c,
        "wage_tax_paid_cents": wage_tax_paid_cents,
    }


def compute_household_forecast(forecast, euer_profit_cents):
    """Compute single vs. joint assessment, refund/payment balance, reserve need, and business tax impact."""
    year = forecast.year
    tariff, exact_year = tariff_for_year(year)
    used_profit = (
        forecast.profit_override_cents
        if forecast.profit_override_cents is not None
        else euer_profit_cents
    )

    def run_scenario(profit_cents):
        # 1. Einzelveranlagung (assign self-employment profit to Person A or B)
        owner_b = forecast.married and forecast.business_owner == "b"
        profit_a = 0 if owner_b else profit_cents
        profit_b = profit_cents if owner_b else 0
        a = _calc_single_person(
            year,
            forecast.a_gross_wage_cents,
            forecast.a_work_expenses_cents,
            profit_a,
            forecast.a_deductions_cents,
            forecast.a_progressions_cents,
            forecast.a_church_rate,
            forecast.a_wage_tax_paid_cents,
        )
        if forecast.married:
            b = _calc_single_person(
                year,
                forecast.b_gross_wage_cents,
                forecast.b_work_expenses_cents,
                profit_b,
                forecast.b_deductions_cents,
                forecast.b_progressions_cents,
                forecast.b_church_rate,
                forecast.b_wage_tax_paid_cents,
            )
            single_total_tax = a["total_tax_cents"] + b["total_tax_cents"]
            single_est = a["est_cents"] + b["est_cents"]
            single_solz = a["solz_cents"] + b["solz_cents"]
            single_kist = a["kist_cents"] + b["kist_cents"]
            paid_wage_tax = a["wage_tax_paid_cents"] + b["wage_tax_paid_cents"]
        else:
            b = None
            single_total_tax = a["total_tax_cents"]
            single_est = a["est_cents"]
            single_solz = a["solz_cents"]
            single_kist = a["kist_cents"]
            paid_wage_tax = a["wage_tax_paid_cents"]

        single_balance = single_total_tax - paid_wage_tax - forecast.prepayments_cents
        single_summary = {
            "a": a,
            "b": b,
            "est_cents": single_est,
            "solz_cents": single_solz,
            "kist_cents": single_kist,
            "total_tax_cents": single_total_tax,
            "paid_wage_tax_cents": paid_wage_tax,
            "prepayments_cents": forecast.prepayments_cents,
            "balance_cents": single_balance,
            "remaining_savings_need_cents": max(0, single_balance - forecast.reserve_cents),
        }

        # 2. Zusammenveranlagung (Splittingtarif § 32a Abs. 5 EStG)
        joint_summary = None
        if forecast.married:
            joint_net_a = (
                forecast.a_gross_wage_cents
                - (
                    min(
                        forecast.a_gross_wage_cents,
                        max(forecast.a_work_expenses_cents, EMPLOYEE_LUMP_SUM_CENTS),
                    )
                    if forecast.a_gross_wage_cents > 0
                    else 0
                )
                + profit_cents
            )
            joint_net_b = forecast.b_gross_wage_cents - (
                min(
                    forecast.b_gross_wage_cents,
                    max(forecast.b_work_expenses_cents, EMPLOYEE_LUMP_SUM_CENTS),
                )
                if forecast.b_gross_wage_cents > 0
                else 0
            )
            joint_income = joint_net_a + joint_net_b
            joint_ded = (
                max(
                    forecast.a_deductions_cents + forecast.b_deductions_cents,
                    2 * SPECIAL_LUMP_SUM_CENTS,
                )
                if joint_income > 0
                else 0
            )
            joint_zve_cents = max(0, joint_income - joint_ded)
            joint_zve_eur = joint_zve_cents // 100
            joint_prog_eur = (forecast.a_progressions_cents + forecast.b_progressions_cents) // 100
            j_est = est_eur(joint_zve_eur, year, prog_eur=joint_prog_eur, splitting=True)
            j_est_c = j_est * 100
            j_solz_c = solz_cents(j_est, year, splitting=True)
            # Church tax in joint assessment: half-half attribution if rates differ
            if forecast.a_church_rate == forecast.b_church_rate:
                j_kist_c = church_tax_cents(j_est, forecast.a_church_rate)
            else:
                j_kist_c = church_tax_cents(j_est // 2, forecast.a_church_rate) + church_tax_cents(
                    j_est - (j_est // 2), forecast.b_church_rate
                )
            j_total = j_est_c + j_solz_c + j_kist_c
            j_balance = j_total - paid_wage_tax - forecast.prepayments_cents
            joint_summary = {
                "zve_cents": joint_zve_cents,
                "zve_eur": joint_zve_eur,
                "est_cents": j_est_c,
                "solz_cents": j_solz_c,
                "kist_cents": j_kist_c,
                "total_tax_cents": j_total,
                "paid_wage_tax_cents": paid_wage_tax,
                "prepayments_cents": forecast.prepayments_cents,
                "balance_cents": j_balance,
                "remaining_savings_need_cents": max(0, j_balance - forecast.reserve_cents),
            }

        return single_summary, joint_summary

    single, joint = run_scenario(used_profit)
    single_no_biz, joint_no_biz = run_scenario(0)

    if joint is not None:
        diff = single["total_tax_cents"] - joint["total_tax_cents"]
        if diff > 0:
            recommendation = "joint"
            savings_cents = diff
            best = joint
            best_no_biz = joint_no_biz
        elif diff < 0:
            recommendation = "single"
            savings_cents = -diff
            best = single
            best_no_biz = single_no_biz
        else:
            recommendation = "equal"
            savings_cents = 0
            best = joint
            best_no_biz = joint_no_biz
    else:
        recommendation = "single_only"
        savings_cents = 0
        best = single
        best_no_biz = single_no_biz

    biz_tax_delta = best["total_tax_cents"] - best_no_biz["total_tax_cents"]
    biz_effective_pct = round(biz_tax_delta * 100 / used_profit, 1) if used_profit > 0 else 0.0

    return {
        "year": year,
        "tariff_label": tariff["label"],
        "exact_year": exact_year,
        "euer_profit_cents": euer_profit_cents,
        "used_profit_cents": used_profit,
        "is_override": forecast.profit_override_cents is not None,
        "single": single,
        "joint": joint,
        "recommendation": recommendation,
        "savings_cents": savings_cents,
        "best": best,
        "biz_tax_delta_cents": biz_tax_delta,
        "biz_effective_pct": biz_effective_pct,
        "reserve_cents": forecast.reserve_cents,
    }
