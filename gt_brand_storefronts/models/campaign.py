from odoo import _, api, fields, models
from odoo.exceptions import ValidationError
from odoo.fields import Domain

from .storefront_brand import guard_reference, require_manager


class Campaign(models.Model):
    _name = 'gt.storefront.campaign'
    _description = 'Storefront Campaign'
    _order = 'priority desc, start_datetime desc, id desc'

    name = fields.Char(required=True)
    active = fields.Boolean(default=True)
    storefront_id = fields.Many2one('gt.storefront.page', required=True, ondelete='restrict', index=True)
    website_id = fields.Many2one(related='storefront_id.website_id')
    company_id = fields.Many2one(related='storefront_id.company_id')
    headline = fields.Char(translate=True)
    subtitle = fields.Char(translate=True)
    banner_image = fields.Image(max_width=1920, max_height=1080)
    description = fields.Text(translate=True)
    cta_label = fields.Char(translate=True)
    cta_type = fields.Selection([('list', 'Storefront products'), ('category', 'Category'),
                                 ('product', 'Product')], required=True, default='list')
    target_category_id = fields.Many2one('product.public.category', ondelete='set null')
    target_product_id = fields.Many2one('product.template', ondelete='set null')
    start_datetime = fields.Datetime(required=True, index=True)
    end_datetime = fields.Datetime(required=True, index=True, help="Exclusive end in your timezone.")
    priority = fields.Integer(default=10, help="Higher wins, followed by latest start and newest ID.")
    is_enabled = fields.Boolean(copy=False)
    effective_status = fields.Selection([
        ('disabled', 'Disabled'), ('scheduled', 'Scheduled'), ('running', 'Running'),
        ('expired', 'Expired'), ('archived', 'Archived')],
        compute='_status', search='_search_status')
    overlaps = fields.Boolean(compute='_overlaps')

    @api.depends('active', 'is_enabled', 'start_datetime', 'end_datetime')
    def _status(self):
        now = fields.Datetime.now()
        for c in self:
            if not c.active:
                status = 'archived'
            elif not c.is_enabled or not c.start_datetime or not c.end_datetime:
                status = 'disabled'
            elif now < c.start_datetime:
                status = 'scheduled'
            else:
                status = 'running' if now < c.end_datetime else 'expired'
            c.effective_status = status

    @api.model
    def _search_status(self, operator, value):
        if operator != 'in':
            return NotImplemented
        now = fields.Datetime.now()
        active = Domain('active', '=', True)
        enabled = active & Domain('is_enabled', '=', True)
        started = Domain('start_datetime', '<=', now)
        ended = Domain('end_datetime', '<=', now)
        states = dict(archived=~active, disabled=active & Domain('is_enabled', '=', False),
                      scheduled=enabled & ~started, expired=enabled & ended,
                      running=enabled & started & ~ended)
        return Domain.OR(states[key] for key in value if key in states)

    @api.model
    def _winner(self, page):
        return self.search([('storefront_id', '=', page.id), ('effective_status', '=', 'running')], limit=1)

    @api.depends('storefront_id', 'start_datetime', 'end_datetime')
    def _overlaps(self):
        for c in self:
            c.overlaps = bool(c.storefront_id and c.start_datetime and c.end_datetime and self.search_count([
                ('id', '!=', c._origin.id or 0), ('storefront_id', '=', c.storefront_id.id),
                ('active', '=', True), ('start_datetime', '<', c.end_datetime),
                ('end_datetime', '>', c.start_datetime)], limit=1))

    @api.onchange('cta_type')
    def _clear_targets(self):
        self.target_category_id = self.target_product_id = False

    def _check_values(self, vals):
        require_manager(self.env)
        if {'company_id', 'website_id'} & vals.keys():
            raise ValidationError(_("Ownership follows the storefront."))
        if any(k in vals and not vals[k] for k in ('storefront_id', 'start_datetime', 'end_datetime')):
            raise ValidationError(_("Choose a storefront and both schedule dates."))

    @api.model_create_multi
    def create(self, vals_list):
        defaults = self.default_get(['storefront_id', 'start_datetime', 'end_datetime'])
        for vals in vals_list:
            for k in ('storefront_id', 'start_datetime', 'end_datetime'):
                vals.setdefault(k, defaults.get(k))
            self._check_values(vals)
        records = super().create(vals_list)
        records._validate(True)
        guard_reference(records.storefront_id)
        return records

    def write(self, vals):
        self._check_values(vals)
        result = super().write(vals)
        self._validate(bool({'cta_type', 'target_category_id', 'target_product_id', 'storefront_id'} & vals.keys())
                       or vals.get('is_enabled'))
        if vals.get('storefront_id'):
            guard_reference(self.storefront_id)
        return result

    def _validate(self, check_target):
        self.storefront_id.check_access('write')
        self.website_id.check_access('read')
        for c in self:
            if c.end_datetime <= c.start_datetime:
                raise ValidationError(_("End must be after start."))
            if not check_target:
                continue
            target = c.target_product_id or c.target_category_id
            if bool(c.target_product_id) != (c.cta_type == 'product') or bool(c.target_category_id) != (c.cta_type == 'category'):
                raise ValidationError(_("Choose only the target matching the action."))
            if target:
                target.check_access('read')
                catalog = c.storefront_id._public_catalog()
                if not catalog.destination(c, catalog.membership(c.storefront_id)):
                    raise ValidationError(_("Choose a publicly eligible destination in this storefront."))

    def action_preview(self):
        self.ensure_one()
        self.check_access('read')
        return self.storefront_id._open(self.id)

