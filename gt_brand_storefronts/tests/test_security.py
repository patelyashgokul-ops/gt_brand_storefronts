from odoo.exceptions import AccessError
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
        from odoo.tests.common import new_test_user
        portal = new_test_user(self.env, login='gt156portal', groups='base.group_portal')
        for user in (portal, self.env.ref('base.public_user')):
            for record in (self.brand, self.collection() if user == portal else self.Page.search([], limit=1)):
                with self.assertRaises(AccessError):
                    record.with_user(user).read(['name'])

    def test_27_shared(self):
        with self.assertRaises(AccessError):
            self.shared.with_user(self.manager).name = 'Oops'
        with self.assertRaises(AccessError):
            self.brand.with_user(self.manager).company_id = False
        self.brand.with_user(self.manager).name = 'Trail'
