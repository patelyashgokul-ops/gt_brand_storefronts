from odoo import api, fields, models, _
from odoo.exceptions import ValidationError

from ..models.storefront_brand import require_manager


class BrandAssignment(models.TransientModel):
    _name = 'gt.storefront.brand.assignment.wizard'
    _description = 'Assign Product Brand'

    product_ids = fields.Many2many('product.template', required=True, string='Selected Products')
    brand_id = fields.Many2one('gt.storefront.brand', required=True)
    selected_count = fields.Integer(compute='_counts')
    assigned_count = fields.Integer(compute='_counts', string='Already Branded')
    change_count = fields.Integer(compute='_counts', string='Will Change')
    confirm_replace = fields.Boolean(string='Replace existing brands')

    @api.model
    def default_get(self, names):
        vals = super().default_get(names)
        if 'product_ids' in names and self.env.context.get('active_ids'):
            if self.env.context.get('active_model') != 'product.template':
                raise ValidationError(_("Select product templates."))
            products = self.env['product.template'].browse(self.env.context['active_ids'])
            self._validate_selection(products)
            vals['product_ids'] = [fields.Command.set(products.ids)]
        return vals

    @api.model
    def _validate_selection(self, products):
        require_manager(self.env)
        if not products or products.exists() != products:
            raise ValidationError(_("Select existing products."))
        products.check_access('write')

    @api.depends('product_ids.gt_storefront_brand_id', 'brand_id')
    def _counts(self):
        for wizard in self.with_context(active_test=False):
            products = wizard.product_ids
            wizard.selected_count = len(products)
            wizard.assigned_count = len(products.filtered('gt_storefront_brand_id'))
            wizard.change_count = len(products.filtered(
                lambda p: p.gt_storefront_brand_id != wizard.brand_id)) if wizard.brand_id else 0

    def action_assign(self):
        self.ensure_one()
        self.check_access('write')
        # Read the full selection even if a product has since disappeared behind a record rule.
        products = self.env['product.template'].browse(self.sudo().with_context(active_test=False).product_ids.ids)
        self._validate_selection(products)
        products.lock_for_update()
        products._validate_brand(self.brand_id)
        changed = products.filtered(lambda p: p.gt_storefront_brand_id != self.brand_id)
        if not self.confirm_replace and changed.filtered('gt_storefront_brand_id'):
            raise ValidationError(_("Confirm replacement of existing brands."))
        if changed:
            changed.write({'gt_storefront_brand_id': self.brand_id.id})
        self.invalidate_recordset(['selected_count', 'assigned_count', 'change_count'])
        return {'type': 'ir.actions.act_window_close'}
