from contextvars import ContextVar
from math import isfinite

from werkzeug.exceptions import NotFound

from odoo.addons.website_sale.controllers.main import WebsiteSale
from odoo.fields import Domain
from odoo.http import request, route

from .catalog import Catalog


# Native facet hooks have no post argument. Keep the scope local to this call.
_scope = ContextVar('gt_store_scope', default=None)


class Storefront(WebsiteSale):
    @route(['/<any(brands,vendors):section>', '/<any(brands,vendors):section>/page/<int:page>'],
           type='http', auth='public', website=True, methods=['GET'], sitemap=False)
    def directory(self, section, page=1, q='', **kw):
        kind = section[:-1]
        catalog = Catalog(self.env)
        domain = catalog.scope(kind)
        if len(q) > 100 or not str(page).isascii() or not str(page).isdigit() or len(str(page)) > 6:
            raise NotFound()
        if q.strip():
            domain.append(('public_display_name', 'ilike', q.strip()))
        path = '/' + kind + 's'
        pager = catalog.site.pager(url=path, total=catalog.pages.search_count(domain),
                                   page=int(page), step=24, url_args={'q': q})
        pages = catalog.pages.search_fetch(domain, ['slug', 'page_type', 'public_display_name',
                                           'featured', 'short_description', 'brand_id', 'logo'],
                                     order='sequence, public_display_name, id',
                                     offset=pager['offset'], limit=24)
        counts = catalog.counts(pages, kind)
        cards = [dict(catalog.card(p), count=counts.get(p.id, 0)) for p in pages]
        return request.render('gt_brand_storefronts.directory', dict(
            cards=cards, path=path, q=q, pager=pager, vendor=kind == 'vendor'))

    @route('/<any(brands,vendors):section>/<string:slug>', type='http', auth='public',
           website=True, methods=['GET'], sitemap=False)
    def storefront(self, section, slug, **kw):
        if ',' in slug or 'gt_store' in kw or 'category' in kw:
            raise NotFound()
        return self.shop(gt_store=section[:-1] + ':' + slug, **kw)

    @route('/<any(brands,vendors):section>/<string:slug>/media/<any(logo,cover):slot>',
           type='http', auth='public', website=True, methods=['GET'], sitemap=False)
    def media(self, section, slug, slot, **kw):
        if kw or ',' in slug or request.httprequest.args:
            raise NotFound()
        page = Catalog(self.env).resolve(section[:-1], slug)
        image = page.cover_image if slot == 'cover' else page.logo or page.brand_id.logo
        if not image or image.mimetype not in ('image/jpeg', 'image/png', 'image/webp', 'image/gif'):
            raise NotFound()
        return request.make_response(image.content, headers=[
            ('Content-Type', image.mimetype), ('Cache-Control', 'private, no-store'),
            ('X-Content-Type-Options', 'nosniff')])

    @route()
    def shop(self, page=0, category=None, **post):
        catalog = Catalog(self.env)
        site = catalog.site
        for key in ('brands', 'gt_store', 'order', 'category'):
            if len(request.httprequest.args.getlist(key)) > 1:
                raise NotFound()
        for key in ('extra_domain', 'attribute_value_dict', 'conversion_rate', 'display_currency',
                    'website_id', 'company_id'):
            post.pop(key, None)
        if post.get('order') and post['order'] not in dict(site._get_product_sort_mapping()):
            raise NotFound()
        pages = None
        fixed = 'gt_store' in post
        if fixed:
            value = post['gt_store']
            if not isinstance(value, str) or ',' in value or ':' not in value or 'brands' in post:
                raise NotFound()
            pages = catalog.resolve(*value.split(':', 1))
        elif 'brands' in post:
            pages = catalog.resolve('brand', post['brands'])
            post['brands'] = ','.join(pages.mapped('slug'))
        if not pages:
            return super().shop(page=page, category=category, **post)

        if len(post) > 64 or any(len(k) > 256 or not isinstance(v, (str, int, float))
                                 or len(str(v)) > 2048 for k, v in post.items()):
            raise NotFound()
        if request.httprequest.path != '/shop/reload' and 'category' in request.httprequest.args:
            raise NotFound()
        if 'tags' in post and not site.is_view_active('website_sale.filter_products_tags'):
            post.pop('tags')
        if category:
            if isinstance(category, (str, int)) and (len(str(category)) > 9 or not str(category).isascii()
                                                    or not str(category).isdigit()):
                raise NotFound()
            category = self._validate_and_get_category(category)
            if not category or category.not_in_shop:
                raise NotFound()
        try:
            if not 0 <= int(page) <= 999999 or len(post.get('search', '')) > 256:
                raise NotFound()
            for key in ('min_price', 'max_price'):
                price = float(post.get(key, 0))
                if not isfinite(price) or not 0 <= price <= 1e15:
                    raise NotFound()
        except (TypeError, ValueError):
            raise NotFound() from None
        token = _scope.set((catalog, pages, fixed, catalog.membership(pages)))
        try:
            return super().shop(page=int(page), category=category, **post)
        finally:
            _scope.reset(token)

    def _get_search_options(self, *args, **kwargs):
        options = super()._get_search_options(*args, **kwargs)
        if scope := _scope.get():
            options['extra_domain'] = Domain.AND([options.get('extra_domain') or Domain.TRUE, scope[3]])
        return options

    def _get_shop_domain(self, *args, **kwargs):
        domain = super()._get_shop_domain(*args, **kwargs)
        return domain & _scope.get()[3] if _scope.get() else domain

    def _shop_get_query_url_kwargs(self, *args, **kwargs):
        params = super()._shop_get_query_url_kwargs(*args, **kwargs)
        return dict(params, **{k: kwargs[k] for k in ('brands', 'gt_store') if k in kwargs})

    def _get_additional_shop_values(self, _values, **kwargs):
        result = super()._get_additional_shop_values(_values, **kwargs)
        scope = _scope.get()
        catalog = scope[0] if scope else Catalog(self.env)
        keep = _values['keep']
        if scope:
            params = keep.args
            result.update(gt_nav=catalog.navigation(scope[3]), gt_action=keep.path,
                          gt_inputs=[(k, v) for k, v in params.items() if v and k != 'search'])
        if scope and scope[2]:
            page = scope[1]
            result.update(gt_page=dict(catalog.card(page), cover=bool(page.cover_image),
                                       body=page.description, vendor=page.page_type == 'vendor'))
        elif catalog.site.has_ecommerce_access():
            options = catalog.pages.search_fetch(catalog.scope('brand'), ['slug', 'public_display_name'],
                                                 order='sequence, public_display_name, id')
            selected = scope[1].mapped('slug') if scope else []
            result['gt_brands'] = [
                (p.public_display_name, p.slug in selected,
                 keep(brands=','.join(s for s in selected if s != p.slug) if p.slug in selected
                      else ','.join(selected + [p.slug])))
                for p in options if len(selected) < 12 or p.slug in selected]
        return result

    def _prepare_product_values(self, product, **kwargs):
        result = super()._prepare_product_values(product, **kwargs)
        catalog = Catalog(self.env)
        if catalog.site.has_ecommerce_access() and catalog.products.search_count(
                catalog.visible & Domain('id', '=', product.id)):
            brand = product.sudo().gt_storefront_brand_id
            if brand:
                page = catalog.pages.search(catalog.scope('brand') + [('brand_id', '=', brand.id)], limit=1)
                if page:
                    result['gt_brand'] = catalog.card(page)
        return result
