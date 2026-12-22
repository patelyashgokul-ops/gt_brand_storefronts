from urllib.parse import urlencode

from werkzeug.exceptions import NotFound

from odoo.fields import Domain
from odoo.tools import SQL


class Catalog:
    """Per-request policy. Elevated records never enter the render context."""

    def __init__(self, env, site=None):
        self.env = env
        self.site = site or env.website
        self.products = env['product.template']
        self.pages = env['gt.storefront.page'].sudo().with_context(prefetch_fields=False)
        self.company = self.site.company_id.id
        self.visible = Domain.AND([
            self.site.sale_product_domain(),
            [('active', '=', True), ('sale_ok', '=', True), ('is_published', '=', True),
             ('company_id', 'in', [False, self.company]),
             ('service_tracking', 'in', self.products._get_saleable_tracking_types())],
            Domain.OR([Domain('public_categ_ids', '=', False),
                       Domain('public_categ_ids.not_in_shop', '=', False)]),
        ])

    def scope(self, kind, preview=False):
        if kind not in ('brand', 'vendor') or not self.site.has_ecommerce_access():
            raise NotFound()
        owner = [('brand_id.active', '=', True), ('brand_id.company_id', 'in', [False, self.company])] if kind == 'brand' else [
            ('vendor_id', '!=', False), ('vendor_id.company_id', 'in', [False, self.company])]
        return [('website_id', '=', self.site.id), ('company_id', '=', self.company),
                ('page_type', '=', kind), ('active', '=', True)] + owner + (
                    [] if preview else [('is_published', '=', True), ('public_display_name', '!=', False)])

    def resolve(self, kind, raw):
        if not isinstance(raw, str) or len(raw) > 2048:
            raise NotFound()
        parts = raw.split(',')
        if len(parts) > 12 or any(not s or len(s) > 160 or self.env['ir.http']._slugify_one(s) != s for s in parts):
            raise NotFound()
        pages = self.pages.search(self.scope(kind) + [('slug', 'in', parts)])
        if len(pages) != len(set(parts)):
            raise NotFound()
        return pages

    @staticmethod
    def card(page):
        return dict(title=page.public_display_name, summary=page.short_description,
                    url=page._path(),
                    featured=page.featured, logo=bool(page.logo or page.brand_id.logo))

    def membership(self, pages):
        if pages[0].page_type == 'brand':
            query = self.products.sudo()._search([('gt_storefront_brand_id', 'in', pages.brand_id.ids)])
        else:
            field = pages._fields['curated_product_ids']
            pages.flush_recordset(['curated_product_ids'])
            query = SQL('SELECT %s FROM %s WHERE %s = %s', SQL.identifier(field.column2),
                        SQL.identifier(field.relation), SQL.identifier(field.column1), pages.id)
        return self.visible & Domain('id', 'in', query)

    def destination(self, campaign, domain):
        if campaign.cta_type == 'product' and campaign.target_product_id:
            product = self.products.search(domain & Domain('id', '=', campaign.target_product_id.id), limit=1)
            return product.website_url if product else False
        if campaign.cta_type == 'category' and campaign.target_category_id:
            category = self.env['product.public.category'].search(Domain.AND([
                self.site.website_domain(), [('id', '=', campaign.target_category_id.id), ('not_in_shop', '=', False)]]))
            if category and any(row[0] == category.website_url for row in self.navigation(domain)):
                page = campaign.storefront_id
                return category.website_url + '?' + urlencode({'gt_store': page.page_type + ':' + page.slug})
        return False

    def counts(self, pages, kind):
        if not pages:
            return {}
        visible = self.products._search(self.visible)
        if kind == 'brand':
            grouped = self.products.sudo()._read_group(
                [('id', 'in', visible), ('gt_storefront_brand_id', 'in', pages.brand_id.ids)],
                ['gt_storefront_brand_id'], ['__count'])
            counts = {brand.id: count for brand, count in grouped}
            return {p.id: counts.get(p.brand_id.id, 0) for p in pages}
        field = pages._fields['curated_product_ids']
        pages.flush_recordset(['curated_product_ids'])
        return dict(self.env.execute_query(SQL(
            'SELECT %s, count(*) FROM %s WHERE %s IN %s AND %s IN %s GROUP BY 1',
            SQL.identifier(field.column1), SQL.identifier(field.relation), SQL.identifier(field.column1),
            tuple(pages.ids), SQL.identifier(field.column2), visible.subselect())))

    def navigation(self, domain):
        # Count each product once per ancestor even across overlapping assignments.
        categories = self.env['product.public.category']
        allowed = Domain.AND([self.site.website_domain(), [('not_in_shop', '=', False)]])
        query = categories._search(allowed)
        field = self.products._fields['public_categ_ids']
        counts = dict(self.env.execute_query(SQL("""
            SELECT ancestor, count(DISTINCT rel.%s)
              FROM %s rel JOIN %s c ON c.id = rel.%s
              CROSS JOIN LATERAL unnest(string_to_array(left(c.parent_path,-1), '/')) a(ancestor)
             WHERE rel.%s IN %s GROUP BY ancestor
        """, SQL.identifier(field.column1), SQL.identifier(field.relation),
            query.subselect(query.table.id, query.table.parent_path), SQL.identifier(field.column2),
            SQL.identifier(field.column1), self.products._search(domain).subselect())))
        cats = categories.search(allowed & Domain('id', 'in', list(map(int, counts))))
        return [(c.website_url, ' / '.join(c.parents_and_self.mapped('name')), counts[str(c.id)])
                for c in cats if c.parents_and_self <= cats]
