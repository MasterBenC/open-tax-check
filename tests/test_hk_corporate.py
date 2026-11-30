import json
import re
import subprocess
import sys
import tempfile
import unittest
from decimal import Decimal
from pathlib import Path

from open_tax_check.hk import (
    CnHkDividendDtaInput,
    FsieInput,
    HkEntityCrsInput,
    ProfitsTaxInput,
    assess_cn_hk_dividend_dta,
    assess_fsie_risk,
    calculate_hk_profits_tax,
    classify_hk_entity_crs,
)


ROOT = Path(__file__).resolve().parents[1]
SKILL = ROOT / "skills" / "open-tax-check"


class HkProfitsTaxTests(unittest.TestCase):
    def test_zero_profits_has_zero_tax(self):
        result = calculate_hk_profits_tax(
            ProfitsTaxInput("corporation", Decimal("0"))
        )

        self.assertEqual(result.tax_payable_hkd, Decimal("0.00"))
        self.assertEqual(result.tax_before_reduction_hkd, Decimal("0.00"))
        self.assertEqual(result.effective_rate_percent, Decimal("0.0000"))

    def test_corporation_two_tiered_boundary_at_two_million(self):
        result = calculate_hk_profits_tax(
            ProfitsTaxInput("corporation", Decimal("2000000"))
        )

        self.assertTrue(result.two_tiered_applied)
        self.assertEqual(result.tax_before_reduction_hkd, Decimal("165000.00"))

    def test_corporation_three_million_and_reduction_cap(self):
        result = calculate_hk_profits_tax(
            ProfitsTaxInput(
                "corporation",
                Decimal("3000000"),
                apply_2025_26_reduction=True,
            )
        )

        self.assertEqual(result.tax_before_reduction_hkd, Decimal("330000.00"))
        self.assertEqual(result.reduction_hkd, Decimal("3000.00"))
        self.assertEqual(result.tax_payable_hkd, Decimal("327000.00"))

    def test_reduction_cannot_exceed_tax(self):
        result = calculate_hk_profits_tax(
            ProfitsTaxInput(
                "corporation",
                Decimal("10000"),
                apply_2025_26_reduction=True,
            )
        )

        self.assertEqual(result.tax_before_reduction_hkd, Decimal("825.00"))
        self.assertEqual(result.reduction_hkd, Decimal("825.00"))
        self.assertEqual(result.tax_payable_hkd, Decimal("0.00"))

    def test_unincorporated_business_uses_7_5_and_15_percent(self):
        two_million = calculate_hk_profits_tax(
            ProfitsTaxInput("unincorporated", Decimal("2000000"))
        )
        three_million = calculate_hk_profits_tax(
            ProfitsTaxInput("unincorporated", Decimal("3000000"))
        )

        self.assertEqual(two_million.tax_before_reduction_hkd, Decimal("150000.00"))
        self.assertEqual(three_million.tax_before_reduction_hkd, Decimal("300000.00"))

    def test_connected_entity_without_nomination_warns_and_uses_standard_rate(self):
        result = calculate_hk_profits_tax(
            ProfitsTaxInput(
                "corporation",
                Decimal("3000000"),
                has_connected_entities=True,
                elected_two_tiered=True,
                group_nomination_confirmed=False,
            )
        )

        self.assertFalse(result.two_tiered_applied)
        self.assertEqual(result.risk_level, "high")
        self.assertEqual(result.tax_before_reduction_hkd, Decimal("495000.00"))
        self.assertTrue(any("唯一两级制提名" in warning for warning in result.warnings_zh))

    def test_confirmed_group_nomination_restores_two_tiered_rate(self):
        result = calculate_hk_profits_tax(
            ProfitsTaxInput(
                "corporation",
                Decimal("3000000"),
                has_connected_entities=True,
                elected_two_tiered=True,
                group_nomination_confirmed=True,
            )
        )

        self.assertTrue(result.two_tiered_applied)
        self.assertEqual(result.tax_before_reduction_hkd, Decimal("330000.00"))
        self.assertEqual(result.warnings_zh, ())

    def test_float_money_is_rejected(self):
        with self.assertRaises(ValueError):
            ProfitsTaxInput("corporation", 2000000.0)


class HkFsieTests(unittest.TestCase):
    def test_interest_received_in_hk_without_substance_is_high_risk(self):
        result = assess_fsie_risk(
            FsieInput(True, "interest", received_in_hk=True)
        )

        self.assertTrue(result.in_scope)
        self.assertFalse(result.exempt)
        self.assertEqual(result.risk_level, "high")

    def test_interest_not_received_in_hk_is_out_of_scope(self):
        result = assess_fsie_risk(
            FsieInput(True, "interest", received_in_hk=False)
        )

        self.assertFalse(result.in_scope)
        self.assertFalse(result.exempt)
        self.assertEqual(result.risk_level, "low")

    def test_dividend_participation_exemption(self):
        result = assess_fsie_risk(
            FsieInput(
                True,
                "dividend",
                received_in_hk=True,
                meets_participation_exemption=True,
            )
        )

        self.assertTrue(result.exempt)
        self.assertEqual(result.exemption_basis, "participation_exemption")
        self.assertEqual(result.risk_level, "low")

    def test_equity_disposal_economic_substance(self):
        result = assess_fsie_risk(
            FsieInput(
                True,
                "equity_disposal_gain",
                received_in_hk=True,
                meets_economic_substance=True,
            )
        )

        self.assertTrue(result.exempt)
        self.assertEqual(result.exemption_basis, "economic_substance")

    def test_ip_nexus_exemption(self):
        result = assess_fsie_risk(
            FsieInput(
                True,
                "ip_income",
                received_in_hk=True,
                meets_nexus=True,
            )
        )

        self.assertTrue(result.exempt)
        self.assertEqual(result.exemption_basis, "nexus_approach")

    def test_non_equity_disposal_is_only_in_scope_from_2024(self):
        before = assess_fsie_risk(
            FsieInput(
                True,
                "other_disposal_gain",
                received_in_hk=True,
                tax_year=2023,
            )
        )
        after = assess_fsie_risk(
            FsieInput(
                True,
                "other_disposal_gain",
                received_in_hk=True,
                tax_year=2024,
            )
        )

        self.assertFalse(before.in_scope)
        self.assertTrue(after.in_scope)
        self.assertEqual(after.risk_level, "high")

    def test_intra_group_transfer_is_exempt_but_medium_risk(self):
        result = assess_fsie_risk(
            FsieInput(
                True,
                "other_disposal_gain",
                received_in_hk=True,
                is_intra_group_transfer=True,
                tax_year=2024,
            )
        )

        self.assertTrue(result.exempt)
        self.assertEqual(result.exemption_basis, "intra_group_transfer_relief")
        self.assertEqual(result.risk_level, "medium")

    def test_non_mne_entity_is_out_of_scope(self):
        result = assess_fsie_risk(
            FsieInput(False, "dividend", received_in_hk=True)
        )

        self.assertFalse(result.in_scope)
        self.assertFalse(result.exempt)
        self.assertEqual(result.risk_level, "low")


class HkDtaAndCrsTests(unittest.TestCase):
    def test_25_percent_cor_and_substance_get_five_percent(self):
        result = assess_cn_hk_dividend_dta(
            CnHkDividendDtaInput(
                shareholding_percentage=Decimal("25"),
                has_valid_cor=True,
                has_business_substance=True,
                third_party_redistribution_ratio=Decimal("0"),
                dividend_amount=Decimal("1000000"),
            )
        )

        self.assertTrue(result.eligible_for_5_percent)
        self.assertEqual(result.withholding_rate_percent, Decimal("5"))
        self.assertEqual(result.additional_withholding_exposure, Decimal("0.00"))
        self.assertEqual(result.risk_level, "low")

    def test_below_25_percent_gets_ten_percent_and_five_point_exposure(self):
        result = assess_cn_hk_dividend_dta(
            CnHkDividendDtaInput(
                shareholding_percentage=Decimal("24.99"),
                has_valid_cor=True,
                has_business_substance=True,
                dividend_amount=Decimal("1000000"),
            )
        )

        self.assertFalse(result.eligible_for_5_percent)
        self.assertEqual(result.withholding_rate_percent, Decimal("10"))
        self.assertEqual(
            result.additional_withholding_exposure, Decimal("50000.00")
        )
        self.assertTrue(any("25%" in flag for flag in result.anti_abuse_flags))

    def test_back_to_back_redistribution_above_50_percent_blocks_five_percent(self):
        result = assess_cn_hk_dividend_dta(
            CnHkDividendDtaInput(
                shareholding_percentage=Decimal("100"),
                has_valid_cor=True,
                has_business_substance=True,
                third_party_redistribution_ratio=Decimal("50.01"),
                dividend_amount=Decimal("2000000"),
            )
        )

        self.assertFalse(result.eligible_for_5_percent)
        self.assertEqual(
            result.additional_withholding_exposure, Decimal("100000.00")
        )

    def test_redistribution_at_exactly_50_percent_still_qualifies(self):
        result = assess_cn_hk_dividend_dta(
            CnHkDividendDtaInput(
                shareholding_percentage=Decimal("25"),
                has_valid_cor=True,
                has_business_substance=True,
                third_party_redistribution_ratio=Decimal("50"),
            )
        )

        self.assertTrue(result.eligible_for_5_percent)

    def test_missing_cor_gets_ten_percent(self):
        result = assess_cn_hk_dividend_dta(
            CnHkDividendDtaInput(
                shareholding_percentage=Decimal("100"),
                has_valid_cor=False,
                has_business_substance=True,
            )
        )

        self.assertFalse(result.eligible_for_5_percent)
        self.assertTrue(any("CoR" in flag for flag in result.anti_abuse_flags))

    def test_bank_is_rfi_with_2027_registration_and_six_year_retention(self):
        result = classify_hk_entity_crs(
            HkEntityCrsInput(primary_business_type="bank")
        )

        self.assertEqual(result.classification, "RFI")
        self.assertTrue(result.registration_required)
        self.assertEqual(result.registration_deadline, "2027-01-01")
        self.assertEqual(result.record_retention_years, 6)

    def test_low_passive_ratios_are_active_nfe(self):
        result = classify_hk_entity_crs(
            HkEntityCrsInput(
                primary_business_type="trading",
                passive_income_ratio=Decimal("20"),
                passive_assets_ratio=Decimal("30"),
            )
        )

        self.assertEqual(result.classification, "Active NFE")
        self.assertFalse(result.registration_required)

    def test_high_passive_ratios_are_passive_nfe(self):
        result = classify_hk_entity_crs(
            HkEntityCrsInput(
                primary_business_type="holding",
                passive_income_ratio=Decimal("80"),
                passive_assets_ratio=Decimal("90"),
            )
        )

        self.assertEqual(result.classification, "Passive NFE")
        self.assertTrue(result.controlling_person_reporting_required)

    def test_50_percent_is_conservatively_passive_nfe(self):
        result = classify_hk_entity_crs(
            HkEntityCrsInput(
                passive_income_ratio=Decimal("50"),
                passive_assets_ratio=Decimal("40"),
            )
        )

        self.assertEqual(result.classification, "Passive NFE")


class HkCliAndReferenceTests(unittest.TestCase):
    def test_hk_check_cli_end_to_end_outputs_chinese_report(self):
        payload = {
            "company_name": "示例香港贸易有限公司",
            "profits_tax": {
                "entity_type": "corporation",
                "assessable_profits_hkd": "3000000",
                "apply_2025_26_reduction": True,
            },
            "dta": {
                "shareholding_percentage": "25",
                "has_valid_cor": True,
                "has_business_substance": True,
                "dividend_amount": "1000000",
            },
            "crs": {
                "primary_business_type": "bank",
            },
        }
        with tempfile.TemporaryDirectory() as directory:
            request_path = Path(directory) / "request.json"
            request_path.write_text(
                json.dumps(payload, ensure_ascii=False),
                encoding="utf-8",
            )
            proc = subprocess.run(
                [
                    sys.executable,
                    str(SKILL / "scripts" / "opentaxcheck.py"),
                    "hk-check",
                    "--input",
                    str(request_path),
                ],
                capture_output=True,
                cwd=ROOT,
                text=True,
                encoding="utf-8",
            )

        self.assertEqual(proc.returncode, 0, proc.stderr)
        report = json.loads(proc.stdout)
        self.assertEqual(report["法域"], "香港")
        self.assertIn("利得税", report)
        self.assertEqual(report["利得税"]["应缴税额（港元）"], "327000.00")
        self.assertEqual(report["CRS 实体分类"]["实体分类"], "RFI")
        self.assertNotIn("tax_payable_hkd", proc.stdout)
        self.assertNotIn("_登记截止日", proc.stdout)

    def test_skill_reference_links_resolve_to_shipped_files(self):
        text = (SKILL / "SKILL.md").read_text(encoding="utf-8")
        links = re.findall(r"\]\(([^)]+)\)", text)
        self.assertTrue(links)
        reference_links = [link for link in links if link.startswith("references/")]
        self.assertGreaterEqual(len(reference_links), 8)
        for link in reference_links:
            with self.subTest(link=link):
                self.assertTrue((SKILL / link).is_file(), link)
        for link in links:
            with self.subTest(link=link):
                self.assertTrue(link.startswith(("https://", "references/")), link)

    def test_skill_is_a_thin_controller_under_200_lines(self):
        text = (SKILL / "SKILL.md").read_text(encoding="utf-8")
        self.assertLessEqual(len(text.splitlines()), 200)
        self.assertIn("转交 `crs-report-generator`", text)
        self.assertIn("香港对公体检：`hk-check`", text)


if __name__ == "__main__":
    unittest.main()
