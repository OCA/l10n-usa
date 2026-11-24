# Copyright 2026 Binhex - Edilio Escalona Almira.
# License LGPL-3.0 or later (https://www.gnu.org/licenses/lgpl).
from odoo import api, fields, models
from odoo.exceptions import ValidationError

from odoo.addons.l10n_us_sales_tax_engine.services.address_resolver import (
    normalize_zip,
)


class ResCompany(models.Model):
    _inherit = "res.company"

    us_tax_sourcing = fields.Selection(
        [
            ("destination", "Destination (customer address)"),
            ("origin", "Origin (company address)"),
        ],
        string="US Tax Sourcing",
        default="destination",
        required=True,
        help="Address used by default to rate the US sales tax of new sales "
        "orders and customer invoices. Destination: the customer's delivery "
        "address. Origin: the company address, except for customers outside "
        "the United States. It can be changed on each draft document.",
    )
    us_tax_origin_without_address = fields.Boolean(
        string="Company Address for Customers Without Address",
        help="With destination sourcing, rate new sales orders and customer "
        "invoices with the company address when the customer has no ZIP and "
        "nothing on the document locates the customer in another state or "
        "country. Otherwise such documents are not rated at all.",
    )

    @api.constrains(
        "us_tax_sourcing",
        "us_tax_origin_without_address",
        "zip",
        "state_id",
        "country_id",
    )
    def _check_us_tax_sourcing(self):
        for company in self.filtered(lambda c: c._us_tax_rates_with_own_address()):
            if not company._us_tax_has_us_address():
                raise ValidationError(
                    self.env._(
                        "Company %(company)s needs a 5-digit ZIP, a state and "
                        "United States as country to rate US sales tax with "
                        "its own address.",
                        company=company.display_name,
                    )
                )

    def _us_tax_rates_with_own_address(self):
        """Tell whether the company settings can rate a document by origin."""
        self.ensure_one()
        return self.us_tax_sourcing == "origin" or self.us_tax_origin_without_address

    def _us_tax_has_us_address(self):
        """Tell whether the company address can be used to rate US sales tax."""
        self.ensure_one()
        return bool(
            self.country_id.code == "US"
            and self.state_id
            and normalize_zip(self.zip or "")
        )
