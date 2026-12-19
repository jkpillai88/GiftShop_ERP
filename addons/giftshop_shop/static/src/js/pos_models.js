/** @odoo-module **/

import { patch } from "@web/core/utils/patch";
import { PosOrder } from "@point_of_sale/app/models/pos_order";
import { PosOrderlineAccounting } from "@point_of_sale/app/models/accounting/pos_order_line_accounting";
import { PosOrderline } from "@point_of_sale/app/models/pos_order_line";
import { formatCurrency } from "@web/core/currency";
import { giftshopAllocateByAmount, giftshopEffectiveDiscount, giftshopLineBase } from "./discount";

patch(PosOrderlineAccounting, {
    accountingFields: new Set([...PosOrderlineAccounting.accountingFields, "giftshop_discount_fixed"]),
});

patch(PosOrderlineAccounting.prototype, {
    prepareBaseLineForTaxesComputationExtraValues(customValues = {}) {
        const values = super.prepareBaseLineForTaxesComputationExtraValues(customValues);
        if (this.giftshop_discount_fixed && customValues.discount === undefined) {
            values.discount = giftshopEffectiveDiscount(
                this.price_unit,
                this.qty,
                this.getDiscount(),
                this.giftshop_discount_fixed
            );
        }
        return values;
    },
});

patch(PosOrderline.prototype, {
    setup(vals) {
        super.setup(vals);
        this.giftshop_discount_fixed = vals.giftshop_discount_fixed || 0;
    },

    get giftshopDiscountFixedDisplay() {
        return this.giftshop_discount_fixed
            ? formatCurrency(this.giftshop_discount_fixed, this.currency.id)
            : "";
    },
});

patch(PosOrder.prototype, {
    setup(vals) {
        super.setup(vals);
        this.giftshop_discount_amount = vals.giftshop_discount_amount || 0;
    },

    giftshopDiscountableLines() {
        return this.lines.filter((line) => !line.combo_parent_id && !line.refunded_orderline_id);
    },

    giftshopOrderAmount() {
        return this.currency.round(
            this.giftshopDiscountableLines().reduce(
                (sum, line) => sum + giftshopLineBase(line.price_unit, line.qty, line.discount),
                0
            )
        );
    },

    applyGiftshopDiscount(amount) {
        const currency = this.currency;
        amount = currency.round(amount || 0);
        if (amount < 0) {
            amount = 0;
        }
        const total = this.giftshopOrderAmount();
        if (currency.comp(amount, total) === 1) {
            return false;
        }
        this.giftshop_discount_amount = amount;
        this.reallocateGiftshopDiscount();
        return true;
    },

    reallocateGiftshopDiscount() {
        if (this.isRefund) {
            return;
        }
        const lines = this.giftshopDiscountableLines();
        const shares = this.giftshop_discount_amount
            ? giftshopAllocateByAmount(lines, this.giftshop_discount_amount, this.currency)
            : new Map(lines.map((line) => [line, 0]));
        for (const line of this.lines) {
            const share = shares.get(line) || 0;
            if (!this.currency.equal(line.giftshop_discount_fixed || 0, share)) {
                line.giftshop_discount_fixed = share;
            }
        }
        this.triggerRecomputeAllPrices();
    },

    get giftshopDiscountDisplay() {
        return this.giftshop_discount_amount
            ? formatCurrency(this.giftshop_discount_amount, this.currency.id)
            : "";
    },
});
