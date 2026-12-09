from odoo import api, models


class ProductProduct(models.Model):
    _inherit = 'product.product'

    def _giftshop_assign_barcode_if_empty(self):
        """Fill an empty barcode from the category prefix.

        Odoo saves a new product as soon as its name is entered. The category
        is often chosen after that first save, so generation also runs on later
        saves while the barcode is still empty.
        """
        for product in self:
            if product.barcode:
                continue
            category = product.categ_id or product.product_tmpl_id.categ_id
            if not category:
                continue
            barcode = category._giftshop_allocate_barcode()
            if barcode:
                product.with_context(giftshop_skip_barcode=True).write({'barcode': barcode})

    @api.model_create_multi
    def create(self, vals_list):
        products = super().create(vals_list)
        if not self.env.context.get('giftshop_skip_barcode'):
            products._giftshop_assign_barcode_if_empty()
        return products
