from odoo import api, models


class ProductTemplate(models.Model):
    _inherit = 'product.template'

    @api.model_create_multi
    def create(self, vals_list):
        templates = super().create(vals_list)
        if not self.env.context.get('giftshop_skip_barcode'):
            templates.product_variant_ids._giftshop_assign_barcode_if_empty()
        return templates

    def write(self, vals):
        result = super().write(vals)
        if self.env.context.get('giftshop_skip_barcode'):
            return result
        if vals.get('barcode'):
            return result
        self.product_variant_ids._giftshop_assign_barcode_if_empty()
        return result
