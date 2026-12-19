from odoo import api, fields, models
from odoo.exceptions import ValidationError

from .discount import giftshop_effective_discount


class SaleOrderLine(models.Model):
    _inherit = 'sale.order.line'

    giftshop_discount_fixed = fields.Monetary(
        string='Disc. Amount',
        currency_field='currency_id',
        default=0.0,
        help='Share of the order discount, or a fixed amount taken off this line after the percentage discount.',
    )

    @api.constrains('giftshop_discount_fixed', 'price_unit', 'product_uom_qty', 'discount')
    def _check_giftshop_discount_fixed(self):
        for line in self:
            if line.giftshop_discount_fixed < 0.0:
                raise ValidationError(self.env._('The fixed discount cannot be negative.'))
            if not line.giftshop_discount_fixed or not line.product_uom_qty:
                continue
            line_amount = line.price_unit * line.product_uom_qty * (1.0 - (line.discount or 0.0) / 100.0)
            if line.currency_id.compare_amounts(line.giftshop_discount_fixed, line_amount) > 0:
                raise ValidationError(self.env._(
                    'The fixed discount on "%(product)s" cannot be more than the line amount.',
                    product=line.product_id.display_name or line.name,
                ))

    @api.depends('product_uom_qty', 'discount', 'giftshop_discount_fixed', 'price_unit', 'tax_ids', 'document_tax_mode')
    def _compute_amount(self):
        return super()._compute_amount()

    def _prepare_base_line_for_taxes_computation(self, **kwargs):
        base_line = super()._prepare_base_line_for_taxes_computation(**kwargs)
        # A caller that passes discount is asking for a special baseline,
        # such as the undiscounted total. Leave that baseline unchanged.
        if 'discount' in kwargs or not self.giftshop_discount_fixed:
            return base_line
        base_line['discount'] = giftshop_effective_discount(
            base_line['price_unit'],
            base_line['quantity'],
            base_line['discount'],
            self.giftshop_discount_fixed,
        )
        return base_line

    def _get_discounted_price(self):
        price = super()._get_discounted_price()
        if self.giftshop_discount_fixed and self.product_uom_qty:
            price -= self.giftshop_discount_fixed / self.product_uom_qty
        return price

    def _prepare_invoice_line(self, **optional_values):
        values = super()._prepare_invoice_line(**optional_values)
        if self.display_type or self.is_downpayment or not self.product_uom_qty:
            values['giftshop_discount_fixed'] = 0.0
            return values
        values['giftshop_discount_fixed'] = self.giftshop_discount_fixed * (
            self.qty_to_invoice / self.product_uom_qty
        )
        return values

    @api.depends(
        'state',
        'product_id',
        'untaxed_amount_invoiced',
        'qty_delivered',
        'product_uom_qty',
        'price_unit',
        'discount',
        'giftshop_discount_fixed',
    )
    def _compute_untaxed_amount_to_invoice(self):
        super()._compute_untaxed_amount_to_invoice()
        for line in self:
            if line.state != 'sale' or not line.giftshop_discount_fixed or not line.product_uom_qty:
                continue
            quantity = line.qty_delivered if line.invoice_policy == 'delivery' else line.product_uom_qty
            fixed_amount = line.giftshop_discount_fixed * (quantity / line.product_uom_qty)
            line.untaxed_amount_to_invoice -= fixed_amount

    def _giftshop_reallocate_order_discount(self):
        orders = self.mapped('order_id').filtered('giftshop_discount_amount')
        if orders:
            orders._giftshop_allocate_discount()

    @api.model_create_multi
    def create(self, vals_list):
        lines = super().create(vals_list)
        if not self.env.context.get('giftshop_skip_discount_allocation'):
            lines._giftshop_reallocate_order_discount()
        return lines

    def write(self, vals):
        result = super().write(vals)
        watched = {'price_unit', 'product_uom_qty', 'discount', 'product_id', 'display_type'}
        if not self.env.context.get('giftshop_skip_discount_allocation') and watched.intersection(vals):
            self._giftshop_reallocate_order_discount()
        return result

    def unlink(self):
        orders = self.mapped('order_id')
        result = super().unlink()
        if not self.env.context.get('giftshop_skip_discount_allocation'):
            orders.filtered('giftshop_discount_amount')._giftshop_allocate_discount()
        return result
