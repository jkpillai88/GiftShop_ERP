from odoo import api, fields, models
from odoo.exceptions import ValidationError

from .discount import giftshop_allocate_by_amount, giftshop_effective_discount, giftshop_line_base


class AccountMove(models.Model):
    _inherit = 'account.move'

    giftshop_discount_amount = fields.Monetary(
        string='Discount',
        currency_field='currency_id',
        help='Discount on the whole invoice. It is split across the products by price.',
    )
    giftshop_discount_from_sale = fields.Boolean(
        compute='_compute_giftshop_discount_from_sale',
    )

    @api.depends('invoice_line_ids.sale_line_ids')
    def _compute_giftshop_discount_from_sale(self):
        for move in self:
            move.giftshop_discount_from_sale = bool(move.invoice_line_ids.sale_line_ids)

    @api.constrains('giftshop_discount_amount')
    def _check_giftshop_discount_amount(self):
        for move in self:
            if move.giftshop_discount_amount < 0.0:
                raise ValidationError(move.env._('The discount cannot be negative.'))
            bases = move._giftshop_discount_bases()
            if not move._giftshop_should_allocate() or not bases:
                continue
            total = sum(bases.values())
            if move.currency_id.compare_amounts(move.giftshop_discount_amount, total) > 0:
                raise ValidationError(move.env._('The discount cannot be more than the invoice amount.'))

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

    def _giftshop_should_allocate(self):
        self.ensure_one()
        return (
            self.move_type in ('out_invoice', 'out_refund')
            and not self.invoice_line_ids.sale_line_ids
            and bool(self.giftshop_discount_amount)
        )

    def _giftshop_discount_bases(self):
        self.ensure_one()
        bases = {}
        for line in self.invoice_line_ids:
            if line.display_type != 'product':
                continue
            bases[line] = giftshop_line_base(line.price_unit, line.quantity, line.discount)
        return bases

    @api.onchange('giftshop_discount_amount', 'invoice_line_ids')
    def _onchange_giftshop_discount_amount(self):
        if self.giftshop_discount_from_sale or self.move_type not in ('out_invoice', 'out_refund'):
            return
        bases = self._giftshop_discount_bases()
        if self.giftshop_discount_amount:
            shares = giftshop_allocate_by_amount(
                list(bases.items()),
                self.giftshop_discount_amount,
                self.currency_id,
            )
        elif self._origin.giftshop_discount_amount:
            shares = {line: 0.0 for line in bases}
        else:
            return
        for line, share in shares.items():
            line.giftshop_discount_fixed = share

    def _giftshop_allocate_discount(self):
        for move in self:
            if not move._giftshop_should_allocate():
                continue
            shares = giftshop_allocate_by_amount(
                list(move._giftshop_discount_bases().items()),
                move.giftshop_discount_amount,
                move.currency_id,
            )
            for line, share in shares.items():
                if line.currency_id.compare_amounts(line.giftshop_discount_fixed, share) != 0:
                    line.with_context(giftshop_skip_discount_allocation=True).write({
                        'giftshop_discount_fixed': share,
                    })

    @api.model_create_multi
    def create(self, vals_list):
        moves = super().create(vals_list)
        moves._giftshop_allocate_discount()
        return moves

    def write(self, vals):
        previous_discount = {move.id: move.giftshop_discount_amount for move in self}
        result = super().write(vals)
        if self.env.context.get('giftshop_skip_discount_allocation'):
            return result
        if 'giftshop_discount_amount' in vals or 'invoice_line_ids' in vals:
            for move in self:
                if move._giftshop_should_allocate():
                    move._giftshop_allocate_discount()
                elif (
                    previous_discount.get(move.id)
                    and not move.giftshop_discount_amount
                    and move.move_type in ('out_invoice', 'out_refund')
                    and not move.invoice_line_ids.sale_line_ids
                ):
                    move.invoice_line_ids.with_context(giftshop_skip_discount_allocation=True).write({
                        'giftshop_discount_fixed': 0.0,
                    })
        return result
