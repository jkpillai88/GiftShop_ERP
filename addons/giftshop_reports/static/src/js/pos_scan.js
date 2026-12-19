/** @odoo-module **/

import { Component, onMounted, onWillUnmount, proxy, signal, t, useProps } from "@odoo/owl";
import { Dialog } from "@web/core/dialog/dialog";
import { useService } from "@web/core/utils/hooks";
import { useBarcodeReader } from "@point_of_sale/app/hooks/barcode_reader_hook";
import { _t } from "@web/core/l10n/translation";
import { formatFloat } from "@web/core/utils/numbers";

export class GiftshopProductScanPopup extends Component {
    static template = "giftshop_reports.ProductScanPopup";
    static components = { Dialog };
    props = useProps({
        companyId: t.number(),
        close: t.function(),
    });
    input = signal.ref();

    setup() {
        this.orm = useService("orm");
        this.state = proxy({
            barcode: "",
            loading: false,
            info: null,
        });
        useBarcodeReader({
            product: (code) => this.lookup(code.base_code || code.code),
        }, true);
        onMounted(() => this.input()?.focus());
        onWillUnmount(() => {});
    }

    async onKeydown(ev) {
        if (ev.key === "Enter") {
            ev.preventDefault();
            await this.lookup(this.input()?.value || this.state.barcode);
        }
    }

    async lookup(barcode) {
        const value = (barcode || "").trim();
        this.state.barcode = value;
        if (!value) {
            this.state.info = null;
            return;
        }
        this.state.loading = true;
        try {
            this.state.info = await this.orm.call(
                "giftshop.product.lookup",
                "pos_lookup",
                [value, this.props.companyId]
            );
        } finally {
            this.state.loading = false;
            this.input()?.focus();
        }
    }

    qtyDisplay(info) {
        return `${formatFloat(info.qty_available, { digits: [16, 2] })} ${info.uom_name || ""}`.trim();
    }

    get title() {
        return _t("Scan Product");
    }
}
