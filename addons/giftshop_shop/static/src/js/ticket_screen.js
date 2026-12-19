/** @odoo-module **/

import { patch } from "@web/core/utils/patch";
import { TicketScreen } from "@point_of_sale/app/screens/ticket_screen/ticket_screen";

patch(TicketScreen.prototype, {
    getRefundLinesDetails(refundDetail, destinationOrder) {
        const values = super.getRefundLinesDetails(refundDetail, destinationOrder);
        const refundLine = refundDetail.line;
        const originalQty = Math.abs(refundLine.qty) || 1;
        values.giftshop_discount_fixed =
            (refundLine.giftshop_discount_fixed || 0) * (Math.abs(refundDetail.qty) / originalQty);
        destinationOrder.giftshop_discount_amount =
            (destinationOrder.giftshop_discount_amount || 0) + values.giftshop_discount_fixed;
        return values;
    },
});
