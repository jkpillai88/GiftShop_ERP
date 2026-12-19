from odoo import api, fields, models


class SaleOrder(models.Model):
    _inherit = 'sale.order'

    giftshop_commission_amount = fields.Monetary(
        string='Commission',
        currency_field='currency_id',
        groups='sales_team.group_sale_manager',
        help='Internal commission. This amount is not printed for the customer.',
    )

    @api.depends(
        'order_line',
        'order_line.discount',
        'order_line.giftshop_discount_fixed',
        'order_line.price_unit',
        'order_line.product_uom_qty',
    )
    def _compute_extra_total_fields(self):
        return super()._compute_extra_total_fields()
