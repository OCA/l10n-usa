# Copyright 2026 Binhex - Edilio Escalona Almira.
# License LGPL-3.0 or later (https://www.gnu.org/licenses/lgpl).
from unittest.mock import patch

from odoo import fields
from odoo.tests import new_test_user
from odoo.tests.common import mute_logger

from ..services.provider_base import ProviderBase
from .common import UsTaxBaseTest

_CACHE_LOGGER = "odoo.addons.l10n_us_sales_tax_engine.services.cache_manager"
_SQL_LOGGER = "odoo.sql_db"


class _RateService(ProviderBase):
    """External provider that always answers 6.5%."""

    def validate_credentials(self):
        return True

    def get_rate(self, payload):
        return self.normalize_response({"rate": 0.065})

    def normalize_response(self, raw):
        return {
            "state_rate": 0.06,
            "county_rate": 0.005,
            "city_rate": 0.0,
            "district_rate": 0.0,
            "total_rate": raw["rate"],
            "county": "Test County",
            "source_date": None,
            "raw_response": raw,
        }


class TestApiCache(UsTaxBaseTest):
    """What the engine does with the cached rates once the purge archives them."""

    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        cls.env["ir.config_parameter"].sudo().set_param(
            "l10n_us_tax.engine_mode", "api"
        )
        cls.provider = cls.env["us.tax.provider"].create(
            {"name": "Test API", "code": "test_api", "priority": 1, "active": True}
        )
        cls.salesman = new_test_user(
            cls.env,
            login="us_tax_cache_salesman",
            groups="sales_team.group_sale_salesman",
        )
        cls.Cache = cls.env["us.tax.api.cache"].sudo()

    def _provider_answers(self):
        services = dict(self.env["us.tax.provider"]._provider_service_classes())
        services["test_api"] = _RateService
        return patch.object(
            type(self.env["us.tax.provider"]),
            "_provider_service_classes",
            return_value=services,
        )

    def _purge(self, entries):
        """Expire the entries and run what the daily purge cron runs."""
        entries.expires_at = fields.Datetime.subtract(fields.Datetime.now(), days=1)
        self.Cache.purge_expired()
        self.assertFalse(entries.active)

    def _provider_entries(self):
        return self.Cache.with_context(active_test=False).search(
            [("provider_id", "=", self.provider.id)]
        )

    def test_write_after_the_purge_reuses_the_archived_entry(self):
        entry = self.Cache.create_or_update(
            "33101|FL|TANGIBLE|2026-10",
            self.provider.id,
            {"total_rate": 0.06},
            ttl_hours=1,
        )
        self._purge(entry)
        written = self.Cache.create_or_update(
            "33101|FL|TANGIBLE|2026-10",
            self.provider.id,
            {"total_rate": 0.07},
            ttl_hours=1,
        )
        self.assertEqual(written, entry)
        self.assertTrue(entry.active)
        self.assertEqual(entry.total_rate, 0.07)
        self.assertGreater(entry.expires_at, fields.Datetime.now())

    def test_order_is_priced_again_after_the_purge(self):
        order = self._create_fl_order(user=self.salesman)
        with self._provider_answers():
            order.action_calculate_us_tax()
            entry = self._provider_entries()
            self.assertEqual(len(entry), 1)
            self._purge(entry)
            order.action_calculate_us_tax()
        self.assertEqual(order.us_tax_source, "api")
        self.assertEqual(self._provider_entries(), entry)
        self.assertTrue(entry.active)

    @mute_logger(_CACHE_LOGGER, _SQL_LOGGER)
    def test_failed_cache_write_does_not_stop_the_calculation(self):
        """A cache row stored by another transaction between lookup and insert.

        The write fails in the database. The rate is already known, so the
        calculation goes on without it.
        """

        def store_twice(**values):
            row = {
                "address_hash": values["address_hash"],
                "provider_id": values["provider_id"],
            }
            self.Cache.create(row)
            self.Cache.create(row)

        order = self._create_fl_order(user=self.salesman)
        with (
            self._provider_answers(),
            patch.object(type(self.Cache), "create_or_update", side_effect=store_twice),
        ):
            order.action_calculate_us_tax()
        self.assertEqual(order.us_tax_source, "api")
        self.assertFalse(self._provider_entries())
