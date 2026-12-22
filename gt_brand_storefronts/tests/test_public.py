from lxml import html

from odoo import Command
from odoo.tests.common import HttpCase, new_test_user, tagged
from odoo.tools import file_open
from odoo.tools.binary import BinaryBytes


@tagged('post_install', '-at_install')
class TestPublic(HttpCase):
    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        env = cls.env
        cls.site = env['website'].search([], limit=1)
        cls.other = env['website'].create(dict(name='Elsewhere', company_id=env.company.id))
        cls.company = env['res.company'].create(dict(name='Elsewhere Co'))
        cls.remote = env['website'].create(dict(name='Remote', company_id=cls.company.id))
        cls.cat, cls.alt = env['product.public.category'].create([dict(name='Cloud gear'), dict(name='Camp gear')])
        cls.brand, cls.second = env['gt.storefront.brand'].create([
            dict(name='Staff only', code='TEST-156-' + s, company_id=False) for s in 'ab'])
        cls.Page = env['gt.storefront.page']
        cls.Product = env['product.template']
        cls.p, cls.q, cls.r = cls.Product.create([
            dict(name=name, list_price=price, is_published=True, gt_storefront_brand_id=brand.id,
                 public_categ_ids=[Command.set(cat.ids)])
            for name, price, brand, cat in [('Quartz Kite', 12, cls.brand, cls.cat),
                                            ('Quartz Tent', 50, cls.brand, cls.alt),
                                            ('Jasper Kite', 25, cls.second, cls.cat)]])
        with file_open('gt_brand_storefronts/static/description/icon.png', 'rb') as stream:
            logo = BinaryBytes(stream.read())
        cls.a, cls.b, cls.c, cls.d = cls.Page.create([
            dict(name='Internal 156', public_display_name=slug.title(), slug=slug, brand_id=brand.id,
                 website_id=site.id, is_published=True, featured=True, logo=logo)
            for slug, brand, site in [('quartz', cls.brand, cls.site), ('jasper', cls.second, cls.site),
                                      ('remote', cls.brand, cls.other), ('cosmos', cls.brand, cls.remote)]])
        cls.partner = env['res.partner'].create(dict(name='Confidential 156', email='secret156@example.org'))
        cls.v, cls.v2 = cls.Page.create([
            dict(name='Do not show', page_type='vendor', public_display_name=slug.title(), slug=slug,
                 website_id=cls.site.id, vendor_id=cls.partner.id, curated_product_ids=[Command.set(cls.p.ids)],
                 is_published=True) for slug in ('editorial', 'outdoor')])

    def get(self, path, status=200):
        response = self.url_open(path)
        self.assertEqual(response.status_code, status, path)
        return response

    def titles(self, path, expected):
        doc = html.fromstring(self.get(path).content)
        titles = [el.text_content().strip() for el in doc.xpath("//*[contains(@class,'o_wsale_products_item_title')]/a")]
        self.assertCountEqual(titles, expected, path)
        return doc

    def test_201_213_directory(self):
        doc = html.fromstring(self.get('/brands?q=Quartz').content)
        cards = doc.xpath("//a[contains(@class,'gt_feature')]")
        self.assertEqual(len(cards), 1)
        self.assertIn('Quartz', cards[0].text_content())
        self.assertIn('2 products', cards[0].text_content())
        self.assertNotIn('Remote', self.get('/brands').text)
        self.get('/brands/quartz')
        self.get('/brands/no-such-slug', 404)
        self.a.is_published = False
        self.assertIn('No collections found', self.get('/brands?q=Quartz').text)
        self.get('/brands/quartz', 404)
        self.a.active = False
        self.get('/brands/quartz', 404)
        (self.c | self.d).write(dict(is_published=False))
        self.brand.active = False
        self.assertNotIn('/brands/quartz', self.get('/brands').text)
        self.get('/brands/quartz', 404)

    def test_214_223_membership(self):
        path = '/brands/quartz'
        self.titles(path, [self.p.name, self.q.name])
        self.q.active = False
        doc = self.titles(path, [self.p.name])
        self.assertNotIn('Camp gear', doc.xpath("//nav[contains(@class,'gt_links')]")[0].text_content())
        self.p.is_published = False
        self.titles(path, [])
        self.p.is_published = True
        self.titles(path, [self.p.name])
        self.p.sale_ok = False
        self.titles(path, [])
        self.p.write(dict(sale_ok=True, gt_storefront_brand_id=self.second.id))
        self.titles(path, [])
        self.titles('/brands/jasper?search=Quartz', [self.p.name])

    def test_224_230_curated(self):
        self.env['product.supplierinfo'].create(dict(partner_id=self.partner.id, product_tmpl_id=self.q.id))
        self.assertIn('/vendors/editorial', self.get('/vendors').text)
        path = '/vendors/editorial'
        doc = self.titles(path, [self.p.name])
        for secret in (self.partner.name, self.partner.email, self.v.name):
            self.assertNotIn(secret, doc.text_content())
        self.v.curated_product_ids = [Command.clear()]
        self.titles(path, [])
        self.titles('/vendors/outdoor', [self.p.name])
        self.v.is_published = False
        self.get(path, 404)

    def test_231_240_shop(self):
        path = '/shop?brands=quartz'
        self.titles(path, [self.p.name, self.q.name])
        self.titles(path + ',jasper', [self.p.name, self.q.name, self.r.name])
        self.titles(self.cat.website_url + '?brands=quartz', [self.p.name])
        doc = self.titles(path + '&search=Kite', [self.p.name])
        self.assertTrue(doc.xpath("//a[contains(., 'Clear brands') and contains(@href, 'search=Kite')]"))
        self.titles(path + '&min_price=30', [self.q.name])
        attr = self.env['product.attribute'].create(dict(name='Print', value_ids=[
            Command.create(dict(name='Stripes')), Command.create(dict(name='Dots'))]))
        (self.p | self.r).write(dict(attribute_line_ids=[Command.create(dict(
            attribute_id=attr.id, value_ids=[Command.set(attr.value_ids.ids)]))]))
        self.titles(path + f'&print-{attr.id}=stripes-{attr.value_ids[0].id}', [self.p.name])
        self.site.shop_ppg = 1
        doc = self.titles(path + '&order=list_price+desc', [self.q.name])
        self.assertIn('2 products', ' '.join(doc.xpath("//details[contains(@class,'gt_panel')]/..")[0].text_content().split()))
        self.titles('/shop/page/2?brands=quartz&order=list_price+desc', [self.p.name])
        self.titles('/brands/quartz?order=list_price+desc', [self.q.name])

    def test_241_245_invalid(self):
        self.titles('/shop?brands=quartz,quartz', [self.p.name, self.q.name])
        for value in ('', 'remote', 'quartz,', 'quartz,missing', 'x' * 161, 'bad%20slug',
                      'quartz&brands=jasper', 'quartz&order=random', 'quartz&category=invalid',
                      ','.join(['quartz'] * 13)):
            self.get('/shop?brands=' + value, 404)
        self.a.is_published = False
        (self.c | self.d).write(dict(is_published=False))
        self.brand.active = False
        self.get('/shop?brands=quartz', 404)

    def test_246_249_link(self):
        path = self.p.website_url
        self.assertIn('/brands/quartz', self.get(path).text)
        self.a.is_published = False
        self.assertNotIn('/brands/quartz', self.get(path).text)
        (self.c | self.d).write(dict(is_published=False))
        self.brand.active = False
        self.assertNotIn('/brands/quartz', self.get(path).text)
        self.p.gt_storefront_brand_id = False
        self.assertNotIn('/brands/quartz', self.get(path).text)

    def test_252_258_isolation(self):
        self.p.website_id = self.other
        self.q.company_id = self.company
        self.titles('/brands/quartz', [])
        self.get('/brands/remote?website_id=%d' % self.other.id, 404)
        self.get('/brands/cosmos?company_id=%d' % self.company.id, 404)
        self.a.is_published = False
        self.get('/brands/quartz', 404)
        new_test_user(self.env, login='gt_public_portal', password='portal', groups='base.group_portal')
        self.authenticate('gt_public_portal', 'portal')
        self.get('/brands/quartz', 404)
        self.get('/brands/remote', 404)

    def test_259_263_media(self):
        path = '/brands/quartz/media/'
        self.assertIn('no-store', self.get(path + 'logo').headers['Cache-Control'])
        self.get(path + 'vendor_id', 404)
        self.get(path + 'logo?width=10000', 404)
        self.a.description = '<p>Approved</p><script>alert(156)</script>'
        self.assertNotIn('<script>alert(156)', self.get('/brands/quartz').text)
        self.assertNotIn('<script>alert(156)', self.get('/brands?q=%3Cscript%3Ealert(156)').text)
        self.a.is_published = False
        self.get(path + 'logo', 404)

    def test_265_269_native(self):
        self.q.is_published = False
        for display in ('tax_included', 'tax_excluded'):
            self.site.show_line_subtotals_tax_selection = display
            native = self.titles('/shop?search=Quartz', [self.p.name])
            scoped = self.titles('/brands/quartz', [self.p.name])
            price = "//*[contains(@class,'oe_product_cart')]//*[contains(@class,'oe_currency_value')]/.."
            self.assertEqual(*[doc.xpath(price)[0].text_content() for doc in (native, scoped)])
