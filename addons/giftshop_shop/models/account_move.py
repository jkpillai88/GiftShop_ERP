from odoo import models

from .discount import giftshop_effective_discount


class AccountMove(models.Model):
    _inherit = 'account.move'

    def _prepare_product_base_line_for_taxes_computation(self, product_line):
        base_line = super()._prepare_product_base_line_for_taxes_computation(product_line)
        if not product_line.giftshop_discount_fixed:
            return base_line
        base_line['discount'] = giftshop_effective_discount(
            base_line['price_unit'],
            base_line['quantity'],
            base_line['discount'],
            product_line.giftshop_discount_fixed,
        )
        return base_line
