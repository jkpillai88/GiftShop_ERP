from odoo import fields, models


class ResCompany(models.Model):
    _inherit = 'res.company'

    giftshop_stamp = fields.Binary(string='Company Stamp', attachment=True)
    giftshop_signature = fields.Binary(string='Authorised Signature', attachment=True)
    giftshop_seal_on_quotation = fields.Boolean(string='Show on quotations', default=True)
    giftshop_seal_on_invoice = fields.Boolean(string='Show on invoices', default=True)
    giftshop_seal_on_delivery = fields.Boolean(string='Show on delivery slips', default=True)
    giftshop_seal_on_receipt = fields.Boolean(string='Show on POS receipts', default=True)
