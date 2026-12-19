from odoo import models
from odoo.tools.image import image_data_uri


class PosOrder(models.Model):
    _inherit = 'pos.order'

    def _get_common_record_data(self):
        data = super()._get_common_record_data()
        company = self.company_id.sudo()
        data['giftshop_seal'] = {
            'show': bool(company.giftshop_seal_on_receipt and (company.giftshop_stamp or company.giftshop_signature)),
            'stamp': image_data_uri(company.giftshop_stamp) if company.giftshop_stamp else False,
            'signature': image_data_uri(company.giftshop_signature) if company.giftshop_signature else False,
        }
        return data
