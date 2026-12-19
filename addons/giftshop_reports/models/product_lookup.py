from odoo import api, fields, models


class GiftshopProductLookup(models.TransientModel):
    _name = 'giftshop.product.lookup'
    _description = 'Scan Product'

    @api.depends('product_name')
    def _compute_display_name(self):
        for wizard in self:
            wizard.display_name = wizard.product_name or wizard.env._('Scan Product')

    company_id = fields.Many2one(
        comodel_name='res.company',
        string='Company',
        required=True,
        default=lambda self: self.env.company,
    )
    currency_id = fields.Many2one(
        related='company_id.currency_id',
    )
    barcode = fields.Char(string='Barcode')
    product_id = fields.Many2one(
        comodel_name='product.product',
        string='Product',
        readonly=True,
    )
    product_name = fields.Char(string='Product Name', readonly=True)
    default_code = fields.Char(string='Product Code', readonly=True)
    found_barcode = fields.Char(string='Product Barcode', readonly=True)
    list_price = fields.Monetary(string='Sales Price', currency_field='currency_id', readonly=True)
    qty_available = fields.Float(string='Available Stock', readonly=True, digits='Product Unit')
    uom_name = fields.Char(string='Unit', readonly=True)
    categ_name = fields.Char(string='Category', readonly=True)
    message = fields.Char(string='Result', readonly=True)

    @api.onchange('barcode', 'company_id')
    def _onchange_barcode(self):
        self._lookup()

    def action_lookup(self):
        self.ensure_one()
        self._lookup()
        return {
            'type': 'ir.actions.act_window',
            'res_model': self._name,
            'res_id': self.id,
            'view_mode': 'form',
            'target': 'current',
        }

    def action_clear(self):
        self.ensure_one()
        self.write({
            'barcode': False,
            'product_id': False,
            'product_name': False,
            'default_code': False,
            'found_barcode': False,
            'list_price': 0.0,
            'qty_available': 0.0,
            'uom_name': False,
            'categ_name': False,
            'message': False,
        })
        return {
            'type': 'ir.actions.act_window',
            'res_model': self._name,
            'res_id': self.id,
            'view_mode': 'form',
            'target': 'current',
        }

    def _lookup(self):
        for wizard in self:
            code = (wizard.barcode or '').strip()
            wizard.product_id = False
            wizard.product_name = False
            wizard.default_code = False
            wizard.found_barcode = False
            wizard.list_price = 0.0
            wizard.qty_available = 0.0
            wizard.uom_name = False
            wizard.categ_name = False
            if not code:
                wizard.message = False
                continue
            product = wizard._find_product(code)
            if not product:
                wizard.message = wizard.env._('No product found for %s.', code)
                continue
            product = product.with_company(wizard.company_id)
            warehouse = wizard.env['stock.warehouse'].search(
                [('company_id', '=', wizard.company_id.id)],
                limit=1,
            )
            if warehouse:
                product = product.with_context(warehouse_id=warehouse.id)
            wizard.product_id = product
            wizard.product_name = product.display_name
            wizard.default_code = product.default_code
            wizard.found_barcode = product.barcode
            wizard.list_price = product.lst_price
            wizard.qty_available = product.qty_available
            wizard.uom_name = product.uom_id.display_name
            wizard.categ_name = product.categ_id.display_name
            wizard.message = wizard.env._('Product found. This scan does not add the product to a sale.')

    def _find_product(self, code):
        self.ensure_one()
        Product = self.env['product.product'].with_company(self.company_id)
        product = Product.search([('barcode', '=', code)], limit=1)
        if product:
            return product
        return Product.search([('default_code', '=', code)], limit=1)

    @api.model
    def pos_lookup(self, barcode, company_id=None):
        company = self.env['res.company'].browse(company_id) if company_id else self.env.company
        wizard = self.new({
            'company_id': company.id,
            'barcode': barcode,
        })
        wizard._lookup()
        price = wizard.list_price or 0.0
        return {
            'found': bool(wizard.product_id),
            'product_name': wizard.product_name or '',
            'default_code': wizard.default_code or '',
            'barcode': wizard.found_barcode or '',
            'category': wizard.categ_name or '',
            'price': price,
            'price_display': company.currency_id.format(price) if wizard.product_id else '',
            'qty_available': wizard.qty_available or 0.0,
            'uom_name': wizard.uom_name or '',
            'message': wizard.message or '',
        }
