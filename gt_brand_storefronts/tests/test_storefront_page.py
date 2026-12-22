from psycopg2 import IntegrityError
from odoo.exceptions import ValidationError
from odoo.tools import mute_logger
from .common import StorefrontCase


class TestPage(StorefrontCase):
    def test_13_brand(self):
        page = self.page()
        self.assertEqual(page.company_id, self.a)
        self.assertEqual(self.page(website_id=self.site2.id).brand_id, page.brand_id)
        self.assertFalse(page.curated_product_ids)

    @mute_logger('odoo.sql_db')
    def test_14_duplicate(self):
        self.page().action_archive()
        with self.assertRaises(IntegrityError):
            self.page(slug='second')

    def test_15_collection(self):
        self.page()
        page = self.collection()
        self.assertEqual(page.curated_product_ids, self.p)
        self.assertNotEqual(page.public_display_name, self.vendor.name)
        with self.assertRaises(ValidationError):
            page.page_type = 'brand'

    def test_16_missing(self):
        for kw in [dict(brand_id=False), dict(page_type='vendor', brand_id=False), dict(vendor_id=self.vendor.id)]:
            with self.assertRaises(ValidationError):
                self.page(**kw)

    def test_17_ownership(self):
        with self.assertRaises(ValidationError):
            self.page(website_id=self.site3.id)
        with self.assertRaises(ValidationError):
            self.collection(website_id=self.site3.id)
        self.page()
        with self.assertRaises(ValidationError):
            self.site.company_id = self.b

    @mute_logger('odoo.sql_db')
    def test_18_slug(self):
        self.page()
        with self.assertRaises(IntegrityError):
            self.page(brand_id=self.shared.id, slug='trail-shop')

    def test_19_slug(self):
        self.assertEqual(self.page().slug, 'trail-shop')
        with self.assertRaises(ValidationError):
            self.collection(slug=' !!! ')

    def test_29_publication(self):
        page = self.page()
        with self.assertRaises(ValidationError):
            page.write(dict(is_published=True, public_display_name=' '))
        page.is_published = True
        with self.assertRaises(ValidationError):
            self.brand.action_archive()
        page.is_published = False
        with self.assertRaises(ValidationError):
            page.slug = 'new'
        page.action_archive()
        with self.assertRaises(ValidationError):
            page.is_published = True
        page.action_unarchive()
        self.brand.action_archive()
        with self.assertRaises(ValidationError):
            page.is_published = True
