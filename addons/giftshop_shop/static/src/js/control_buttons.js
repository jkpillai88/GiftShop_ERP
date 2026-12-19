/** @odoo-module **/

import { patch } from "@web/core/utils/patch";
import { _t } from "@web/core/l10n/translation";
import { AlertDialog } from "@web/core/confirmation_dialog/confirmation_dialog";
import { NumberPopup } from "@point_of_sale/app/components/popups/number_popup/number_popup";
import { ControlButtons } from "@point_of_sale/app/screens/product_screen/control_buttons/control_buttons";
import { formatFloat } from "@web/core/utils/numbers";

patch(ControlButtons.prototype, {
    async clickGiftshopDiscount() {
        const order = this.currentOrder;
        if (!order?.lines.length) {
            return;
        }
        this.dialog.add(NumberPopup, {
            title: _t("Discount"),
            startingValue: formatFloat(order.giftshop_discount_amount || 0, { trailingZeros: false }),
            getPayload: (num) => {
                const value = this.pos.parseValidFloat(num.toString());
                if (!order.applyGiftshopDiscount(value)) {
                    this.dialog.add(AlertDialog, {
                        title: _t("Discount"),
                        body: _t("The discount cannot be more than the order amount."),
                    });
                }
            },
        });
    },
});
