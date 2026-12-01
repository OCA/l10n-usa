# Copyright 2026 Binhex - Carlos R. Rodriguez.
# License LGPL-3.0 or later (https://www.gnu.org/licenses/lgpl).
from odoo import fields, models


class ResCompany(models.Model):
    _inherit = "res.company"

    us_tax_payable_account_id = fields.Many2one(
        "account.account",
        string="US Sales Tax Payable Account",
        check_company=True,
        help="Liability account the US sales taxes created by the engine book "
        "the collected tax on. It is set on the taxes that have none; an "
        "account already on a tax is kept. The taxes are shared by a company "
        "and its branches, so the account of the main company is used.",
    )
