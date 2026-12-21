# Copyright 2026 Binhex - Edilio Escalona Almira.
# License LGPL-3.0 or later (https://www.gnu.org/licenses/lgpl).
from odoo.fields import Command
from odoo.tests import new_test_user

from .common import UsTaxBaseTest


class TestDownPayment(UsTaxBaseTest):
    """Down payment lines carry no product, so their tax comes from the order.

    Odoo groups a down payment by the taxes of the order lines it is taken
    from, which leaves the share of an exempt line on a line of its own.
    """

    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        cls.exempt_product = cls.env["product.product"].create(
            {
                "name": "Delivery",
                "type": "service",
                "us_tax_category_id": cls.cat_exempt.id,
            }
        )
        cls.user = new_test_user(
            cls.env,
            login="us_tax_down_payment_user",
            groups="sales_team.group_sale_salesman_all_leads,"
            "account.group_account_invoice",
        )

    def _create_confirmed_order(self):
        order = self._create_fl_order(
            {
                "product_id": self.exempt_product.id,
                "product_uom_qty": 1.0,
                "price_unit": 100.0,
            },
            user=self.user,
        )
        order.action_confirm()
        return order

    def _invoice(self, order, method, percentage=0.0):
        wizard = (
            self.env["sale.advance.payment.inv"]
            .with_user(self.user)
            .with_context(active_model="sale.order", active_ids=order.ids)
            .create(
                {
                    "advance_payment_method": method,
                    "amount": percentage,
                    "sale_order_ids": [Command.set(order.ids)],
                }
            )
        )
        wizard.create_invoices()
        invoice = order.invoice_ids.filtered(lambda move: move.state == "draft")
        invoice.action_post()
        return invoice

    def test_down_payment_keeps_the_exempt_share_exempt(self):
        order = self._create_confirmed_order()
        self.assertEqual(order.amount_tax, 7.0)
        down_payment = self._invoice(order, "percentage", 50.0)
        self.assertEqual(down_payment.amount_untaxed, 100.0)
        self.assertEqual(down_payment.amount_tax, 3.5)
        self.assertEqual(
            sorted(down_payment.invoice_line_ids.tax_ids.mapped("name")),
            ["US Sales Tax - Exempt (0%)", "US Sales Tax FL 7%"],
        )

    def test_final_invoice_completes_the_order_tax(self):
        order = self._create_confirmed_order()
        down_payment = self._invoice(order, "percentage", 50.0)
        final = self._invoice(order, "delivered")
        self.assertEqual(final.amount_tax, 3.5)
        self.assertEqual(down_payment.amount_total + final.amount_total, 207.0)
