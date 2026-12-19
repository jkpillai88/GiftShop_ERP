from odoo import api, fields, models
from odoo.exceptions import ValidationError

from .discount import giftshop_allocate_by_amount, giftshop_line_base


class SaleOrder(models.Model):
    _inherit = 'sale.order'

    giftshop_commission_amount = fields.Monetary(
        string='Commission',
        currency_field='currency_id',
        groups='sales_team.group_sale_manager',
        help='Internal commission. This amount is not printed for the customer.',
    )
    giftshop_discount_amount = fields.Monetary(
        string='Discount',
        currency_field='currency_id',
        help='Discount on the whole order. It is split across the products by price.',
    )

    @api.constrains('giftshop_discount_amount')
    def _check_giftshop_discount_amount(self):
        for order in self:
            if order.giftshop_discount_amount < 0.0:
                raise ValidationError(order.env._('The discount cannot be negative.'))
            bases = order._giftshop_discount_bases()
            if not order.giftshop_discount_amount or not bases:
                continue
            total = sum(bases.values())
            if order.currency_id.compare_amounts(order.giftshop_discount_amount, total) > 0:
                raise ValidationError(order.env._('The discount cannot be more than the order amount.'))

    @api.depends(
        'order_line',
        'order_line.discount',
        'order_line.giftshop_discount_fixed',
        'order_line.price_unit',
        'order_line.product_uom_qty',
    )
    def _compute_extra_total_fields(self):
        return super()._compute_extra_total_fields()

    @api.onchange('giftshop_discount_amount', 'order_line')
    def _onchange_giftshop_discount_amount(self):
        self._giftshop_sync_discount()

    def _giftshop_discount_bases(self):
        self.ensure_one()
        bases = {}
        for line in self.order_line:
            if line.display_type or line.is_downpayment:
                continue
            bases[line] = giftshop_line_base(line.price_unit, line.product_uom_qty, line.discount)
        return bases

    def _giftshop_sync_discount(self):
        for order in self:
            bases = order._giftshop_discount_bases()
            if order.giftshop_discount_amount:
                shares = giftshop_allocate_by_amount(
                    list(bases.items()),
                    order.giftshop_discount_amount,
                    order.currency_id,
                )
            else:
                shares = {line: 0.0 for line in bases}
                if not any(line.giftshop_discount_fixed for line in bases):
                    continue
                # Clearing the order discount clears the shares it created.
                # Manual line amounts stay when the order discount was never used.
                if not order._origin.giftshop_discount_amount:
                    continue
            for line, share in shares.items():
                if line.currency_id.compare_amounts(line.giftshop_discount_fixed, share) != 0:
                    line.giftshop_discount_fixed = share

    def _giftshop_allocate_discount(self):
        for order in self.filtered('giftshop_discount_amount'):
            shares = giftshop_allocate_by_amount(
                list(order._giftshop_discount_bases().items()),
                order.giftshop_discount_amount,
                order.currency_id,
            )
            for line, share in shares.items():
                if line.currency_id.compare_amounts(line.giftshop_discount_fixed, share) != 0:
                    line.with_context(giftshop_skip_discount_allocation=True).write({
                        'giftshop_discount_fixed': share,
                    })

    @api.model_create_multi
    def create(self, vals_list):
        orders = super().create(vals_list)
        orders.filtered('giftshop_discount_amount')._giftshop_allocate_discount()
        return orders

    def write(self, vals):
        previous_discount = {order.id: order.giftshop_discount_amount for order in self}
        result = super().write(vals)
        if self.env.context.get('giftshop_skip_discount_allocation'):
            return result
        if 'giftshop_discount_amount' in vals or 'order_line' in vals:
            for order in self:
                if order.giftshop_discount_amount:
                    order._giftshop_allocate_discount()
                elif previous_discount.get(order.id):
                    order.order_line.with_context(giftshop_skip_discount_allocation=True).write({
                        'giftshop_discount_fixed': 0.0,
                    })
        return result

    def _prepare_invoice(self):
        values = super()._prepare_invoice()
        values['giftshop_discount_amount'] = self.giftshop_discount_amount
        return values

    def _create_invoices(self, final=False, grouped=False):
        invoices = super()._create_invoices(final=final, grouped=grouped)
        for invoice in invoices:
            invoice.with_context(giftshop_skip_discount_allocation=True).write({
                'giftshop_discount_amount': sum(invoice.invoice_line_ids.mapped('giftshop_discount_fixed')),
            })
        return invoices
