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


def giftshop_line_base(price_unit, quantity, discount):
    """Return the line amount after the percentage discount."""
    return (price_unit or 0.0) * (quantity or 0.0) * (1.0 - (discount or 0.0) / 100.0)


def giftshop_allocate_by_amount(bases, discount_amount, currency):
    """Split a discount across lines in proportion to each line amount.

    ``bases`` is a list of ``(key, amount)``. The last positive line receives
    the rounding remainder so the shares add up to ``discount_amount``.
    """
    discount_amount = currency.round(discount_amount or 0.0)
    shares = {key: 0.0 for key, _amount in bases}
    positive = [(key, amount) for key, amount in bases if currency.compare_amounts(amount, 0.0) > 0]
    total = sum(amount for _key, amount in positive)
    if not discount_amount or not positive or currency.compare_amounts(total, 0.0) <= 0:
        return shares

    allocated = 0.0
    for key, amount in positive[:-1]:
        share = currency.round(discount_amount * amount / total)
        shares[key] = share
        allocated += share
    shares[positive[-1][0]] = currency.round(discount_amount - allocated)
    return shares
