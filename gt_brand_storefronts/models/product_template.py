from odoo import api, fields, models, _
from odoo.exceptions import ValidationError

from .storefront_brand import guard_reference, require_manager


class ProductTemplate(models.Model):
    _inherit = 'product.template'

    gt_storefront_brand_id = fields.Many2one(
        'gt.storefront.brand', string='Brand', groups='gt_brand_storefronts.group_user',
        index='btree_not_null', ondelete='restrict', copy=False)

    def _validate_brand(self, brand, new=True):
        if brand:
            if new:
                brand.check_access('read')
            if new and not brand.active:
                raise ValidationError(_("Choose an active brand."))
            if brand.company_id and any(p.company_id != brand.company_id for p in self):
                raise ValidationError(_("The brand must be shared or match the product company."))

    @api.model_create_multi
    def create(self, vals_list):
        if any(v.get('gt_storefront_brand_id') for v in vals_list):
            require_manager(self.env)
        products = super().create(vals_list)
        # Defaults can also supply a brand. Validate the complete batch once under
        # the caller's permissions before checking each ownership pair.
        brands = products.sudo().gt_storefront_brand_id.with_env(self.env)
        if brands:
            require_manager(self.env)
            brands.check_access('read')
            guard_reference(brands)
            if any(not brand.active for brand in brands):
                raise ValidationError(_("Choose an active brand."))
            for product in products:
                product._validate_brand(product.gt_storefront_brand_id, new=False)
        return products

    def write(self, vals):
        key = 'gt_storefront_brand_id'
        if key in vals:
            require_manager(self.env)
            self.check_access('write')
            target = self.env['gt.storefront.brand'].browse(vals[key])
            if target:
                target.check_access('read')
                guard_reference(target)
                if not target.active and any(p[key] != target for p in self):
                    raise ValidationError(_("Choose an active brand."))
        result = super().write(vals)
        if key in vals or 'company_id' in vals:
            # Company edits by ordinary product managers must also respect hidden brands.
            # Fetch only ownership fields in the elevated environment.
            protected = self.sudo()
            if protected.gt_storefront_brand_id:
                for product in protected:
                    product._validate_brand(product[key], new=False)
            if vals.get('company_id') and self.env['gt.storefront.page'].sudo().with_context(active_test=False).search_count(
                    [('curated_product_ids', 'in', self.ids), ('company_id', '!=', vals['company_id'])], limit=1):
                raise ValidationError(_("A vendor collection requires this product in another company."))
        return result
