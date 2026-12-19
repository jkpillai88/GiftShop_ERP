from odoo import fields, models


class StockPicking(models.Model):
    _inherit = 'stock.picking'

    giftshop_driver_name = fields.Char(string='Driver Name')
    giftshop_driver_phone = fields.Char(string='Driver Phone')
    giftshop_vehicle = fields.Char(string='Vehicle')
