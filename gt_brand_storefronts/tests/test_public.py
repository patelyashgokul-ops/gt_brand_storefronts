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
        response = self.url_open(path, timeout=90)
        self.assertEqual(response.status_code, status, path)
        return response

    def titles(self, path, expected):
        doc = html.fromstring(self.get(path).content)
        titles = [el.text_content().strip() for el in doc.xpath("//*[contains(@class,'o_wsale_products_item_title')]/a")]
        self.assertCountEqual(titles, expected, path)
        return doc

    def test_201_213_directory(self):
        self.a.brand_id.description = '<p>Quartz public story</p>'
        self.assertNotIn('Quartz public story', self.get('/brands/quartz').text)
        self.a.use_brand_description = True
        self.assertIn('Quartz public story', self.get('/brands/quartz').text)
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

    def offer(self, page=None, **kw):
        vals = dict(name='Internal offer', headline='Field <script>test()</script>', banner_image=self.a.logo,
                    storefront_id=(page or self.a).id, start_datetime='2001-01-01', end_datetime='2099-01-01',
                    is_enabled=True, cta_label='javascript:test()')
        return self.env['gt.storefront.campaign'].create(vals | kw)

    def test_327_336_382_395_campaign(self):
        campaign = self.offer(cta_type='category', target_category_id=self.cat.id)
        path = '/brands/quartz'
        media = path + '/media/campaign'
        doc = self.titles(path, [self.p.name, self.q.name])
        href = "//a[contains(.,'javascript:test()')]/@href"
        self.assertIn(self.cat.website_url, doc.xpath(href)[0])
        self.assertFalse(doc.xpath("//h1/script"))
        self.assertTrue(doc.xpath("//img[@src='%s']" % media))
        self.assertIn('no-store', self.get(media).headers['Cache-Control'])
        self.get(media + '?width=20', 404)
        self.a.action_unpublish()
        self.get(media, 404)
        self.a.action_publish()
        self.get('/brands/cosmos/media/campaign', 404)
        self.get('/brands/quartz/media/attachment', 404)
        binary = f'/web/content/gt.storefront.campaign/{campaign.id}/banner_image'
        self.assertIn(self.url_open(binary, timeout=90).status_code, (403, 404))
        for attachment in self.env['ir.attachment'].search([
                ('res_model', '=', campaign._name), ('res_id', '=', campaign.id),
                ('res_field', '=', 'banner_image')]):
            self.assertIn(self.url_open(f'/web/content/{attachment.id}', timeout=90).status_code, (403, 404))
        campaign.write(dict(cta_type='product', target_category_id=False, target_product_id=self.p.id))
        self.assertEqual(html.fromstring(self.get(path).content).xpath(href)[0], self.p.website_url)
        self.p.is_published = False
        self.assertNotIn('javascript:test()', self.get(path).text)
        campaign.is_enabled = False
        self.get(media, 404)
        campaign.write(dict(cta_type='list', target_product_id=False, is_enabled=True, start_datetime='2098-01-01'))
        self.get(media, 404)
        campaign.write(dict(start_datetime='2001-01-01', end_datetime='2002-01-01'))
        self.get(media, 404)
        self.offer(self.v, banner_image=False)
        self.titles('/vendors/editorial', [])
        self.p.is_published = True
        self.titles('/vendors/editorial?search=Quartz', [self.p.name])
        self.assertNotIn('gt_banner', self.get('/vendors/editorial').text)

    def test_337_352_386_388_preview(self):
        c = self.offer(start_datetime='2098-01-01')
        path = f'/storefront-preview/{self.a.id}/'
        selected = path + str(c.id)
        for url in (path+'0', selected, selected+'/media/campaign'):
            self.get(url, 404)
        for i, group in enumerate(('base.group_portal', 'gt_brand_storefronts.group_user',
                                   'gt_brand_storefronts.group_manager')):
            login = f'preview156{i}'
            new_test_user(self.env, login=login, password=login, groups=group)
            self.authenticate(login, login)
            if i < 2:
                self.get(selected, 404)
                self.get(path+'0', 404)
        self.get(path+'0')
        for page in (self.c, self.d):
            self.get(f'/storefront-preview/{page.id}/0', 404)
        self.a.is_published = False
        self.q.is_published = False
        self.titles(path+'0', [self.p.name])
        for vals in ({}, dict(is_enabled=False), dict(is_enabled=True, start_datetime='2000-01-01', end_datetime='2001-01-01')):
            if vals:
                c.write(vals)
            before = (c.start_datetime, c.end_datetime, c.is_enabled)
            r = self.get(selected)
            self.assertIn('Simulated campaign', r.text)
            self.assertIn('noindex', r.headers['X-Robots-Tag'])
            self.assertIn('no-store', r.headers['Cache-Control'])
            self.get(selected+'/media/campaign')
            self.assertEqual(before, (c.start_datetime, c.end_datetime, c.is_enabled))
            self.assertFalse(self.a.is_published)
            self.get('/brands/quartz/media/campaign', 404)
            self.get('/brands/quartz?preview=1', 404)

    def test_365_381_metadata(self):
        self.a.write(dict(seo_title='A <title>', seo_description='Read "this" & more', sequence=-100))
        self.b.website_indexed = False
        self.v2.is_published = False
        self.v2.action_archive()
        doc = html.fromstring(self.get('/brands/quartz').content)
        self.assertEqual(doc.xpath('//title/text()'), [self.a.seo_title])
        self.assertEqual(doc.xpath("//meta[@name='description']/@content"), [self.a.seo_description])
        self.assertEqual(doc.xpath("//meta[@property='og:title']/@content"), [self.a.seo_title])
        self.assertEqual(doc.xpath("//link[@rel='canonical']/@href"), [self.site.get_base_url()+'/brands/quartz'])
        other = html.fromstring(self.get('/brands/jasper').content)
        self.assertEqual(other.xpath('//title/text()'), ['Jasper'])
        self.assertTrue(other.xpath("//meta[@name='robots' and @content='noindex']"))
        self.assertEqual(html.fromstring(self.get('/brands').content).xpath("//a[contains(@class,'gt_feature')]/@href")[0], '/brands/quartz')
        from ..controllers.shop import sitemap_stores
        public = self.site.with_user(self.site.user_id).with_context(website_id=self.site.id)
        self.v.is_published = False
        self.assertNotIn('/vendors/editorial', {row['loc'] for row in sitemap_stores(public.env, None, None)})
        self.v.is_published = True
        locs = {row['loc'] for row in sitemap_stores(public.env, None, None)}
        self.assertTrue({'/brands', '/vendors', '/brands/quartz', '/vendors/editorial'} <= locs)
        self.assertFalse({'/brands/jasper', '/vendors/outdoor', '/brands/remote', '/brands/cosmos'} & locs)
        self.assertFalse(any('storefront-preview' in loc for loc in locs))


