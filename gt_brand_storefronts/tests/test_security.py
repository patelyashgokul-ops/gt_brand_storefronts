from odoo.exceptions import AccessError
from odoo.tests.common import new_test_user
from .common import StorefrontCase


class TestSecurity(StorefrontCase):
    def test_23_write(self):
        with self.assertRaises(AccessError):
            self.brand.with_user(self.reader).name = 'Oops'
        with self.assertRaises(AccessError):
            self.p.with_user(self.reader).gt_storefront_brand_id = self.brand.id
        with self.assertRaises(AccessError):
            self.Wizard.with_user(self.reader).check_access('create')
        with self.assertRaises(AccessError):
            self.Wizard.with_user(self.manager).with_context(
                active_model='product.template', active_ids=self.foreign.ids).default_get(['product_ids'])

    def test_24_publish(self):
        page = self.page()
        with self.assertRaises(AccessError):
            page.with_user(self.reader).is_published = True
        page.with_user(self.manager).is_published = True

    def test_25_external(self):
        portal = new_test_user(self.env, login='gt156portal', groups='base.group_portal')
        page = self.collection()
        for user in (portal, self.env.ref('base.public_user')):
            for record in (self.brand, page):
                with self.assertRaises(AccessError):
                    record.with_user(user).read(['name'])

    def test_27_shared(self):
        with self.assertRaises(AccessError):
            self.shared.with_user(self.manager).name = 'Oops'
        with self.assertRaises(AccessError):
            self.brand.with_user(self.manager).company_id = False
        self.brand.with_user(self.manager).name = 'Trail'
        with self.assertRaises(AccessError):
            self.Brand.with_user(self.manager).create(dict(name='X', code='gt156-x', company_id=False))
        admin = new_test_user(self.env, login='gt156shared', groups='gt_brand_storefronts.group_shared')
        self.shared.with_user(admin).name = 'Authorized'
        self.assertEqual(self.shared.name, 'Authorized')

    def test_manager_without_product_rights(self):
        manager = new_test_user(self.env, login='gt156limited', groups='gt_brand_storefronts.group_manager')
        with self.assertRaises(AccessError):
            self.p.with_user(manager).gt_storefront_brand_id = self.brand.id
        with self.assertRaises(AccessError):
            self.Wizard.with_user(manager).with_context(
                active_model='product.template', active_ids=self.p.ids).default_get(['product_ids'])

    def test_reader_import(self):
        with self.assertRaises(AccessError):
            self.Product.with_user(self.reader).create(dict(name='Import', gt_storefront_brand_id=self.shared.id))
        with self.assertRaises(AccessError):
            self.Product.with_user(self.reader).with_context(
                default_gt_storefront_brand_id=self.shared.id).create(dict(name='Import'))
