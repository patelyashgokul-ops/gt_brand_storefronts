from odoo import Command
from odoo.tests.common import TransactionCase, new_test_user, tagged


@tagged('post_install', '-at_install')
class StorefrontCase(TransactionCase):
    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        env = cls.env
        cls.Brand = env['gt.storefront.brand']
        cls.Page = env['gt.storefront.page']
        cls.Product = env['product.template']
        cls.Wizard = env['gt.storefront.brand.assignment.wizard']
        cls.a = env.company
        cls.b = env['res.company'].create({'name': 'PureLeaf Labs'})
        cls.site = env['website'].search([('company_id', '=', cls.a.id)], limit=1)
        cls.site2, cls.site3 = env['website'].create([
            {'name': 'Northstar Outlet', 'company_id': cls.a.id},
            {'name': 'PureLeaf Direct', 'company_id': cls.b.id}])
        cls.vendor = env['res.partner'].create({'name': 'Summit Distribution'})
        cls.shared, cls.brand, cls.other = cls.Brand.create([
            dict(name='Northstar Electronics', code=' gt156-ns ', company_id=False),
            dict(name='UrbanPeak Sports', code='up', company_id=cls.a.id),
            dict(name='PureLeaf Beauty', code='pl', company_id=cls.b.id)])
        cls.p, cls.q, cls.global_p, cls.foreign, cls.old = cls.Product.create([
            dict(name='Trail Pack', company_id=cls.a.id, is_published=True),
            dict(name='Trail Lamp', company_id=cls.a.id, is_published=False),
            dict(name='Pocket Radio', company_id=False),
            dict(name='Aloe', company_id=cls.b.id),
            dict(name='Old Radio', company_id=cls.a.id, active=False)])
        cls.manager = new_test_user(env, login='gt156manager',
                                    groups='base.group_user,gt_brand_storefronts.group_manager,product.group_product_manager')
        cls.reader = new_test_user(env, login='gt156reader',
                                   groups='base.group_user,gt_brand_storefronts.group_user,product.group_product_manager')

    def page(self, **kw):
        vals = dict(name='Trail', slug='Trail Shop', website_id=self.site.id,
                    brand_id=self.brand.id, public_display_name='Trail Shop')
        return self.Page.create(dict(vals, **kw))

    def collection(self, **kw):
        return self.page(**dict(dict(page_type='vendor', brand_id=False, vendor_id=self.vendor.id,
                                     curated_product_ids=[Command.set(self.p.ids)]), **kw))

    def wizard(self, products, brand):
        return self.Wizard.with_user(self.manager).create(dict(
            product_ids=[Command.set(products.ids)], brand_id=brand.id))
