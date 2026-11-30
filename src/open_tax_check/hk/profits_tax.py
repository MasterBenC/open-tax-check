"""Deterministic Hong Kong profits tax calculation."""

from __future__ import annotations

from decimal import Decimal, ROUND_HALF_UP, localcontext

from .models import ProfitsTaxInput, ProfitsTaxResult, money, rate


TWO_TIERED_THRESHOLD_HKD = Decimal("2000000")
TWO_TIERED_CORPORATION_RATE = Decimal("0.0825")
TWO_TIERED_UNINCORPORATED_RATE = Decimal("0.075")
STANDARD_CORPORATION_RATE = Decimal("0.165")
STANDARD_UNINCORPORATED_RATE = Decimal("0.15")
REDUCTION_CAP_HKD = Decimal("3000")


def _calculate_tax(profits: Decimal, concessionary: Decimal, standard: Decimal) -> Decimal:
    with localcontext() as context:
        context.prec = 50
        context.rounding = ROUND_HALF_UP
        first_tier = min(profits, TWO_TIERED_THRESHOLD_HKD)
        remainder = max(profits - TWO_TIERED_THRESHOLD_HKD, Decimal("0"))
        return first_tier * concessionary + remainder * standard


def calculate_hk_profits_tax(input_data: ProfitsTaxInput) -> ProfitsTaxResult:
    """Calculate profits tax, including the two-tiered rates and 2025/26 cut.

    The two-tiered rate is only applied when an election is made and, for a
    group with connected entities, the group's sole nominee has been explicitly
    confirmed.  If that confirmation is missing, the calculation falls back to
    the standard rate so that an 8.25% / 7.5% benefit cannot be duplicated.
    """

    if not isinstance(input_data, ProfitsTaxInput):
        raise ValueError("input_data 必须是 ProfitsTaxInput")

    is_corporation = input_data.entity_type == "corporation"
    standard = STANDARD_CORPORATION_RATE if is_corporation else STANDARD_UNINCORPORATED_RATE
    concessionary = (
        TWO_TIERED_CORPORATION_RATE
        if is_corporation
        else TWO_TIERED_UNINCORPORATED_RATE
    )
    warnings: list[str] = []
    notes: list[str] = []

    nomination_missing = (
        input_data.has_connected_entities
        and not input_data.group_nomination_confirmed
    )
    if nomination_missing:
        warnings.append(
            "存在关连实体，但尚未明确确认本实体为集团唯一两级制提名实体；"
            "为防止重复享受首 200 万港元优惠税率，本测算不适用两级制。"
        )
    if input_data.has_connected_entities and input_data.group_nomination_confirmed:
        notes.append(
            "已确认集团唯一提名安排；仍须核对其他关连实体未同时享受两级制税率。"
        )

    two_tiered_applied = input_data.elected_two_tiered and not nomination_missing
    if two_tiered_applied:
        tax_before_reduction = _calculate_tax(
            input_data.assessable_profits_hkd,
            concessionary,
            standard,
        )
        notes.append(
            "已适用两级制：法团首 200 万港元 8.25%、超额 16.5%；"
            "非法人首 200 万港元 7.5%、超额 15%。"
        )
    else:
        with localcontext() as context:
            context.prec = 50
            context.rounding = ROUND_HALF_UP
            tax_before_reduction = input_data.assessable_profits_hkd * standard
        if not input_data.elected_two_tiered:
            notes.append("未选择两级制，全部应评税利润按标准税率计算。")

    tax_before_reduction = money(tax_before_reduction)
    reduction = Decimal("0")
    if input_data.apply_2025_26_reduction and tax_before_reduction > 0:
        reduction = min(tax_before_reduction, REDUCTION_CAP_HKD)
        notes.append("已按 2025/26 课税年度一次性宽减处理，宽减上限 3,000 港元。")
    tax_payable = money(tax_before_reduction - reduction)

    if input_data.assessable_profits_hkd == 0:
        effective = Decimal("0")
        notes.append("应评税利润为零，应缴税额为零。")
    else:
        with localcontext() as context:
            context.prec = 50
            context.rounding = ROUND_HALF_UP
            effective = tax_payable / input_data.assessable_profits_hkd * Decimal("100")

    risk_level = "high" if nomination_missing and input_data.elected_two_tiered else "low"
    return ProfitsTaxResult(
        entity_type=input_data.entity_type,
        assessable_profits_hkd=money(input_data.assessable_profits_hkd),
        tax_before_reduction_hkd=tax_before_reduction,
        reduction_hkd=money(reduction),
        tax_payable_hkd=tax_payable,
        effective_rate_percent=rate(effective),
        two_tiered_applied=two_tiered_applied,
        risk_level=risk_level,
        warnings_zh=tuple(warnings),
        notes_zh=tuple(notes),
    )
