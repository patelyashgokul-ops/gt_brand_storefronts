from odoo import api, fields, models, _
from odoo.exceptions import AccessError, ValidationError
from odoo.tools import SQL


def guard_reference(records):
    """Serialize new references with ownership, identity and archive changes.

    Under repeatable read a lock alone can leave a concurrent parent writer
    with a snapshot missing the new child. Version the parent row without
    changing business fields or audit metadata. Only call after access checks.
    """
    if records:
        records.env.cr.execute(SQL(
            "UPDATE %s SET id = id WHERE id IN %s",
            SQL.identifier(records._table), tuple(records.ids)))


def require_manager(env):
    if not env.su and not env.user.has_group('gt_brand_storefronts.group_manager'):
        raise AccessError(env._("Storefront Manager rights are required."))


class StorefrontBrand(models.Model):
    _name = 'gt.storefront.brand'
    _description = 'Storefront Brand'
    _order = 'sequence, name, id'

    name = fields.Char(required=True, translate=True)
    code = fields.Char(required=True, copy=False)
    active = fields.Boolean(default=True)
    sequence = fields.Integer(default=10)
    company_id = fields.Many2one('res.company', default=lambda self: self.env.company, index=True, ondelete='restrict')
    logo = fields.Image(max_width=512, max_height=512)
    description = fields.Html(translate=True)
    product_ids = fields.One2many('product.template', 'gt_storefront_brand_id', readonly=True)
    product_count = fields.Integer(compute='_compute_count', help="Active product templates you can read.")

    _scope_code = models.UniqueIndex('(COALESCE(company_id, 0), code)', 'Brand code already exists in this scope.')

    @api.depends('product_ids.active')
    @api.depends_context('uid', 'company')
    def _compute_count(self):
        counts = dict(self.env['product.template']._read_group(
            [('gt_storefront_brand_id', 'in', self.ids), ('active', '=', True)],
            ['gt_storefront_brand_id'], ['__count']))
        for brand in self:
            brand.product_count = counts.get(brand, 0)

    def action_products(self):
        self.ensure_one()
        self.check_access('read')
        return dict(type='ir.actions.act_window', name=_('Products'), res_model='product.template',
                    view_mode='list,form', domain=[('active', '=', True), ('gt_storefront_brand_id', '=', self.id)])

    def _check_owner(self, company):
        if self.env.su:
            return
        if company and company not in self.env.companies:
            raise AccessError(_("Select an enabled company."))
        if not company and not self.env.user.has_group('gt_brand_storefronts.group_shared'):
            raise AccessError(_("Shared brands require Shared Data Administrator rights."))

    def _referenced(self):
        # Existence only, including hidden and archived dependencies.
        env = self.sudo().with_context(active_test=False).env
        return (env['product.template'].search_count([('gt_storefront_brand_id', 'in', self.ids)], limit=1)
                or env['gt.storefront.page'].search_count([('brand_id', 'in', self.ids)], limit=1))

    def _clean(self, vals):
        if 'code' in vals:
            vals['code'] = (vals['code'] or '').strip().upper()
        if any(key in vals and not (vals[key] or '').strip() for key in ('name', 'code')):
            raise ValidationError(_("Enter a brand name and code."))

    @api.model_create_multi
    def create(self, vals_list):
        for vals in vals_list:
            for key in ('code', 'name'):
                if key not in vals:
                    vals[key] = self.default_get([key]).get(key)
            self._clean(vals)
        brands = super().create(vals_list)
        for brand in brands:
            brand._check_owner(brand.company_id)
        return brands

    def write(self, vals):
        self.check_access('write')
        self._clean(vals)
        for brand in self:
            brand._check_owner(brand.company_id)
        if 'company_id' in vals:
            self._check_owner(self.env['res.company'].browse(vals['company_id']))
            changed = self.filtered(lambda b: b.company_id.id != vals['company_id'])
            if changed and changed._referenced():
                raise ValidationError(_("Remove brand references before changing ownership."))
        if 'active' in vals and not vals['active']:
            pages = self.env['gt.storefront.page'].sudo().search_count([
                ('brand_id', 'in', self.ids), ('is_published', '=', True)], limit=1)
            if pages:
                raise ValidationError(_("Unpublish this brand’s storefronts before archiving."))
        return super().write(vals)

    @api.ondelete(at_uninstall=False)
    def _protect_references(self):
        for brand in self:
            brand._check_owner(brand.company_id)
        if self._referenced():
            raise ValidationError(_("This brand is in use. Archive it instead."))
