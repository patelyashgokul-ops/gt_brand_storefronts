from odoo.exceptions import AccessError, ValidationError
from .common import StorefrontCase


class TestCompany(StorefrontCase):
    def test_26_isolation(self):
        page = self.page(website_id=self.site3.id, brand_id=self.other.id)
        for obj in (page, self.other):
            with self.assertRaises(AccessError):
                obj.with_user(self.manager).read(['name'])

    def test_28_changes(self):
        self.p.gt_storefront_brand_id = self.brand
        with self.assertRaises(ValidationError):
            self.p.company_id = False
        with self.assertRaises(ValidationError):
            self.brand.company_id = self.b
        self.collection()
        with self.assertRaises(ValidationError):
            self.vendor.company_id = self.b
