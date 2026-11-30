"""Typed inputs and outputs for the Hong Kong corporate tax engine.

All money and percentage values are held as :class:`decimal.Decimal`.  Passing a
``float`` is rejected deliberately so that no tax amount can be calculated
through binary floating-point arithmetic.
"""

from __future__ import annotations

from dataclasses import dataclass
from decimal import Decimal, ROUND_HALF_UP, localcontext
from typing import Literal


ENTITY_TYPES = frozenset({"corporation", "unincorporated"})
INCOME_TYPES = frozenset(
    {
        "interest",
        "dividend",
        "equity_disposal_gain",
        "other_disposal_gain",
        "ip_income",
    }
)
RISK_LEVELS = frozenset({"low", "medium", "high"})

_MONEY = Decimal("0.01")
_RATE = Decimal("0.0001")


def as_decimal(value: object, field_name: str) -> Decimal:
    """Return a finite Decimal, rejecting float and non-numeric input."""

    if isinstance(value, bool) or isinstance(value, float):
        raise ValueError(f"{field_name} 必须使用 Decimal 或字符串，禁止 float")
    try:
        result = Decimal(str(value).strip())
    except Exception as exc:  # Decimal raises several exception types
        raise ValueError(f"{field_name} 不是有效数字") from exc
    if not result.is_finite():
        raise ValueError(f"{field_name} 必须是有限数字")
    return result


def nonnegative_decimal(value: object, field_name: str) -> Decimal:
    result = as_decimal(value, field_name)
    if result < 0:
        raise ValueError(f"{field_name} 不得为负数")
    return result


def percentage(value: object, field_name: str) -> Decimal:
    result = nonnegative_decimal(value, field_name)
    if result > 100:
        raise ValueError(f"{field_name} 必须在 0 到 100 之间")
    return result


def money(value: Decimal) -> Decimal:
    """Round a computed amount to cents without using float."""

    with localcontext() as context:
        context.prec = 50
        context.rounding = ROUND_HALF_UP
        return value.quantize(_MONEY)


def rate(value: Decimal) -> Decimal:
    """Round a displayed percentage to four decimal places."""

    with localcontext() as context:
        context.prec = 50
        context.rounding = ROUND_HALF_UP
        return value.quantize(_RATE)


def format_amount(value: Decimal) -> str:
    return f"{money(value):.2f}"


def format_percentage(value: Decimal) -> str:
    text = f"{rate(value):.4f}".rstrip("0").rstrip(".")
    return f"{text}%"


def _validate_choice(value: str, allowed: frozenset[str], field_name: str) -> None:
    if value not in allowed:
        raise ValueError(f"{field_name} 必须是 {sorted(allowed)} 之一")


@dataclass(frozen=True)
class ProfitsTaxInput:
    """Inputs for one Hong Kong profits tax computation."""

    entity_type: Literal["corporation", "unincorporated"]
    assessable_profits_hkd: Decimal
    has_connected_entities: bool = False
    elected_two_tiered: bool = True
    group_nomination_confirmed: bool = False
    apply_2025_26_reduction: bool = False

    def __post_init__(self) -> None:
        _validate_choice(self.entity_type, ENTITY_TYPES, "entity_type")
        object.__setattr__(
            self,
            "assessable_profits_hkd",
            nonnegative_decimal(self.assessable_profits_hkd, "assessable_profits_hkd"),
        )
        for name in (
            "has_connected_entities",
            "elected_two_tiered",
            "group_nomination_confirmed",
            "apply_2025_26_reduction",
        ):
            if not isinstance(getattr(self, name), bool):
                raise ValueError(f"{name} 必须是布尔值")


@dataclass(frozen=True)
class ProfitsTaxResult:
    entity_type: str
    assessable_profits_hkd: Decimal
    tax_before_reduction_hkd: Decimal
    reduction_hkd: Decimal
    tax_payable_hkd: Decimal
    effective_rate_percent: Decimal
    two_tiered_applied: bool
    risk_level: str
    warnings_zh: tuple[str, ...]
    notes_zh: tuple[str, ...]


@dataclass(frozen=True)
class FsieInput:
    """One foreign-sourced income item for an MNE entity."""

    is_mne_entity: bool
    income_type: Literal[
        "interest",
        "dividend",
        "equity_disposal_gain",
        "other_disposal_gain",
        "ip_income",
    ]
    received_in_hk: bool
    meets_economic_substance: bool = False
    meets_participation_exemption: bool = False
    meets_nexus: bool = False
    is_intra_group_transfer: bool = False
    tax_year: int = 2024

    def __post_init__(self) -> None:
        _validate_choice(self.income_type, INCOME_TYPES, "income_type")
        for name in (
            "is_mne_entity",
            "received_in_hk",
            "meets_economic_substance",
            "meets_participation_exemption",
            "meets_nexus",
            "is_intra_group_transfer",
        ):
            if not isinstance(getattr(self, name), bool):
                raise ValueError(f"{name} 必须是布尔值")
        if not isinstance(self.tax_year, int) or isinstance(self.tax_year, bool):
            raise ValueError("tax_year 必须是整数")
        if self.tax_year < 2023:
            raise ValueError("tax_year 不得早于 2023")


@dataclass(frozen=True)
class FsieAssessment:
    income_type: str
    in_scope: bool
    exempt: bool
    risk_level: str
    exemption_basis: str
    rationale_zh: str
    recommendations_zh: tuple[str, ...]


@dataclass(frozen=True)
class CnHkDividendDtaInput:
    """Facts relevant to the China-Hong Kong dividend withholding rate."""

    shareholding_percentage: Decimal
    has_valid_cor: bool
    has_business_substance: bool
    third_party_redistribution_ratio: Decimal = Decimal("0")
    dividend_amount: Decimal = Decimal("0")
    hk_tax_resident: bool = True
    has_beneficial_owner_substance: bool = True

    def __post_init__(self) -> None:
        object.__setattr__(
            self,
            "shareholding_percentage",
            percentage(self.shareholding_percentage, "shareholding_percentage"),
        )
        object.__setattr__(
            self,
            "third_party_redistribution_ratio",
            percentage(
                self.third_party_redistribution_ratio,
                "third_party_redistribution_ratio",
            ),
        )
        object.__setattr__(
            self,
            "dividend_amount",
            nonnegative_decimal(self.dividend_amount, "dividend_amount"),
        )
        for name in (
            "has_valid_cor",
            "has_business_substance",
            "hk_tax_resident",
            "has_beneficial_owner_substance",
        ):
            if not isinstance(getattr(self, name), bool):
                raise ValueError(f"{name} 必须是布尔值")


@dataclass(frozen=True)
class CnHkDividendDtaResult:
    eligible_for_5_percent: bool
    withholding_rate_percent: Decimal
    additional_withholding_exposure: Decimal
    risk_level: str
    anti_abuse_flags: tuple[str, ...]
    rationale_zh: str
    recommendations_zh: tuple[str, ...]


@dataclass(frozen=True)
class HkEntityCrsInput:
    """Facts used for the CRS entity classification."""

    primary_business_type: str = "other"
    passive_income_ratio: Decimal = Decimal("0")
    passive_assets_ratio: Decimal = Decimal("0")
    is_financial_institution: bool = False

    def __post_init__(self) -> None:
        if not isinstance(self.primary_business_type, str) or not self.primary_business_type.strip():
            raise ValueError("primary_business_type 不得为空")
        object.__setattr__(
            self,
            "passive_income_ratio",
            percentage(self.passive_income_ratio, "passive_income_ratio"),
        )
        object.__setattr__(
            self,
            "passive_assets_ratio",
            percentage(self.passive_assets_ratio, "passive_assets_ratio"),
        )
        if not isinstance(self.is_financial_institution, bool):
            raise ValueError("is_financial_institution 必须是布尔值")


@dataclass(frozen=True)
class HkEntityCrsResult:
    classification: str
    is_rfi: bool
    registration_required: bool
    registration_deadline: str | None
    record_retention_years: int
    controlling_person_reporting_required: bool
    risk_level: str
    rationale_zh: str
    recommendations_zh: tuple[str, ...]


@dataclass(frozen=True)
class HkCorporateCheckInput:
    company_name: str
    profits_tax: ProfitsTaxInput | None = None
    fsie_items: tuple[FsieInput, ...] = ()
    dta: CnHkDividendDtaInput | None = None
    crs: HkEntityCrsInput | None = None

    def __post_init__(self) -> None:
        if not isinstance(self.company_name, str) or not self.company_name.strip():
            raise ValueError("company_name 不得为空")
        if not isinstance(self.fsie_items, tuple) or any(
            not isinstance(item, FsieInput) for item in self.fsie_items
        ):
            raise ValueError("fsie_items 必须是 FsieInput 元组")
