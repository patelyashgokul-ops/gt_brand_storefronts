from odoo import api, fields, models, _
from odoo.exceptions import ValidationError

from .storefront_brand import require_manager


class StorefrontPage(models.Model):
    _name = 'gt.storefront.page'
    _description = 'Storefront Page'
    _order = 'sequence, name, id'

    name = fields.Char(required=True, string="Internal Name")
    active = fields.Boolean(default=True)
    sequence = fields.Integer(default=10)
    page_type = fields.Selection([('brand', 'Brand Storefront'), ('vendor', 'Vendor Collection')],
                                 required=True, default='brand')
    website_id = fields.Many2one('website', required=True, ondelete='restrict', index=True)
    company_id = fields.Many2one(related='website_id.company_id', store=True, index=True)
    brand_id = fields.Many2one('gt.storefront.brand', ondelete='restrict', index=True)
    vendor_id = fields.Many2one('res.partner', string='Internal Vendor', ondelete='restrict', index=True)
    public_display_name = fields.Char(translate=True, string='Public Title')
    slug = fields.Char(required=True, copy=False)
    logo = fields.Image(max_width=512, max_height=512)
    cover_image = fields.Image(max_width=1920, max_height=1080)
    short_description = fields.Text(translate=True)
    description = fields.Html(translate=True)
    curated_product_ids = fields.Many2many('product.template', string='Curated Products')
    featured = fields.Boolean()
    is_published = fields.Boolean(copy=False, string='Published')
    identity_locked = fields.Boolean(readonly=True, copy=False)
    seo_title = fields.Char(translate=True, string='SEO Title')
    seo_description = fields.Text(translate=True, string='SEO Description')

    _brand_site = models.Constraint('UNIQUE(brand_id, website_id)', 'This brand already has a storefront here.')
    _url = models.Constraint('UNIQUE(website_id, page_type, slug)', 'This URL is already reserved.')

    @api.onchange('page_type')
    def _onchange_page_type(self):
        if self.page_type == 'brand':
            self.vendor_id = False
            self.curated_product_ids = False
        else:
            self.brand_id = False

    def _normalize(self, vals):
        if 'company_id' in vals or 'identity_locked' in vals:
            raise ValidationError(_("Company and publication history are managed automatically."))
        if 'slug' in vals:
            vals['slug'] = self.env['ir.http']._slugify_one(vals['slug'] or '')
            if not vals['slug']:
                raise ValidationError(_("Enter a slug containing letters or digits."))

    @api.model_create_multi
    def create(self, vals_list):
        require_manager(self.env)
        defaults = self.default_get(['slug', 'is_published'])
        for vals in vals_list:
            vals.setdefault('slug', defaults.get('slug'))
            self._normalize(vals)
            vals['identity_locked'] = bool(vals.get('is_published', defaults.get('is_published')))
        pages = super().create(vals_list)
        pages._validate_configuration()
        return pages

    def write(self, vals):
        require_manager(self.env)
        self.check_access('write')
        self._normalize(vals)
        keys = {'website_id', 'page_type', 'slug', 'brand_id', 'vendor_id'} & vals.keys()
        for page in self:
            if page.identity_locked and any(
                (page[k].id if k.endswith('_id') else page[k]) != vals[k] for k in keys
            ):
                raise ValidationError(_("Published identities are permanent. Archive and create another page."))
        if vals.get('is_published'):
            vals['identity_locked'] = True
        result = super().write(vals)
        self._validate_configuration()
        return result

    def _validate_configuration(self):
        # Read all links before applying access checks, including archived or rule-hidden products.
        pages = self.sudo().with_context(active_test=False)
        for related in (pages.curated_product_ids, pages.vendor_id, pages.brand_id, pages.website_id):
            if related:
                related.with_env(self.env).check_access('read')
        for page in pages:
            company = page.website_id.company_id
            if not self.env.su and company not in self.env.companies:
                raise ValidationError(_("Select a website in an enabled company."))
            if page.page_type == 'brand':
                if not page.brand_id or page.vendor_id or page.curated_product_ids:
                    raise ValidationError(_("A brand storefront requires only a brand."))
            elif not page.vendor_id or page.brand_id:
                raise ValidationError(_("A collection requires a vendor and no brand."))
            for records in (page.brand_id, page.vendor_id, page.curated_product_ids):
                if records and records.company_id - company:
                    raise ValidationError(_("Every reference must be shared or owned by the website company."))
            if page.is_published and (not page.active or not (page.public_display_name or '').strip()
                                      or (page.brand_id and not page.brand_id.active)):
                raise ValidationError(_("Publication requires an active page, public title and active brand if applicable."))


class Website(models.Model):
    _inherit = 'website'

    def write(self, vals):
        if 'company_id' in vals:
            changed = self.filtered(lambda site: site.company_id.id != vals['company_id'])
            if changed and self.env['gt.storefront.page'].sudo().with_context(active_test=False).search_count(
                    [('website_id', 'in', changed.ids)], limit=1):
                raise ValidationError(_("Remove storefront dependencies before transferring a website."))
        return super().write(vals)


class Partner(models.Model):
    _inherit = 'res.partner'

    def write(self, vals):
        if vals.get('company_id') and self.env['gt.storefront.page'].sudo().with_context(active_test=False).search_count(
                [('vendor_id', 'in', self.ids), ('company_id', '!=', vals['company_id'])], limit=1):
            raise ValidationError(_("The vendor belongs to a collection in another company."))
        return super().write(vals)
