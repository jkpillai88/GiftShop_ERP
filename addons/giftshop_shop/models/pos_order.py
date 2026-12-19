from odoo import api, fields, models
from odoo.exceptions import ValidationError
from odoo.tools.image import image_data_uri

from .discount import giftshop_allocate_by_amount, giftshop_line_base


class PosOrder(models.Model):
    _inherit = 'pos.order'

    giftshop_discount_amount = fields.Float(
        string='Discount',
        default=0.0,
        help='Discount on the whole POS order. It is split across the products by price.',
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

    def _giftshop_discount_bases(self):
        self.ensure_one()
        bases = {}
        for line in self.lines:
            bases[line] = giftshop_line_base(line.price_unit, abs(line.qty), line.discount)
        return bases

    def _giftshop_allocate_discount(self):
        for order in self:
            if order.is_refund or not order.giftshop_discount_amount:
                continue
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
            order.lines._giftshop_recompute_amounts()

    @api.model_create_multi
    def create(self, vals_list):
        orders = super().create(vals_list)
        if not self.env.context.get('giftshop_skip_discount_allocation'):
            orders.filtered(lambda order: order.giftshop_discount_amount and not order.is_refund)._giftshop_allocate_discount()
        return orders

    def write(self, vals):
        previous_discount = {order.id: order.giftshop_discount_amount for order in self}
        result = super().write(vals)
        if self.env.context.get('giftshop_skip_discount_allocation'):
            return result
        if 'giftshop_discount_amount' in vals or 'lines' in vals:
            for order in self:
                if order.is_refund:
                    continue
                if order.giftshop_discount_amount:
                    order._giftshop_allocate_discount()
                elif previous_discount.get(order.id):
                    order.lines.with_context(giftshop_skip_discount_allocation=True).write({
                        'giftshop_discount_fixed': 0.0,
                    })
                    order.lines._giftshop_recompute_amounts()
        return result

    def _prepare_invoice_vals(self):
        values = super()._prepare_invoice_vals()
        values['giftshop_discount_amount'] = sum(self.mapped('giftshop_discount_amount'))
        return values

    def _prepare_account_move_line_data_from_base_line(self, base_lines):
        values_list = super()._prepare_account_move_line_data_from_base_line(base_lines)
        for values in values_list:
            line = values.get('metadata', {}).get('line')
            move_line = values.get('account.move.line')
            if not line or not move_line or move_line.get('display_type') != 'product':
                continue
            # Keep the cashier percentage on the invoice. The fixed share is applied separately.
            move_line['discount'] = line.discount
            move_line['giftshop_discount_fixed'] = line.giftshop_discount_fixed
        return values_list

    def _get_common_record_data(self):
        data = super()._get_common_record_data()
        company = self.company_id.sudo()
        data['giftshop_seal'] = {
            'show': bool(company.giftshop_seal_on_receipt and (company.giftshop_stamp or company.giftshop_signature)),
            'stamp': image_data_uri(company.giftshop_stamp) if company.giftshop_stamp else False,
            'signature': image_data_uri(company.giftshop_signature) if company.giftshop_signature else False,
        }
        return data

    def _order_receipt_generate_line_data(self):
        lines = super()._order_receipt_generate_line_data()
        for data, line in zip(lines, self.lines):
            data['giftshop_discount_fixed'] = line.giftshop_discount_fixed
            data['giftshop_discount_fixed_display'] = (
                self._order_receipt_format_currency(line.giftshop_discount_fixed)
                if line.giftshop_discount_fixed
                else False
            )
        return lines

    def _order_receipt_generate_taxe_data(self):
        values = super()._order_receipt_generate_taxe_data()
        discount_amount = sum(
            line._get_discount_amount()
            for line in self.lines.filtered(lambda line: line.discount > 0 or line.giftshop_discount_fixed)
        )
        if discount_amount:
            values['discount_amount'] = self._order_receipt_format_currency(-abs(discount_amount))
        return values
