"""Build the customer-facing Chinese JSON report for the HK engine."""

from __future__ import annotations

from collections.abc import Mapping

from .dta_crs_checker import (
    RFI_RECORD_RETENTION_YEARS,
    assess_cn_hk_dividend_dta,
    classify_hk_entity_crs,
)
from .fsie_checker import assess_fsie_risk
from .models import (
    CnHkDividendDtaInput,
    FsieInput,
    HkEntityCrsInput,
    ProfitsTaxInput,
    as_decimal,
    format_amount,
    format_percentage,
)
from .profits_tax import calculate_hk_profits_tax


REPORT_SCHEMA_VERSION = "hk-corporate/v1"
DISCLAIMER_ZH = (
    "本报告仅供企业内部税务健康自查和合规准备，不构成涉税鉴证、法律意见、"
    "税务意见或纳税申报结论；所有事实、税率适用和豁免条件均须由具备香港及"
    "内地经验的专业人员复核。"
)
INCOME_TYPE_LABELS = {
    "interest": "利息",
    "dividend": "股息",
    "equity_disposal_gain": "股权处置收益",
    "other_disposal_gain": "其他资产处置收益",
    "ip_income": "知识产权收入",
}
EXEMPTION_BASIS_LABELS = {
    "not_applicable": "不适用",
    "not_received_in_hk": "未在港收取",
    "pre_2024_non_equity_disposal": "2024 年前非股权处置收益",
    "economic_substance": "经济实质",
    "participation_exemption": "持股免税",
    "nexus_approach": "IP 关联法",
    "intra_group_transfer_relief": "集团内部转让宽免",
    "none": "未满足豁免条件",
}
RISK_LABELS = {"low": "低", "medium": "中", "high": "高"}


class HkReportError(ValueError):
    """Raised when an HK check input cannot be interpreted deterministically."""


def _mapping(value: object, field_name: str) -> Mapping[str, object]:
    if not isinstance(value, Mapping):
        raise HkReportError(f"{field_name} 必须是 JSON 对象")
    return value


def _required(mapping: Mapping[str, object], key: str) -> object:
    if key not in mapping:
        raise HkReportError(f"缺少必填字段：{key}")
    return mapping[key]


def _boolean(value: object, field_name: str, default: bool | None = None) -> bool:
    if value is None and default is not None:
        return default
    if not isinstance(value, bool):
        raise HkReportError(f"{field_name} 必须是布尔值")
    return value


def _integer(value: object, field_name: str, default: int | None = None) -> int:
    if value is None and default is not None:
        return default
    if not isinstance(value, int) or isinstance(value, bool):
        raise HkReportError(f"{field_name} 必须是整数")
    return value


def _string(value: object, field_name: str, default: str | None = None) -> str:
    if value is None and default is not None:
        return default
    if not isinstance(value, str) or not value.strip():
        raise HkReportError(f"{field_name} 必须是非空字符串")
    return value.strip()


def _build_profits_tax(raw: Mapping[str, object]) -> dict[str, object]:
    result = calculate_hk_profits_tax(
        ProfitsTaxInput(
            entity_type=_string(_required(raw, "entity_type"), "entity_type"),
            assessable_profits_hkd=as_decimal(
                _required(raw, "assessable_profits_hkd"),
                "assessable_profits_hkd",
            ),
            has_connected_entities=_boolean(
                raw.get("has_connected_entities"), "has_connected_entities", False
            ),
            elected_two_tiered=_boolean(
                raw.get("elected_two_tiered"), "elected_two_tiered", True
            ),
            group_nomination_confirmed=_boolean(
                raw.get("group_nomination_confirmed"),
                "group_nomination_confirmed",
                False,
            ),
            apply_2025_26_reduction=_boolean(
                raw.get("apply_2025_26_reduction"),
                "apply_2025_26_reduction",
                False,
            ),
        )
    )
    return {
        "实体类型": "法团" if result.entity_type == "corporation" else "非法人业务",
        "应评税利润（港元）": format_amount(result.assessable_profits_hkd),
        "两级制是否适用": "是" if result.two_tiered_applied else "否",
        "宽减前税额（港元）": format_amount(result.tax_before_reduction_hkd),
        "一次性宽减（港元）": format_amount(result.reduction_hkd),
        "应缴税额（港元）": format_amount(result.tax_payable_hkd),
        "实际税率": format_percentage(result.effective_rate_percent),
        "风险等级": RISK_LABELS[result.risk_level],
        "风险提示": list(result.warnings_zh),
        "说明": list(result.notes_zh),
    }


def _build_fsie(raw: Mapping[str, object]) -> dict[str, object]:
    is_mne_entity = _boolean(
        _required(raw, "is_mne_entity"), "fsie.is_mne_entity"
    )
    items = raw.get("items")
    if not isinstance(items, list) or not items:
        raise HkReportError("fsie.items 必须是非空数组")
    results = []
    high_risk_count = 0
    for index, item in enumerate(items):
        item_mapping = _mapping(item, f"fsie.items[{index}]")
        assessment = assess_fsie_risk(
            FsieInput(
                is_mne_entity=_boolean(
                    item_mapping.get("is_mne_entity"),
                    f"fsie.items[{index}].is_mne_entity",
                    is_mne_entity,
                ),
                income_type=_string(
                    _required(item_mapping, "income_type"),
                    f"fsie.items[{index}].income_type",
                ),
                received_in_hk=_boolean(
                    _required(item_mapping, "received_in_hk"),
                    f"fsie.items[{index}].received_in_hk",
                ),
                meets_economic_substance=_boolean(
                    item_mapping.get("meets_economic_substance"),
                    f"fsie.items[{index}].meets_economic_substance",
                    False,
                ),
                meets_participation_exemption=_boolean(
                    item_mapping.get("meets_participation_exemption"),
                    f"fsie.items[{index}].meets_participation_exemption",
                    False,
                ),
                meets_nexus=_boolean(
                    item_mapping.get("meets_nexus"),
                    f"fsie.items[{index}].meets_nexus",
                    False,
                ),
                is_intra_group_transfer=_boolean(
                    item_mapping.get("is_intra_group_transfer"),
                    f"fsie.items[{index}].is_intra_group_transfer",
                    False,
                ),
                tax_year=_integer(
                    item_mapping.get("tax_year"),
                    f"fsie.items[{index}].tax_year",
                    2024,
                ),
            )
        )
        if assessment.risk_level == "high":
            high_risk_count += 1
        results.append(
            {
                "收入类型": INCOME_TYPE_LABELS.get(
                    assessment.income_type, assessment.income_type
                ),
                "是否纳入 FSIE": "是" if assessment.in_scope else "否",
                "是否可豁免": "是" if assessment.exempt else "否",
                "豁免依据": EXEMPTION_BASIS_LABELS.get(
                    assessment.exemption_basis, assessment.exemption_basis
                ),
                "风险等级": RISK_LABELS[assessment.risk_level],
                "判断说明": assessment.rationale_zh,
                "建议动作": list(assessment.recommendations_zh),
            }
        )
    return {
        "是否 MNE 成员": "是" if is_mne_entity else "否",
        "收入项目": results,
        "高风险项目数": high_risk_count,
    }


def _build_dta(raw: Mapping[str, object]) -> dict[str, object]:
    result = assess_cn_hk_dividend_dta(
        CnHkDividendDtaInput(
            shareholding_percentage=as_decimal(
                _required(raw, "shareholding_percentage"),
                "dta.shareholding_percentage",
            ),
            has_valid_cor=_boolean(
                _required(raw, "has_valid_cor"), "dta.has_valid_cor"
            ),
            has_business_substance=_boolean(
                _required(raw, "has_business_substance"),
                "dta.has_business_substance",
            ),
            third_party_redistribution_ratio=as_decimal(
                raw.get("third_party_redistribution_ratio", "0"),
                "dta.third_party_redistribution_ratio",
            ),
            dividend_amount=as_decimal(
                raw.get("dividend_amount", "0"), "dta.dividend_amount"
            ),
            hk_tax_resident=_boolean(
                raw.get("hk_tax_resident"), "dta.hk_tax_resident", True
            ),
            has_beneficial_owner_substance=_boolean(
                raw.get("has_beneficial_owner_substance"),
                "dta.has_beneficial_owner_substance",
                True,
            ),
        )
    )
    return {
        "5% 档是否适用": "是" if result.eligible_for_5_percent else "否",
        "预提税率": format_percentage(result.withholding_rate_percent),
        "补税敞口（港元）": format_amount(
            result.additional_withholding_exposure
        ),
        "风险等级": RISK_LABELS[result.risk_level],
        "反滥用信号": list(result.anti_abuse_flags),
        "判断说明": result.rationale_zh,
        "建议动作": list(result.recommendations_zh),
    }


def _build_crs(raw: Mapping[str, object]) -> dict[str, object]:
    result = classify_hk_entity_crs(
        HkEntityCrsInput(
            primary_business_type=_string(
                raw.get("primary_business_type", "other"),
                "crs.primary_business_type",
            ),
            passive_income_ratio=as_decimal(
                raw.get("passive_income_ratio", "0"),
                "crs.passive_income_ratio",
            ),
            passive_assets_ratio=as_decimal(
                raw.get("passive_assets_ratio", "0"),
                "crs.passive_assets_ratio",
            ),
            is_financial_institution=_boolean(
                raw.get("is_financial_institution"),
                "crs.is_financial_institution",
                False,
            ),
        )
    )
    return {
        "实体分类": result.classification,
        "是否 RFI": "是" if result.is_rfi else "否",
        "是否须在 AEOI 门户登记": "是" if result.registration_required else "否",
        "登记截止日": result.registration_deadline or "不适用",
        "记录留存年限": (
            f"{RFI_RECORD_RETENTION_YEARS} 年"
            if result.record_retention_years
            else "不适用"
        ),
        "控权人申报义务": "是" if result.controlling_person_reporting_required else "否",
        "风险等级": RISK_LABELS[result.risk_level],
        "判断说明": result.rationale_zh,
        "建议动作": list(result.recommendations_zh),
    }


def build_hk_corporate_report(payload: Mapping[str, object]) -> dict[str, object]:
    """Turn a validated HK check request into a Chinese structured report."""

    if not isinstance(payload, Mapping):
        raise HkReportError("输入必须是 JSON 对象")
    company_name = _string(payload.get("company_name", "未提供公司名称"), "company_name")

    sections: dict[str, object] = {}
    if "profits_tax" in payload:
        sections["利得税"] = _build_profits_tax(
            _mapping(payload["profits_tax"], "profits_tax")
        )
    if "fsie" in payload:
        sections["FSIE 离岸收入"] = _build_fsie(_mapping(payload["fsie"], "fsie"))
    if "dta" in payload:
        sections["中港股息预提税"] = _build_dta(_mapping(payload["dta"], "dta"))
    if "crs" in payload:
        sections["CRS 实体分类"] = _build_crs(_mapping(payload["crs"], "crs"))

    if not sections:
        raise HkReportError("至少需要提供 profits_tax、fsie、dta 或 crs 之一")

    report: dict[str, object] = {
        "报告版本": REPORT_SCHEMA_VERSION,
        "法域": "香港",
        "公司名称": company_name,
    }
    report.update(sections)
    report["总体提示"] = (
        "本报告只覆盖对公税务与合规风险，不覆盖个人薪俸税、个人境外券商流水、"
        "个人 FIFO 核算或个人 CRS 补税事项。"
    )
    report["免责声明"] = DISCLAIMER_ZH
    return report
