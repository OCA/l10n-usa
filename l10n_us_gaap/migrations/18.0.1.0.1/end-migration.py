# License AGPL-3.0 or later (http://www.gnu.org/licenses/agpl).
from odoo import SUPERUSER_ID, api


def migrate(cr, version):
    """Turn the tax groups created from the chart into account groups.

    Tax groups that some tax uses are kept, without their external ID, because
    the account group takes it.
    """
    env = api.Environment(cr, SUPERUSER_ID, {})
    xmlids = env["ir.model.data"].search(
        [
            ("module", "=", "account"),
            ("model", "=", "account.tax.group"),
            ("name", "like", "l10n_us_gaap_account_group_"),
        ]
    )
    tax_groups = env["account.tax.group"].browse(xmlids.mapped("res_id")).exists()
    xmlids.unlink()
    taxes = (
        env["account.tax"]
        .with_context(active_test=False)
        .search([("tax_group_id", "in", tax_groups.ids)])
    )
    (tax_groups - taxes.tax_group_id).unlink()
    companies = env["res.company"].search(
        [("chart_template", "=", "us_gaap")], order="parent_path"
    )
    for company in companies:
        env["account.chart.template"].try_loading(
            "us_gaap", company, force_create=False
        )
