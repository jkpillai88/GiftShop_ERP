from odoo import api, fields, models
from odoo.exceptions import ValidationError


class ProductCategory(models.Model):
    _inherit = 'product.category'

    giftshop_barcode_prefix = fields.Char(
        string='Barcode Prefix',
        help='When a product in this category is created without a barcode, '
             'Odoo builds one from this prefix and the next number. '
             'A category with no prefix uses the nearest parent that has one.',
    )
    giftshop_barcode_padding = fields.Integer(
        string='Number Padding',
        default=5,
        required=True,
        help='How many digits the numeric part of the barcode uses. '
             'A padding of 5 turns number 12 into 00012.',
    )
    giftshop_barcode_next_number = fields.Integer(
        string='Next Number',
        default=1,
        required=True,
        help='The number used for the next automatic barcode. It increases by one after each generated barcode.',
    )

    @api.constrains(
        'giftshop_barcode_prefix',
        'giftshop_barcode_padding',
        'giftshop_barcode_next_number',
    )
    def _check_giftshop_barcode_settings(self):
        for category in self:
            prefix = (category.giftshop_barcode_prefix or '').strip()
            if prefix and not prefix.isalnum():
                raise ValidationError(self.env._(
                    'The barcode prefix for category "%(category)s" can contain only letters and digits.',
                    category=category.display_name,
                ))
            if category.giftshop_barcode_padding < 1 or category.giftshop_barcode_padding > 10:
                raise ValidationError(self.env._(
                    'Barcode padding for category "%(category)s" must be between 1 and 10.',
                    category=category.display_name,
                ))
            if category.giftshop_barcode_next_number < 1:
                raise ValidationError(self.env._(
                    'The next barcode number for category "%(category)s" must be at least 1.',
                    category=category.display_name,
                ))

    def _giftshop_barcode_source(self):
        """Return the category whose prefix and counter should be used."""
        self.ensure_one()
        category = self
        while category and not (category.giftshop_barcode_prefix or '').strip():
            category = category.parent_id
        return category

    def _giftshop_allocate_barcode(self):
        """Reserve the next unique barcode for this category chain.

        The counter row is locked so two simultaneous product creates cannot
        receive the same number.
        """
        self.ensure_one()
        source = self._giftshop_barcode_source()
        if not source:
            return False

        self.env.cr.execute(
            """
            SELECT giftshop_barcode_prefix,
                   giftshop_barcode_next_number,
                   giftshop_barcode_padding
              FROM product_category
             WHERE id = %s
               FOR UPDATE
            """,
            [source.id],
        )
        prefix, number, padding = self.env.cr.fetchone()
        prefix = (prefix or '').strip()
        if not prefix:
            return False

        number = number or 1
        padding = padding if padding and padding > 0 else 5
        products = self.env['product.product'].sudo()
        while products.search_count([('barcode', '=', f'{prefix}{number:0{padding}d}')], limit=1):
            number += 1
        barcode = f'{prefix}{number:0{padding}d}'
        source.sudo().write({'giftshop_barcode_next_number': number + 1})
        return barcode
