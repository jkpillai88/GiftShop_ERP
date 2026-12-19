from datetime import timedelta

from odoo import Command, api, fields, models
from odoo.exceptions import UserError
from odoo.tools import float_is_zero


class GiftshopProfitReportWizard(models.TransientModel):
    _name = 'giftshop.profit.report.wizard'
    _description = 'Product Profit'
    _check_company_auto = True

    company_id = fields.Many2one(
        comodel_name='res.company',
        string='Company',
        required=True,
        default=lambda self: self.env.company,
    )
    currency_id = fields.Many2one(related='company_id.currency_id')
    date_from = fields.Date(
        string='Start Date',
        required=True,
        default=lambda self: fields.Date.context_today(self).replace(day=1),
    )
    date_to = fields.Date(
        string='End Date',
        required=True,
        default=fields.Date.context_today,
    )
    line_ids = fields.One2many(
        comodel_name='giftshop.profit.report.line',
        inverse_name='wizard_id',
        string='Products',
    )
    qty_total = fields.Float(string='Quantity', compute='_compute_totals', digits='Product Unit')
    discount_total = fields.Monetary(string='Discount', compute='_compute_totals', currency_field='currency_id')
    sales_total = fields.Monetary(string='Net Sales', compute='_compute_totals', currency_field='currency_id')
    cost_total = fields.Monetary(string='Cost', compute='_compute_totals', currency_field='currency_id')
    profit_total = fields.Monetary(string='Profit', compute='_compute_totals', currency_field='currency_id')

    @api.depends(
        'line_ids.quantity',
        'line_ids.discount_amount',
        'line_ids.sales_amount',
        'line_ids.cost_amount',
        'line_ids.profit_amount',
        'line_ids.kind',
    )
    def _compute_totals(self):
        for wizard in self:
            lines = wizard.line_ids.filtered(lambda line: line.kind == 'product')
            wizard.qty_total = sum(lines.mapped('quantity'))
            wizard.discount_total = sum(lines.mapped('discount_amount'))
            wizard.sales_total = sum(lines.mapped('sales_amount'))
            wizard.cost_total = sum(lines.mapped('cost_amount'))
            wizard.profit_total = sum(lines.mapped('profit_amount'))

    def _check_wizard(self):
        for wizard in self:
            if wizard.date_from > wizard.date_to:
                raise UserError(wizard.env._('The start date must be on or before the end date.'))

    def _unit_cost(self, product, company):
        if not product:
            return 0.0
        cost = product.with_company(company).standard_price
        if not float_is_zero(cost, precision_digits=6):
            return cost
        for other in self.env['res.company'].sudo().search([]):
            cost = product.sudo().with_company(other).standard_price
            if not float_is_zero(cost, precision_digits=6):
                return cost
        return 0.0

    def _add_bucket(self, grouped, product, quantity, discount, sales, cost):
        bucket = grouped.setdefault(product.id, {
            'product': product,
            'quantity': 0.0,
            'discount_amount': 0.0,
            'sales_amount': 0.0,
            'cost_amount': 0.0,
        })
        bucket['quantity'] += quantity
        bucket['discount_amount'] += discount
        bucket['sales_amount'] += sales
        bucket['cost_amount'] += cost

    def _sale_lines(self):
        self.ensure_one()
        settled_ids = self.env['pos.order.line'].search([
            ('sale_order_line_id', '!=', False),
            ('company_id', '=', self.company_id.id),
        ]).mapped('sale_order_line_id').ids
        start = fields.Datetime.to_datetime(self.date_from)
        end = fields.Datetime.to_datetime(self.date_to) + timedelta(days=1)
        domain = [
            ('company_id', '=', self.company_id.id),
            ('order_id.state', '=', 'sale'),
            ('product_id', '!=', False),
            ('order_id.date_order', '>=', start),
            ('order_id.date_order', '<', end),
        ]
        lines = self.env['sale.order.line'].search(domain)
        return lines.filtered(lambda line: line.id not in settled_ids and line.product_uom_qty)

    def _pos_lines(self):
        self.ensure_one()
        start = fields.Datetime.to_datetime(self.date_from)
        end = fields.Datetime.to_datetime(self.date_to) + timedelta(days=1)
        return self.env['pos.order.line'].search([
            ('company_id', '=', self.company_id.id),
            ('order_id.state', 'in', ('paid', 'done', 'invoiced')),
            ('product_id', '!=', False),
            ('order_id.date_order', '>=', start),
            ('order_id.date_order', '<', end),
            ('qty', '!=', 0),
        ])

    def _line_values(self):
        self.ensure_one()
        grouped = {}
        for line in self._sale_lines():
            quantity = line.product_uom_qty
            sales = line.price_subtotal
            discount = (line.price_unit * quantity) - sales
            unit_cost = line.purchase_price or self._unit_cost(line.product_id, self.company_id)
            self._add_bucket(grouped, line.product_id, quantity, discount, sales, unit_cost * quantity)
        for line in self._pos_lines():
            quantity = line.qty
            sales = line.price_subtotal
            discount = (line.price_unit * quantity) - sales
            if line.total_cost:
                cost = line.total_cost
            else:
                cost = self._unit_cost(line.product_id, self.company_id) * quantity
            self._add_bucket(grouped, line.product_id, quantity, discount, sales, cost)

        values = []
        for bucket in sorted(grouped.values(), key=lambda item: item['product'].display_name):
            if float_is_zero(bucket['quantity'], precision_digits=6) and float_is_zero(bucket['sales_amount'], precision_digits=6):
                continue
            product = bucket['product']
            values.append({
                'kind': 'product',
                'product_id': product.id,
                'default_code': product.default_code,
                'name': product.display_name,
                'quantity': bucket['quantity'],
                'discount_amount': bucket['discount_amount'],
                'sales_amount': bucket['sales_amount'],
                'cost_amount': bucket['cost_amount'],
                'profit_amount': bucket['sales_amount'] - bucket['cost_amount'],
            })
        values.append({
            'kind': 'total',
            'name': self.env._('Whole shop'),
            'quantity': sum(item['quantity'] for item in grouped.values()),
            'discount_amount': sum(item['discount_amount'] for item in grouped.values()),
            'sales_amount': sum(item['sales_amount'] for item in grouped.values()),
            'cost_amount': sum(item['cost_amount'] for item in grouped.values()),
            'profit_amount': sum(item['sales_amount'] - item['cost_amount'] for item in grouped.values()),
        })
        return values

    def _fill_lines(self):
        for wizard in self:
            wizard.line_ids.unlink()
            commands = []
            for sequence, vals in enumerate(wizard._line_values(), start=1):
                vals.update({
                    'sequence': sequence * 10,
                    'company_id': wizard.company_id.id,
                    'currency_id': wizard.currency_id.id,
                })
                commands.append(Command.create(vals))
            wizard.line_ids = commands

    def _ensure_lines(self):
        self._check_wizard()
        self._fill_lines()
        return True

    def action_view(self):
        self.ensure_one()
        self._ensure_lines()
        return {
            'type': 'ir.actions.act_window',
            'name': self.env._('Product Profit'),
            'res_model': 'giftshop.profit.report.wizard',
            'res_id': self.id,
            'view_mode': 'form',
            'target': 'current',
        }

    def action_print(self):
        self.ensure_one()
        self._ensure_lines()
        return self.env.ref('giftshop_reports.action_report_profit').report_action(self)


class GiftshopProfitReportLine(models.TransientModel):
    _name = 'giftshop.profit.report.line'
    _description = 'Product Profit Line'
    _order = 'sequence, id'

    wizard_id = fields.Many2one(
        comodel_name='giftshop.profit.report.wizard',
        required=True,
        ondelete='cascade',
        index=True,
    )
    sequence = fields.Integer()
    kind = fields.Selection(
        selection=[('product', 'Product'), ('total', 'Total')],
        default='product',
    )
    company_id = fields.Many2one(comodel_name='res.company', required=True)
    currency_id = fields.Many2one(comodel_name='res.currency', required=True)
    product_id = fields.Many2one(comodel_name='product.product', string='Product')
    default_code = fields.Char(string='Product Code')
    name = fields.Char(string='Description')
    quantity = fields.Float(string='Quantity', digits='Product Unit')
    discount_amount = fields.Monetary(string='Discount', currency_field='currency_id')
    sales_amount = fields.Monetary(string='Net Sales', currency_field='currency_id')
    cost_amount = fields.Monetary(string='Cost', currency_field='currency_id')
    profit_amount = fields.Monetary(string='Profit', currency_field='currency_id')
