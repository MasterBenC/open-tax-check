"""Deterministic FSIE scope and exemption screening for Hong Kong entities."""

from __future__ import annotations

from .models import FsieAssessment, FsieInput


def assess_fsie_risk(input_data: FsieInput) -> FsieAssessment:
    """Assess one FSIE income item without guessing missing facts.

    The 2023 FSIE regime covers interest, dividends, equity disposal gains and
    IP income.  From 1 January 2024 the disposal-gain coverage extends to
    assets other than equity interests, represented by
    ``other_disposal_gain`` and ``tax_year >= 2024``.
    """

    if not isinstance(input_data, FsieInput):
        raise ValueError("input_data 必须是 FsieInput")

    if not input_data.is_mne_entity:
        return FsieAssessment(
            income_type=input_data.income_type,
            in_scope=False,
            exempt=False,
            risk_level="low",
            exemption_basis="not_applicable",
            rationale_zh="该实体未确认为 MNE 成员，FSIE 机制暂不适用；仍需按地域来源原则判断是否在港课税。",
            recommendations_zh=(
                "保留集团架构、最终母公司和关联交易资料，以支持非 MNE 结论。",
                "若集团成员或业务范围发生变化，重新评估 FSIE 适用性。",
            ),
        )

    if not input_data.received_in_hk:
        return FsieAssessment(
            income_type=input_data.income_type,
            in_scope=False,
            exempt=False,
            risk_level="low",
            exemption_basis="not_received_in_hk",
            rationale_zh="相关收入未在港收取，暂不进入 FSIE 适用范围；离岸申索仍需独立举证。",
            recommendations_zh=(
                "保留收款账户、资金路径和董事会决策记录，证明收入未在港收取。",
                "离岸豁免申索须另行准备业务实质、合同签订、履约和客户所在地证据。",
            ),
        )

    if input_data.income_type == "other_disposal_gain" and input_data.tax_year < 2024:
        return FsieAssessment(
            income_type=input_data.income_type,
            in_scope=False,
            exempt=False,
            risk_level="low",
            exemption_basis="pre_2024_non_equity_disposal",
            rationale_zh="该非股权处置收益发生在 2024 年 1 月 1 日扩展生效之前，暂不按扩展后的 FSIE 规则纳入。",
            recommendations_zh=(
                "核对处置完成日、结算日和课税年度，保留交易文件。",
                "如处置跨越 2024 年 1 月 1 日，应分段评估并取得专业意见。",
            ),
        )

    if input_data.income_type in {"dividend", "equity_disposal_gain"} and (
        input_data.meets_economic_substance
        or input_data.meets_participation_exemption
    ):
        basis = (
            "economic_substance"
            if input_data.meets_economic_substance
            else "participation_exemption"
        )
        return FsieAssessment(
            income_type=input_data.income_type,
            in_scope=True,
            exempt=True,
            risk_level="low",
            exemption_basis=basis,
            rationale_zh=(
                "收入在港收取且属于 FSIE 范围，但已具备经济实质或持股免税条件，"
                "可暂按豁免处理。"
            ),
            recommendations_zh=(
                "保留香港雇员、办公场所、营运开支和董事会决策证据。",
                "持股免税须核实持股比例、持股期间、被投资实体所在地及反滥用条件。",
            ),
        )

    if input_data.income_type == "interest" and input_data.meets_economic_substance:
        return FsieAssessment(
            income_type="interest",
            in_scope=True,
            exempt=True,
            risk_level="low",
            exemption_basis="economic_substance",
            rationale_zh="利息收入在港收取，但已具备经济实质要求，可暂按豁免处理。",
            recommendations_zh=(
                "保留香港实质营运证据，并核对利息是否来自关联方融资安排。",
                "关注利息扣除方与收款方之间的税基侵蚀风险。",
            ),
        )

    if input_data.income_type == "ip_income" and input_data.meets_nexus:
        return FsieAssessment(
            income_type="ip_income",
            in_scope=True,
            exempt=True,
            risk_level="low",
            exemption_basis="nexus_approach",
            rationale_zh="IP 收入在港收取，但已符合关联法下的合资格研发比例要求，可暂按豁免处理。",
            recommendations_zh=(
                "保留研发活动、研发人员、研发支出和 IP 登记资料，计算合资格研发比例。",
                "关联法只豁免合资格部分，超出部分仍须按 16.5% 或两级制税率课税。",
            ),
        )

    if input_data.is_intra_group_transfer and input_data.income_type in {
        "equity_disposal_gain",
        "other_disposal_gain",
    }:
        return FsieAssessment(
            income_type=input_data.income_type,
            in_scope=True,
            exempt=True,
            risk_level="medium",
            exemption_basis="intra_group_transfer_relief",
            rationale_zh=(
                "收入在港收取且属于 FSIE 范围，暂按集团内部转让宽免处理；"
                "该宽免依赖持续经营、反滥用和关联交易条件，风险为中。"
            ),
            recommendations_zh=(
                "准备集团重组文件、转让定价分析、商业目的说明和持续经营证据。",
                "确认转让方与受让方均为集团成员，且交易不是以获取税收利益为主要目的。",
            ),
        )

    return FsieAssessment(
        income_type=input_data.income_type,
        in_scope=True,
        exempt=False,
        risk_level="high",
        exemption_basis="none",
        rationale_zh=(
            "收入在港收取且属于 FSIE 范围，但现有事实不足以支持经济实质、"
            "持股免税、关联法或集团内部转让宽免，存在按 16.5% 课税的高风险。"
        ),
        recommendations_zh=(
            "立即补充香港实质营运、股权持有、研发关联或集团转让条件的证据。",
            "在申报前评估补税、利息及罚款敞口，并取得香港税务专业意见。",
        ),
    )
