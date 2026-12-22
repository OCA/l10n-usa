# Copyright 2026 Binhex - Edilio Escalona Almira.
# License AGPL-3.0 or later (https://www.gnu.org/licenses/agpl).

from odoo import Command
from odoo.tests import new_test_user, tagged

from odoo.addons.base.tests.common import BaseCommon


@tagged("post_install", "-at_install")
class TestMisReport(BaseCommon):
    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        cls.us_company = cls._create_company(
            name="US GAAP Test", country_id=cls.env.ref("base.us").id
        )
        cls.chart = cls.env["account.chart.template"].with_company(cls.us_company)
        cls.chart.try_loading("us_gaap", cls.us_company, install_demo=False)
        cls.bank_account = (
            cls.env["account.journal"]
            .search(
                [("type", "=", "bank"), ("company_id", "=", cls.us_company.id)],
                limit=1,
            )
            .default_account_id
        )
        cls._post_entry({"41101": -100})
        cls.report_user = new_test_user(
            cls.env,
            login="us_gaap_report_user",
            groups="account.group_account_readonly",
            company_id=cls.us_company.id,
            company_ids=[Command.set(cls.us_company.ids)],
        )

    @classmethod
    def _post_entry(cls, balances):
        """Post the balance of each account with the bank as counterpart."""
        lines = [
            Command.create(
                {
                    "account_id": cls.chart.ref(f"l10n_us_gaap_account_{code}").id,
                    "balance": balance,
                }
            )
            for code, balance in balances.items()
        ]
        lines.append(
            Command.create(
                {
                    "account_id": cls.bank_account.id,
                    "balance": -sum(balances.values()),
                }
            )
        )
        cls.env["account.move"].with_company(cls.us_company).create(
            {"date": "2025-06-30", "line_ids": lines}
        ).action_post()

    def _evaluate(self, xmlid):
        report = self.env.ref(xmlid).with_user(self.report_user)
        aep = report._prepare_aep(self.us_company.with_user(self.report_user))
        return report.evaluate(aep, "2025-01-01", "2025-12-31")

    def test_balance_sheet(self):
        values = self._evaluate(
            "l10n_us_gaap_mis_report.mis_report_l10n_us_gaap_balance_sheet"
        )
        self.assertEqual(values["us_1_1_1"], 100)
        self.assertEqual(values["us_1"], 100)
        self.assertEqual(values["us_2"], 0)
        self.assertEqual(values["us_3_2_2"], 100)
        self.assertEqual(values["us_3"], 100)
        self.assertEqual(values["us_9999"], 0)

    def test_income_statement(self):
        values = self._evaluate(
            "l10n_us_gaap_mis_report.mis_report_l10n_us_gaap_income_statement"
        )
        self.assertEqual(values["us_4_1_1"], 100)
        self.assertEqual(values["us_4"], 100)
        self.assertEqual(values["operating_expenses"], 0)
        self.assertEqual(values["net_income"], 100)

    def test_gains_and_losses(self):
        self._post_entry({"6110": 10, "61101": -5, "61102": 20, "6111": 40})
        values = self._evaluate(
            "l10n_us_gaap_mis_report.mis_report_l10n_us_gaap_income_statement"
        )
        self.assertEqual(values["us_6_1_1"], -15)
        self.assertEqual(values["us_6_1_10"], -10)
        self.assertEqual(values["us_6_1_11"], -40)
        self.assertEqual(values["us_6_1"], -65)
        self.assertEqual(values["net_income"], 35)

    def test_income_tax(self):
        self._post_entry({"7": 30})
        values = self._evaluate(
            "l10n_us_gaap_mis_report.mis_report_l10n_us_gaap_income_statement"
        )
        self.assertEqual(values["earnings_before_income_taxes"], 100)
        self.assertEqual(values["us_7"], -30)
        self.assertEqual(values["net_income"], 70)
