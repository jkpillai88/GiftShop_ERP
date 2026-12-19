def giftshop_effective_discount(price_unit, quantity, discount, discount_fixed):
    """Return the percentage that applies both the line percent and the fixed amount.

    The fixed amount is taken off the line total after the percentage discount.
    """
    discount = discount or 0.0
    discount_fixed = discount_fixed or 0.0
    if not discount_fixed or not quantity or not price_unit:
        return discount

    gross = price_unit * quantity
    after_percent = gross * (1.0 - discount / 100.0)
    remaining = after_percent - discount_fixed
    if remaining < 0.0:
        remaining = 0.0
    return (1.0 - (remaining / gross)) * 100.0
