# Copyright 2026 Binhex - Carlos R. Rodriguez.
# License LGPL-3.0 or later (https://www.gnu.org/licenses/lgpl).
from lxml import etree

from odoo.exceptions import UserError
from odoo.fields import Command
from odoo.tools.safe_eval import safe_eval

from .common import UsTaxBaseTest


class TestTaxPayableAccount(UsTaxBaseTest):
    """The taxes the engine creates book on the company's payable account."""

    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        cls.env = cls.env(context=dict(cls.env.context, tracking_disable=True))
        cls.env["ir.config_parameter"].sudo().set_param(
            "l10n_us_tax.engine_mode", "local"
        )
        cls.company = cls.env.company
        cls.payable = cls.env["account.account"].create(
            {
                "name": "Sales Tax Payable",
                "code": "252990",
                "account_type": "liability_current",
            }
        )
        cls.other_account = cls.payable.copy({"code": "252991"})
        # Dedicated ZIP with a rate no other record uses, so the tax for it
        # never exists before the test runs.
        jurisdiction = cls.env["us.tax.jurisdiction"].create(
            {
                "name": "Payable Test County",
                "type": "county",
                "state_id": cls.fl.id,
                "county": "PAYABLE TEST",
            }
        )
        cls.env["us.tax.rate"].create(
            {
                "jurisdiction_id": jurisdiction.id,
                "product_tax_category_id": cls.cat_tangible.id,
                "state_rate": 0.06,
                "county_rate": 0.0015,
                "effective_date": "2020-01-01",
                "source": "test",
            }
        )
        cls.env["us.tax.zip.mapping"].create(
            {
                "zip": "32998",
                "state_id": cls.fl.id,
                "jurisdiction_id": jurisdiction.id,
                "county": "PAYABLE TEST",
                "confidence": 1.0,
                "source": "test",
            }
        )
        cls.customer = cls.env["res.partner"].create(
            {
                "name": "Payable Test Customer",
                "zip": "32998",
                "state_id": cls.fl.id,
                "country_id": cls.us.id,
            }
        )

    def _create_invoice(self):
        return self.env["account.move"].create(
            {
                "move_type": "out_invoice",
                "partner_id": self.customer.id,
                "invoice_line_ids": [
                    Command.create(
                        {
                            "product_id": self.product.id,
                            "quantity": 1,
                            "price_unit": 100.0,
                        }
                    )
                ],
            }
        )

    def _calculated_tax(self):
        move = self._create_invoice()
        move.action_calculate_us_tax()
        tax = move.invoice_line_ids.tax_ids
        self.assertEqual(tax.name, "US Sales Tax FL 6.15%")
        return tax

    def _tax_accounts(self, tax):
        lines = tax.invoice_repartition_line_ids | tax.refund_repartition_line_ids
        return lines.filtered(lambda line: line.repartition_type == "tax").mapped(
            "account_id"
        )

    def test_without_the_setting_the_tax_has_no_account(self):
        self.assertFalse(self._tax_accounts(self._calculated_tax()))

    def test_new_tax_books_on_the_payable_account(self):
        self.company.us_tax_payable_account_id = self.payable
        move = self._create_invoice()
        move.action_post()
        tax_line = move.line_ids.filtered(lambda line: line.display_type == "tax")
        self.assertEqual(tax_line.account_id, self.payable)
        tax = tax_line.tax_line_id
        refund_line = tax.refund_repartition_line_ids.filtered(
            lambda line: line.repartition_type == "tax"
        )
        self.assertEqual(refund_line.account_id, self.payable)

    def test_reused_tax_without_account_gets_it(self):
        tax = self._calculated_tax()
        self.assertFalse(self._tax_accounts(tax))
        self.company.us_tax_payable_account_id = self.payable
        self.assertEqual(self._calculated_tax(), tax)
        self.assertEqual(self._tax_accounts(tax), self.payable)

    def test_account_set_by_hand_is_kept(self):
        tax = self._calculated_tax()
        tax.invoice_repartition_line_ids.filtered(
            lambda line: line.repartition_type == "tax"
        ).account_id = self.other_account
        self.company.us_tax_payable_account_id = self.payable
        self._calculated_tax()
        self.assertEqual(
            tax.invoice_repartition_line_ids.account_id, self.other_account
        )
        self.assertEqual(tax.refund_repartition_line_ids.account_id, self.payable)

    def test_exempt_tax_gets_the_account(self):
        self.company.us_tax_payable_account_id = self.payable
        self.customer.write({"zip": "10001", "state_id": self.ny.id})
        move = self._create_invoice()
        move.action_calculate_us_tax()
        self.assertEqual(move.us_tax_source, "exempt_nexus")
        tax = move.invoice_line_ids.tax_ids
        self.assertEqual(self._tax_accounts(tax), self.payable)

    def test_branch_uses_the_account_of_the_root_company(self):
        branch = self.env["res.company"].create(
            {"name": "Payable Test Branch", "parent_id": self.company.id}
        )
        self.env["us.tax.nexus"].create(
            {"company_id": branch.id, "state_id": self.fl.id}
        )
        self.company.us_tax_payable_account_id = self.payable
        order = (
            self.env["sale.order"]
            .with_company(branch)
            .create(
                {
                    "company_id": branch.id,
                    "partner_id": self.customer.id,
                    "order_line": [
                        Command.create(
                            {
                                "product_id": self.product.id,
                                "product_uom_qty": 1.0,
                                "price_unit": 100.0,
                            }
                        )
                    ],
                }
            )
        )
        order.action_calculate_us_tax()
        tax = order.order_line.tax_id
        self.assertEqual(tax.company_id, self.company)
        self.assertEqual(self._tax_accounts(tax), self.payable)

    def test_setting_is_saved_on_the_root_company(self):
        branch = self.env["res.company"].create(
            {"name": "Payable Test Branch", "parent_id": self.company.id}
        )
        settings = (
            self.env["res.config.settings"]
            .with_company(branch)
            .create({"us_tax_payable_account_id": self.payable.id})
        )
        settings.execute()
        self.assertEqual(self.company.us_tax_payable_account_id, self.payable)

    def test_account_of_another_company_is_refused(self):
        other = self.env["res.company"].create({"name": "Payable Other Company"})
        self.env.user.company_ids |= other
        foreign = self.payable.copy(
            {"code": "252992", "company_ids": [Command.set(other.ids)]}
        )
        with self.assertRaisesRegex(UserError, "Incompatible companies"):
            self.company.us_tax_payable_account_id = foreign
        with self.assertRaisesRegex(UserError, "Incompatible companies"):
            self.env["res.config.settings"].create(
                {"us_tax_payable_account_id": foreign.id}
            ).execute()

    def test_setting_only_offers_accounts_of_the_company(self):
        other = self.env["res.company"].create({"name": "Payable Other Company"})
        self.env.user.company_ids |= other
        foreign = self.payable.copy(
            {"code": "252992", "company_ids": [Command.set(other.ids)]}
        )
        view = self.env.ref("l10n_us_sales_tax_engine.res_config_settings_view_us_tax")
        field = etree.fromstring(view.arch).xpath(
            "//field[@name='us_tax_payable_account_id']"
        )[0]
        domain = safe_eval(field.get("domain"), {"company_id": self.company.id})
        offered = (
            self.env["account.account"]
            .with_context(allowed_company_ids=(self.company | other).ids)
            .search(domain)
        )
        self.assertIn(self.payable, offered)
        self.assertNotIn(foreign, offered)
