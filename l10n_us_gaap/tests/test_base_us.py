# Copyright (C) 2019 Odoo GAP
# Copyright (C) 2019 Open Source Integrators
# License AGPL-3.0 or later (http://www.gnu.org/licenses/agpl).

import logging

from odoo.tests.common import TransactionCase, tagged

_logger = logging.getLogger("us_gaap")


class TestChartAcount(TransactionCase):
    def test_basic(self):
        _logger.debug("Creating chart of account")
        self.company = self.env.ref("l10n_us_gaap.demo_company_us_gaap")
        bank_account = (
            self.env["account.account"]
            .with_company(self.company)
            .search([("code", "=", "111102"), ("company_ids", "in", self.company.ids)])
        )
        liquidity_transfer = (
            self.env["account.account"]
            .with_company(self.company)
            .search([("code", "=", "111701"), ("company_ids", "in", self.company.ids)])
        )
        finished_goods = (
            self.env["account.account"]
            .with_company(self.company)
            .search([("code", "=", "133000"), ("company_ids", "in", self.company.ids)])
        )
        self.assertEqual(bank_account.name, "Bank Suspense Account")
        self.assertEqual(liquidity_transfer.name, "Liquidity Transfer")
        self.assertEqual(finished_goods.name, "Finished Goods")


@tagged("post_install", "-at_install")
class TestChartGroups(TransactionCase):
    def test_account_groups(self):
        company = self.env["res.company"].create(
            {"name": "US GAAP Test", "country_id": self.env.ref("base.us").id}
        )
        self.env["account.chart.template"].try_loading(
            "us_gaap", company, install_demo=False
        )
        accounts = (
            self.env["account.account"]
            .with_company(company)
            .search(
                [
                    ("code", "in", ["222000", "333000", "411010"]),
                    ("company_ids", "in", company.ids),
                ],
                order="code",
            )
        )
        self.assertEqual(
            accounts.mapped("group_id.code_prefix_start"), ["222", "333", "411"]
        )
        self.assertFalse(
            self.env["account.tax.group"].search([("company_id", "=", company.id)])
        )
