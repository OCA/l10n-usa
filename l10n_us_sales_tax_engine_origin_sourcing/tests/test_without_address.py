# Copyright 2026 Binhex - Carlos R. Rodriguez.
# License LGPL-3.0 or later (https://www.gnu.org/licenses/lgpl).
from odoo.exceptions import ValidationError
from odoo.fields import Command
from odoo.tests import new_test_user
from odoo.tests.common import mute_logger

from .common import UsTaxOriginCommon


class TestCustomerWithoutAddress(UsTaxOriginCommon):
    """Destination sourcing with the company address for unlocated customers."""

    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        cls.branch_a1.us_tax_origin_without_address = True
        cls.settings_user = new_test_user(
            cls.env,
            login="us_tax_without_address_settings",
            groups="base.group_system,base.group_partner_manager",
            company_id=cls.root.id,
            company_ids=[Command.set((cls.root | cls.branch_a1 | cls.branch_a2).ids)],
        )

    def _create_partner(self, **vals):
        return self.env["res.partner"].create({"name": "Unlocated Customer", **vals})

    def _create_invoice(self, company, partner, move_type="out_invoice"):
        return (
            self.env["account.move"]
            .with_user(self.user)
            .with_company(company)
            .create(
                {
                    "move_type": move_type,
                    "company_id": company.id,
                    "partner_id": partner.id,
                    "invoice_date": "2026-01-15",
                    "invoice_line_ids": [
                        Command.create(
                            {
                                "product_id": self.product.id,
                                "quantity": 1.0,
                                "price_unit": 100.0,
                            }
                        )
                    ],
                }
            )
        )

    def _last_log(self, record):
        return self.env["us.tax.calculation.log"].search(
            [("res_model", "=", record._name), ("res_id", "=", record.id)],
            order="id desc",
            limit=1,
        )

    def _us_taxes(self, order):
        return order.order_line.tax_id.filtered(
            lambda tax: tax.name.startswith("US Sales Tax")
        )

    def test_customer_without_address_uses_company(self):
        order = self._create_order(self.branch_a1, self.partner_no_address)
        self.assertTrue(order.us_tax_based_on_company)
        order.action_confirm()
        self.assertEqual(order.order_line.tax_id.name, "US Sales Tax FL 6.5%")
        log = self._last_log(order)
        self.assertEqual(log.us_tax_sourcing, "origin")
        self.assertEqual(log.shipping_zip, "32991")

    def test_setting_off_is_unchanged(self):
        self.assertFalse(self.branch_a2.us_tax_origin_without_address)
        order = self._create_order(self.branch_a2, self.partner_no_address)
        self.assertFalse(order.us_tax_based_on_company)
        order.action_calculate_us_tax()
        self.assertFalse(self._us_taxes(order))

    def test_customer_with_zip_keeps_destination(self):
        order = self._create_order(self.branch_a1, self.partner_fl)
        self.assertFalse(order.us_tax_based_on_company)
        order.action_calculate_us_tax()
        self.assertEqual(order.order_line.tax_id.name, "US Sales Tax FL 7%")
        self.assertEqual(self._last_log(order).us_tax_sourcing, "destination")

    def test_same_state_without_zip_uses_company(self):
        partner = self._create_partner(state_id=self.fl.id, country_id=self.us.id)
        order = self._create_order(self.branch_a1, partner)
        self.assertTrue(order.us_tax_based_on_company)
        order.action_calculate_us_tax()
        self.assertEqual(order.order_line.tax_id.name, "US Sales Tax FL 6.5%")

    @mute_logger("odoo.addons.l10n_us_sales_tax_engine.services.tax_engine")
    def test_customer_located_elsewhere_keeps_destination(self):
        cases = {
            "other state": {"state_id": self.tx.id},
            "other country": {"country_id": self.env.ref("base.es").id},
            "foreign postal code": {"zip": "H2X 1Y4"},
        }
        for label, vals in cases.items():
            with self.subTest(case=label):
                order = self._create_order(self.branch_a1, self._create_partner(**vals))
                self.assertFalse(order.us_tax_based_on_company)
                order.action_calculate_us_tax()
                self.assertFalse(self._us_taxes(order))

    def test_empty_delivery_contact_of_customer_located_elsewhere(self):
        delivery = self.env["res.partner"].create(
            {
                "name": "Empty Delivery Contact",
                "type": "delivery",
                "parent_id": self.partner_tx.id,
                "street": False,
                "city": False,
                "zip": False,
                "state_id": False,
                "country_id": False,
            }
        )
        order = self._create_order(self.branch_a1, self.partner_tx)
        order.partner_shipping_id = delivery
        self.assertFalse(order.us_tax_based_on_company)

    def test_invoice_address_located_elsewhere_unchecks_the_box(self):
        order = self._create_order(self.branch_a1, self.partner_no_address)
        self.assertTrue(order.us_tax_based_on_company)
        order.partner_invoice_id = self.partner_tx
        self.assertFalse(order.us_tax_based_on_company)

    def test_delivery_contact_without_zip_of_in_state_customer(self):
        """The delivery address is the one rated, and it has no ZIP."""
        delivery = self.env["res.partner"].create(
            {
                "name": "Delivery Contact Without ZIP",
                "type": "delivery",
                "parent_id": self.partner_fl.id,
                "zip": False,
            }
        )
        order = self._create_order(self.branch_a1, self.partner_fl)
        order.partner_shipping_id = delivery
        self.assertTrue(order.us_tax_based_on_company)
        order.action_calculate_us_tax()
        self.assertEqual(order.order_line.tax_id.name, "US Sales Tax FL 6.5%")

    def test_exempt_customer_without_address(self):
        partner = self._create_partner(us_tax_exempt=True)
        order = self._create_order(self.branch_a1, partner)
        self.assertTrue(order.us_tax_based_on_company)
        order.action_calculate_us_tax()
        self.assertEqual(order.us_tax_source, "exempt_partner")
        self.assertEqual(order.amount_tax, 0.0)

    def test_invoice_and_refund_use_company(self):
        invoice = self._create_invoice(self.branch_a1, self.partner_no_address)
        self.assertTrue(invoice.us_tax_based_on_company)
        invoice.action_post()
        self.assertEqual(invoice.invoice_line_ids.tax_ids.name, "US Sales Tax FL 6.5%")
        refund = invoice._reverse_moves()
        self.assertTrue(refund.us_tax_based_on_company)
        refund.action_calculate_us_tax()
        self.assertEqual(
            refund.invoice_line_ids.tax_ids, invoice.invoice_line_ids.tax_ids
        )

    def test_vendor_bill_never_checked(self):
        bill = self._create_invoice(
            self.branch_a1, self.partner_no_address, move_type="in_invoice"
        )
        self.assertFalse(bill.us_tax_based_on_company)

    def test_setting_requires_company_us_address(self):
        with self.assertRaises(ValidationError):
            self.branch_a1.with_user(self.settings_user).zip = False
        with self.assertRaises(ValidationError):
            self.branch_a1.partner_id.with_user(self.settings_user).state_id = False
        no_zip = self._create_branch("US Tax Branch No ZIP", False, self.fl)
        with self.assertRaises(ValidationError):
            no_zip.us_tax_origin_without_address = True

    def test_setting_is_saved_per_company(self):
        settings = (
            self.env["res.config.settings"]
            .with_user(self.settings_user)
            .with_company(self.branch_a2)
            .create({"us_tax_origin_without_address": True})
        )
        settings.execute()
        self.assertTrue(self.branch_a2.us_tax_origin_without_address)
        self.assertFalse(self.root.us_tax_origin_without_address)
