from odoo import api, fields, models
from odoo.exceptions import ValidationError


class AccountMoveLine(models.Model):
    _inherit = 'account.move.line'

    giftshop_discount_fixed = fields.Monetary(
        string='Disc. Amount',
        currency_field='currency_id',
        default=0.0,
        help='Share of the invoice discount, or a fixed amount taken off this line after the percentage discount.',
    )

    @api.constrains('giftshop_discount_fixed', 'price_unit', 'quantity', 'discount')
    def _check_giftshop_discount_fixed(self):
        for line in self:
            if line.giftshop_discount_fixed < 0.0:
                raise ValidationError(self.env._('The fixed discount cannot be negative.'))
            if not line.giftshop_discount_fixed or not line.quantity or line.display_type != 'product':
                continue
            line_amount = line.price_unit * line.quantity * (1.0 - (line.discount or 0.0) / 100.0)
            if line.currency_id.compare_amounts(line.giftshop_discount_fixed, line_amount) > 0:
                raise ValidationError(self.env._(
                    'The fixed discount on "%(product)s" cannot be more than the line amount.',
                    product=line.product_id.display_name or line.name,
                ))

    @api.depends(
        'quantity',
        'discount',
        'giftshop_discount_fixed',
        'price_unit',
        'tax_ids',
        'currency_id',
        'document_tax_mode',
        'extra_tax_data',
    )
    def _compute_totals(self):
        return super()._compute_totals()

    def _giftshop_reallocate_invoice_discount(self):
        moves = self.mapped('move_id')
        if moves:
            moves._giftshop_allocate_discount()

    @api.model_create_multi
    def create(self, vals_list):
        lines = super().create(vals_list)
        if not self.env.context.get('giftshop_skip_discount_allocation'):
            lines._giftshop_reallocate_invoice_discount()
        return lines

    def write(self, vals):
        result = super().write(vals)
        if 'giftshop_discount_fixed' in vals and 'extra_tax_data' not in vals:
            # Invoice tax lines resync only when a tracked field changes.
            # Touch extra_tax_data so the journal amounts follow the fixed discount.
            for line in self.filtered(lambda invoice_line: invoice_line.display_type == 'product'):
                extra_tax_data = dict(line.extra_tax_data or {})
                extra_tax_data['giftshop_discount_fixed'] = line.giftshop_discount_fixed
                line.with_context(giftshop_skip_discount_allocation=True).write({
                    'extra_tax_data': extra_tax_data,
                })
        watched = {'price_unit', 'quantity', 'discount', 'product_id', 'display_type'}
        if not self.env.context.get('giftshop_skip_discount_allocation') and watched.intersection(vals):
            self._giftshop_reallocate_invoice_discount()
        return result

    def unlink(self):
        moves = self.mapped('move_id')
        result = super().unlink()
        if not self.env.context.get('giftshop_skip_discount_allocation'):
            moves._giftshop_allocate_discount()
        return result
