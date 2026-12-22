from datetime import datetime, timedelta
from unittest.mock import patch

from odoo import fields
from odoo.exceptions import AccessError, ValidationError
from .common import StorefrontCase


class TestCampaign(StorefrontCase):
    def setUp(self):
        super().setUp()
        self.C = self.env['gt.storefront.campaign'].with_user(self.manager)
        self.store = self.collection()
        self.start = datetime(2026, 3, 8, 6, 30)
        self.end = self.start + timedelta(hours=1)
        self.vals = dict(name='Internal', storefront_id=self.store.id, is_enabled=True,
                         start_datetime=self.start, end_datetime=self.end)

    def test_301_310_configuration(self):
        for k in ('start_datetime', 'end_datetime', 'storefront_id'):
            with self.assertRaises(ValidationError):
                self.C.create({a: b for a, b in self.vals.items() if a != k})
        for change in [dict(end_datetime=self.start), dict(end_datetime=self.start - timedelta(days=1)),
                       dict(company_id=self.b.id), dict(website_id=self.site2.id)]:
            with self.assertRaises(ValidationError):
                self.C.create(self.vals | change)
        c = self.C.create(self.vals)
        c.priority = 123
        self.assertEqual((c.website_id, c.company_id, c.priority), (self.site, self.a, 123))
        with self.assertRaises(AccessError):
            c.with_user(self.env.ref('base.public_user')).read(['name'])
        with self.assertRaises(AccessError):
            c.with_user(self.reader).priority = 9
        remote = self.page(website_id=self.site3.id, brand_id=self.other.id)
        with self.assertRaises(AccessError):
            self.C.create(self.vals | dict(storefront_id=remote.id))
        with self.assertRaises(ValidationError):
            self.store.website_id = self.site2

    def test_311_326_window(self):
        c = self.C.create(self.vals)
        for seconds, status in [(-1, 'scheduled'), (0, 'running'), (3599, 'running'),
                                (3600, 'expired'), (3601, 'expired')]:
            with patch.object(fields.Datetime, 'now', return_value=self.start + timedelta(seconds=seconds)):
                c.invalidate_recordset()
                self.assertEqual(c.effective_status, status)
                self.assertTrue(self.C.search_count([('id', '=', c.id), ('effective_status', '=', status)]))
                self.assertEqual(bool(self.C._winner(self.store)), status == 'running')
        local = c.with_context(tz='America/New_York')
        self.assertEqual([fields.Datetime.context_timestamp(local, t).hour for t in (self.start, self.end)], [1, 3])
        with patch.object(fields.Datetime, 'now', return_value=self.start + timedelta(minutes=30)):
            early = self.C.create(self.vals | dict(priority=20))
            late = self.C.create(self.vals | dict(priority=20, start_datetime=self.start + timedelta(minutes=10)))
            tie = self.C.create(self.vals | dict(priority=20, start_datetime=late.start_datetime))
            self.assertTrue(tie.overlaps)
            for winner in (tie, late, early, c):
                self.assertEqual(self.C._winner(self.store), winner)
                if winner == tie:
                    winner.action_archive()
                elif winner == late:
                    winner.end_datetime = self.start + timedelta(minutes=20)
                else:
                    winner.is_enabled = False
            self.assertFalse(self.C._winner(self.store))

    def test_332_336_targets(self):
        vals = self.vals | dict(cta_type='product')
        for p in (self.q, self.global_p, self.foreign):
            with self.assertRaises((ValidationError, AccessError)):
                self.C.create(vals | dict(target_product_id=p.id))
        price = self.p.list_price
        c = self.C.create(vals | dict(target_product_id=self.p.id))
        self.assertEqual(c.target_product_id.list_price, price)
        self.assertEqual(self.store.with_user(self.manager).campaign_count, 1)

    def test_353_364_publication(self):
        page = self.page().with_user(self.manager)
        page.action_publish()
        self.assertTrue(page.empty_catalog)
        with self.assertRaises(AccessError):
            page.with_user(self.reader).action_unpublish()
        page.action_unpublish()
        self.brand.action_archive()
        self.brand.action_unarchive()
        self.assertFalse(page.is_published)
        self.assertFalse(self.q.is_published)
        with self.assertRaises(ValidationError):
            self.collection(slug='a' * 161)

