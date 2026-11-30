"""Hong Kong corporate tax and compliance engine (standard library only)."""

from .dta_crs_checker import (
    RFI_RECORD_RETENTION_YEARS,
    RFI_REGISTRATION_DEADLINE,
    assess_cn_hk_dividend_dta,
    classify_hk_entity_crs,
)
from .fsie_checker import assess_fsie_risk
from .models import (
    CnHkDividendDtaInput,
    CnHkDividendDtaResult,
    FsieAssessment,
    FsieInput,
    HkCorporateCheckInput,
    HkEntityCrsInput,
    HkEntityCrsResult,
    ProfitsTaxInput,
    ProfitsTaxResult,
    format_amount,
    format_percentage,
)
from .profits_tax import (
    REDUCTION_CAP_HKD,
    STANDARD_CORPORATION_RATE,
    STANDARD_UNINCORPORATED_RATE,
    TWO_TIERED_CORPORATION_RATE,
    TWO_TIERED_THRESHOLD_HKD,
    TWO_TIERED_UNINCORPORATED_RATE,
    calculate_hk_profits_tax,
)
from .report import (
    DISCLAIMER_ZH,
    HkReportError,
    REPORT_SCHEMA_VERSION,
    build_hk_corporate_report,
)

__all__ = [
    "CnHkDividendDtaInput",
    "CnHkDividendDtaResult",
    "DISCLAIMER_ZH",
    "FsieAssessment",
    "FsieInput",
    "HkCorporateCheckInput",
    "HkEntityCrsInput",
    "HkEntityCrsResult",
    "HkReportError",
    "ProfitsTaxInput",
    "ProfitsTaxResult",
    "REDUCTION_CAP_HKD",
    "REPORT_SCHEMA_VERSION",
    "RFI_RECORD_RETENTION_YEARS",
    "RFI_REGISTRATION_DEADLINE",
    "STANDARD_CORPORATION_RATE",
    "STANDARD_UNINCORPORATED_RATE",
    "TWO_TIERED_CORPORATION_RATE",
    "TWO_TIERED_THRESHOLD_HKD",
    "TWO_TIERED_UNINCORPORATED_RATE",
    "assess_cn_hk_dividend_dta",
    "assess_fsie_risk",
    "build_hk_corporate_report",
    "calculate_hk_profits_tax",
    "classify_hk_entity_crs",
    "format_amount",
    "format_percentage",
]
