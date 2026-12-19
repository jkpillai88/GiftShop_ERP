from odoo import api, fields, models
from odoo.exceptions import ValidationError

from .discount import giftshop_effective_discount


class PosOrderLine(models.Model):
    _inherit = 'pos.order.line'

    giftshop_discount_fixed = fields.Float(
        string='Disc. Amount',
        default=0.0,
        help='Share of the order discount taken off this line after the percentage discount.',
    )

    @api.model
    def _load_pos_data_fields(self, config):
        fields_list = super()._load_pos_data_fields(config)
        fields_list.append('giftshop_discount_fixed')
        return fields_list

    @api.constrains('giftshop_discount_fixed', 'price_unit', 'qty', 'discount')
    def _check_giftshop_discount_fixed(self):
        for line in self:
            if line.giftshop_discount_fixed < 0.0:
                raise ValidationError(line.env._('The fixed discount cannot be negative.'))
            quantity = abs(line.qty)
            if not line.giftshop_discount_fixed or not quantity:
                continue
            line_amount = line.price_unit * quantity * (1.0 - (line.discount or 0.0) / 100.0)
            if line.currency_id.compare_amounts(line.giftshop_discount_fixed, line_amount) > 0:
                raise ValidationError(line.env._(
                    'The fixed discount on "%(product)s" cannot be more than the line amount.',
                    product=line.full_product_name or line.product_id.display_name,
                ))

    def _giftshop_effective_discount(self, quantity=None):
        self.ensure_one()
        return giftshop_effective_discount(
            self.price_unit,
            abs(quantity if quantity is not None else self.qty),
            self.discount,
            self.giftshop_discount_fixed,
        )

    @api.onchange('price_unit', 'tax_ids', 'qty', 'discount', 'product_id', 'giftshop_discount_fixed')
    def _onchange_amount_line_all(self):
        return super()._onchange_amount_line_all()

    def _compute_amount_line_all(self, qty=None):
        self.ensure_one()
        if not self.giftshop_discount_fixed:
            return super()._compute_amount_line_all(qty=qty)
        fpos = self.order_id.fiscal_position_id
        tax_ids_after_fiscal_position = fpos.map_tax(self.tax_ids)
        line_qty = qty or self.qty
        discount = self._giftshop_effective_discount(line_qty)
        price = self.price_unit * (1 - discount / 100.0)
        line_qty = -abs(line_qty) if self.order_id.is_refund_or_negative() else line_qty
        taxes = tax_ids_after_fiscal_position.compute_all(
            price,
            self.order_id.currency_id,
            line_qty,
            product=self.product_id,
            partner=self.order_id.partner_id,
        )
        return {
            'price_subtotal_incl': abs(taxes['total_included']),
            'price_subtotal': abs(taxes['total_excluded']),
        }

    @api.onchange('qty', 'discount', 'price_unit', 'tax_ids', 'giftshop_discount_fixed')
    def _onchange_qty(self):
        super()._onchange_qty()
        if self.product_id and self.giftshop_discount_fixed:
            amounts = self._compute_amount_line_all()
            self.price_subtotal = amounts['price_subtotal']
            self.price_subtotal_incl = amounts['price_subtotal_incl']

    def _prepare_base_lines_for_taxes_computation(self):
        base_lines = super()._prepare_base_lines_for_taxes_computation()
        for base_line in base_lines:
            line = base_line['record']
            if line.giftshop_discount_fixed:
                base_line['discount'] = line._giftshop_effective_discount(base_line['quantity'])
        return base_lines

    def _has_discount(self):
        return super()._has_discount() or bool(self.giftshop_discount_fixed)

    def _prepare_refund_data(self, refund_order):
        values = super()._prepare_refund_data(refund_order)
        values['giftshop_discount_fixed'] = self.giftshop_discount_fixed
        return values

    def _giftshop_recompute_amounts(self):
        for line in self:
            amounts = line._compute_amount_line_all()
            line.with_context(giftshop_skip_discount_allocation=True).write({
                'price_subtotal': amounts['price_subtotal'],
                'price_subtotal_incl': amounts['price_subtotal_incl'],
            })

    def _giftshop_reallocate_order_discount(self):
        orders = self.mapped('order_id').filtered(
            lambda order: order.giftshop_discount_amount and not order.is_refund
        )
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
        watched = {'price_unit', 'qty', 'discount', 'product_id'}
        if not self.env.context.get('giftshop_skip_discount_allocation') and watched.intersection(vals):
            self._giftshop_reallocate_order_discount()
        return result

    def unlink(self):
        orders = self.mapped('order_id')
        result = super().unlink()
        if not self.env.context.get('giftshop_skip_discount_allocation'):
            orders.filtered(lambda order: order.giftshop_discount_amount and not order.is_refund)._giftshop_allocate_discount()
        return result
