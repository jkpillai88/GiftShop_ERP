/** @odoo-module **/

export function giftshopEffectiveDiscount(priceUnit, quantity, discount, discountFixed) {
    discount = discount || 0;
    discountFixed = discountFixed || 0;
    quantity = Math.abs(quantity || 0);
    if (!discountFixed || !quantity || !priceUnit) {
        return discount;
    }
    const gross = priceUnit * quantity;
    const afterPercent = gross * (1 - discount / 100);
    let remaining = afterPercent - discountFixed;
    if (remaining < 0) {
        remaining = 0;
    }
    return (1 - remaining / gross) * 100;
}

export function giftshopLineBase(priceUnit, quantity, discount) {
    return (priceUnit || 0) * Math.abs(quantity || 0) * (1 - (discount || 0) / 100);
}

export function giftshopAllocateByAmount(lines, discountAmount, currency) {
    const shares = new Map(lines.map((line) => [line, 0]));
    discountAmount = currency.round(discountAmount || 0);
    const positive = lines
        .map((line) => [line, giftshopLineBase(line.price_unit, line.qty, line.discount)])
        .filter(([, amount]) => currency.comp(amount, 0) === 1);
    const total = positive.reduce((sum, [, amount]) => sum + amount, 0);
    if (!discountAmount || !positive.length || currency.comp(total, 0) !== 1) {
        return shares;
    }

    let allocated = 0;
    for (const [line, amount] of positive.slice(0, -1)) {
        const share = currency.round((discountAmount * amount) / total);
        shares.set(line, share);
        allocated += share;
    }
    shares.set(positive[positive.length - 1][0], currency.round(discountAmount - allocated));
    return shares;
}
