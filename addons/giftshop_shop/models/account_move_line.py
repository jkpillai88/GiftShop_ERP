from odoo import api, fields, models
from odoo.exceptions import ValidationError


class AccountMoveLine(models.Model):
    _inherit = 'account.move.line'

    giftshop_discount_fixed = fields.Monetary(
        string='Disc. Amount',
        currency_field='currency_id',
        default=0.0,
        help='Fixed amount taken off this line after the percentage discount.',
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
