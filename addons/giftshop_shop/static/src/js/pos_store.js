/** @odoo-module **/

import { patch } from "@web/core/utils/patch";
import { PosStore } from "@point_of_sale/app/services/pos_store";

patch(PosStore.prototype, {
    async setup() {
        await super.setup(...arguments);
        const reallocate = (line) => {
            const order = line?.order_id;
            if (order?.giftshop_discount_amount && order.state === "draft" && !order.isRefund) {
                order.reallocateGiftshopDiscount();
            }
        };
        this.models["pos.order.line"].addEventListener("create", ({ id }) => {
            reallocate(this.models["pos.order.line"].get(id));
        });
        this.models["pos.order.line"].addEventListener("update", ({ id, fields }) => {
            if (fields?.some((field) => ["qty", "price_unit", "discount", "product_id"].includes(field))) {
                reallocate(this.models["pos.order.line"].get(id));
            }
        });
        this.models["pos.order.line"].addEventListener("delete", ({ record }) => {
            reallocate(record);
        });
    },
});
