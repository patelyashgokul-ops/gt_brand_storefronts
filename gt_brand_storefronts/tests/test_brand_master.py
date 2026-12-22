from psycopg2 import IntegrityError
from odoo import Command
from odoo.exceptions import ValidationError
from odoo.tools import mute_logger
from .common import StorefrontCase


class TestBrand(StorefrontCase):
    def test_01_shared(self):
        self.assertFalse(self.shared.company_id)
        self.assertEqual(self.shared.code, 'GT156-NS')

    def test_artwork(self):
        from odoo.tools.binary import BinaryBytes
        from odoo.tools import file_open
        with file_open('gt_brand_storefronts/static/description/icon.png', 'rb') as stream:
            image = BinaryBytes(stream.read())
        self.brand.write(dict(logo=image, description='<p>Trail gear</p>'))
        self.assertTrue(self.brand.logo)
        self.assertIn('Trail gear', self.brand.description)

    def test_02_owned(self):
        self.assertEqual(self.brand.company_id, self.a)
        self.other.code = 'up'

    def test_03_required(self):
        for vals in [dict(name='x'), dict(code='x'), dict(name=' ', code='x')]:
            with self.assertRaises(ValidationError):
                self.Brand.create(vals)

    @mute_logger('odoo.sql_db')
    def test_04_shared_unique(self):
        self.shared.action_archive()
        with self.assertRaises(IntegrityError):
            self.Brand.create(dict(name='x', code='gt156-ns', company_id=False))

    @mute_logger('odoo.sql_db')
    def test_05_owned_unique(self):
        with self.assertRaises(IntegrityError):
            self.Brand.create(dict(name='x', code=' UP ', company_id=self.a.id))

    def test_06_assignment(self):
        self.p.with_user(self.manager).gt_storefront_brand_id = self.brand.id
        self.assertEqual(self.p.product_variant_id.gt_storefront_brand_id, self.brand)

    def test_create_batch(self):
        batch = self.Product.with_user(self.manager).create([
            dict(name='Daypack', company_id=self.a.id, gt_storefront_brand_id=self.brand.id),
            dict(name='Compass', company_id=False, gt_storefront_brand_id=self.shared.id)])
        self.assertEqual(batch.gt_storefront_brand_id, self.brand | self.shared)

    def test_07_cross(self):
        with self.assertRaises(ValidationError):
            self.p.gt_storefront_brand_id = self.other

    def test_08_shared_product(self):
        self.global_p.gt_storefront_brand_id = self.shared
        with self.assertRaises(ValidationError):
            self.global_p.gt_storefront_brand_id = self.brand

    def test_09_inactive(self):
        self.brand.action_archive()
        with self.assertRaises(ValidationError):
            self.Product.create(dict(name='x', company_id=self.a.id, gt_storefront_brand_id=self.brand.id))

    def test_10_preserve(self):
        self.p.gt_storefront_brand_id = self.brand
        self.brand.action_archive()
        self.p.name = 'Renamed'
        self.assertEqual(self.p.gt_storefront_brand_id, self.brand)
        self.brand.action_unarchive()
        self.assertTrue(self.brand.active)

    def test_11_delete(self):
        self.old.gt_storefront_brand_id = self.brand
        with self.assertRaises(ValidationError):
            self.brand.unlink()
        self.page(brand_id=self.shared.id)
        with self.assertRaises(ValidationError):
            self.shared.unlink()

    def test_12_scope(self):
        (self.old | self.p | self.foreign).gt_storefront_brand_id = self.shared
        brand = self.shared.with_user(self.reader)
        self.assertEqual(brand.product_count, 1)
        self.assertEqual(self.Product.with_user(self.reader).search(brand.action_products()['domain']), self.p)

    def test_30_native(self):
        attr = self.env['product.attribute'].create(dict(name='Finish', value_ids=[
            Command.create(dict(name='Matte')), Command.create(dict(name='Gloss'))]))
        self.p.attribute_line_ids = [Command.create(dict(attribute_id=attr.id,
                                                          value_ids=[Command.set(attr.value_ids.ids)]))]
        self.assertEqual(len(self.p.product_variant_ids), 2)
        def snapshot():
            return [(p.list_price, p.is_published, p.taxes_id.ids, p.product_variant_ids.ids, p.sale_ok)
                    for p in self.p | self.q]
        before = snapshot()
        (self.p | self.q).gt_storefront_brand_id = self.brand
        self.assertEqual(snapshot(), before)
        self.assertEqual(self.p.product_variant_ids.gt_storefront_brand_id, self.brand)
