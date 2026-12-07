from odoo import api, models


class ProductProduct(models.Model):
    _inherit = 'product.product'

    @api.model_create_multi
    def create(self, vals_list):
        categories = self.env['product.category']
        templates = self.env['product.template']
        for vals in vals_list:
            if vals.get('barcode'):
                continue
            category = categories.browse(vals['categ_id']) if vals.get('categ_id') else categories
            if not category and vals.get('product_tmpl_id'):
                category = templates.browse(vals['product_tmpl_id']).categ_id
            if not category:
                continue
            barcode = category._giftshop_allocate_barcode()
            if barcode:
                vals['barcode'] = barcode
        return super().create(vals_list)
