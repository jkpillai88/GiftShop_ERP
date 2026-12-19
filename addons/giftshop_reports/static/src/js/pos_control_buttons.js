/** @odoo-module **/

import { patch } from "@web/core/utils/patch";
import { ControlButtons } from "@point_of_sale/app/screens/product_screen/control_buttons/control_buttons";
import { GiftshopProductScanPopup } from "./pos_scan";

patch(ControlButtons.prototype, {
    clickGiftshopScanProduct() {
        this.dialog.add(GiftshopProductScanPopup, {
            companyId: this.pos.company.id,
        });
    },
});
