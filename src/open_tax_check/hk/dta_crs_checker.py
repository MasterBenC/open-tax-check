"""China-Hong Kong dividend DTA and CRS entity classification checks."""

from __future__ import annotations

from decimal import Decimal, ROUND_HALF_UP, localcontext

from .models import (
    CnHkDividendDtaInput,
    CnHkDividendDtaResult,
    HkEntityCrsInput,
    HkEntityCrsResult,
    money,
)


FINANCIAL_INSTITUTION_TYPES = frozenset(
    {
        "bank",
        "securities",
        "insurance",
        "asset_management",
        "fund_manager",
        "financial_institution",
        "financial-institution",
        "银行",
        "证券",
        "保险",
        "资产管理",
        "基金管理",
        "金融机构",
    }
)
RFI_REGISTRATION_DEADLINE = "2027-01-01"
RFI_RECORD_RETENTION_YEARS = 6


def assess_cn_hk_dividend_dta(
    input_data: CnHkDividendDtaInput,
) -> CnHkDividendDtaResult:
    """Assess the 5% / 10% China-Hong Kong dividend withholding rate.

    The 5% rate requires direct shareholding of at least 25%, a valid Hong Kong
    Certificate of Resident Status, business substance, beneficial ownership
    substance and no abusive back-to-back redistribution above 50% within 12
    months.
    """

    if not isinstance(input_data, CnHkDividendDtaInput):
        raise ValueError("input_data 必须是 CnHkDividendDtaInput")

    flags: list[str] = []
    if not input_data.hk_tax_resident:
        flags.append("收款方未确认香港税收居民身份")
    if input_data.shareholding_percentage < Decimal("25"):
        flags.append("直接持股比例低于 25%")
    if not input_data.has_valid_cor:
        flags.append("未取得有效香港居民身份证明书（CoR）")
    if not input_data.has_business_substance:
        flags.append("香港商业实质不足")
    if not input_data.has_beneficial_owner_substance:
        flags.append("受益所有人实质不足")
    if input_data.third_party_redistribution_ratio > Decimal("50"):
        flags.append("12 个月内向第三方转付超过 50%")

    eligible = not flags
    withholding_rate = Decimal("5") if eligible else Decimal("10")

    if eligible:
        rationale = (
            "直接持股不低于 25%，且 CoR、商业实质、受益所有人及反滥用条件均满足，"
            "可暂按 5% 股息预提税预判。"
        )
        recommendations = (
            "在分配股息前取得并核验有效 CoR，确认申请主体、受益所有人和分配年度一致。",
            "保留董事会决议、股权登记、香港员工与办公场所、银行流水及转付路径证据。",
            "若 12 个月内出现向第三方转付安排，重新评估受益所有人及主要目的测试。",
        )
    else:
        rationale = (
            "未同时满足 5% 档全部条件，暂按 10% 股息预提税预判；"
            "补税敞口按 5 个百分点差额测算。"
        )
        recommendations = (
            "逐项补齐 CoR、直接持股证明、商业实质和受益所有人资料。",
            "如已按 5% 扣缴，评估补提 5 个百分点、滞纳金及利息敞口。",
            "检查是否存在背对背转付、导管安排或其他以获取税收利益为主要目的的安排。",
        )

    with localcontext() as context:
        context.prec = 50
        context.rounding = ROUND_HALF_UP
        exposure = (
            Decimal("0")
            if eligible
            else input_data.dividend_amount * (Decimal("10") - Decimal("5")) / Decimal("100")
        )

    return CnHkDividendDtaResult(
        eligible_for_5_percent=eligible,
        withholding_rate_percent=withholding_rate,
        additional_withholding_exposure=money(exposure),
        risk_level="low" if eligible else "high",
        anti_abuse_flags=tuple(flags),
        rationale_zh=rationale,
        recommendations_zh=recommendations,
    )


def classify_hk_entity_crs(input_data: HkEntityCrsInput) -> HkEntityCrsResult:
    """Classify a Hong Kong entity as RFI, Active NFE or Passive NFE."""

    if not isinstance(input_data, HkEntityCrsInput):
        raise ValueError("input_data 必须是 HkEntityCrsInput")

    business_type = input_data.primary_business_type.strip().lower()
    is_financial = (
        input_data.is_financial_institution
        or business_type in FINANCIAL_INSTITUTION_TYPES
    )

    if is_financial:
        return HkEntityCrsResult(
            classification="RFI",
            is_rfi=True,
            registration_required=True,
            registration_deadline=RFI_REGISTRATION_DEADLINE,
            record_retention_years=RFI_RECORD_RETENTION_YEARS,
            controlling_person_reporting_required=False,
            risk_level="high",
            rationale_zh=(
                "该实体属于金融机构或从事银行、证券、保险、资产管理等金融业务，"
                "应分类为 Reporting Financial Institution（RFI）。"
            ),
            recommendations_zh=(
                "自 2027 年 1 月 1 日起所有香港 RFI 须在 IRD AEOI 门户完成登记，立即核对登记状态。",
                "建立并保存六年期的尽职调查、账户持有人身份和报送记录。",
                "将 CRS 2.0 与 CARF 的时间表纳入系统改造和董事会合规计划。",
            ),
        )

    passive_income_ratio = input_data.passive_income_ratio
    passive_assets_ratio = input_data.passive_assets_ratio
    if passive_income_ratio < Decimal("50") and passive_assets_ratio < Decimal("50"):
        return HkEntityCrsResult(
            classification="Active NFE",
            is_rfi=False,
            registration_required=False,
            registration_deadline=None,
            record_retention_years=0,
            controlling_person_reporting_required=False,
            risk_level="low",
            rationale_zh=(
                "被动收入占收入总额低于 50%，且被动资产占总资产低于 50%，"
                "初步分类为 Active NFE。"
            ),
            recommendations_zh=(
                "保留收入与资产构成计算表，证明主动经营收入和资产比例。",
                "若业务模式、资产结构或集团重组发生变化，重新执行实体分类。",
            ),
        )

    return HkEntityCrsResult(
        classification="Passive NFE",
        is_rfi=False,
        registration_required=False,
        registration_deadline=None,
        record_retention_years=0,
        controlling_person_reporting_required=True,
        risk_level="medium",
        rationale_zh=(
            "被动收入或被动资产占比达到 50% 或以上，初步分类为 Passive NFE；"
            "须识别控权人并支持金融机构的 CRS 尽职调查。"
        ),
        recommendations_zh=(
            "识别直接或间接持有 25% 以上权益的控权人，并保留身份与税收居民声明。",
            "复核被动收入与被动资产的计算口径，避免把主动经营收入误计入分子。",
            "如集团架构含多层持股或信托，准备穿透图和控权人声明。",
        ),
    )
