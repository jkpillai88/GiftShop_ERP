/** @odoo-module **/

import { Component, onMounted, onWillUnmount, signal, t, useProps } from "@odoo/owl";
import { registry } from "@web/core/registry";
import { useService } from "@web/core/utils/hooks";
import { standardFieldProps } from "@web/views/fields/standard_field_props";

export const giftshopScanBarcodeProps = {
    ...standardFieldProps,
    placeholder: t.string().optional(),
};

export class GiftshopScanBarcodeField extends Component {
    static template = "giftshop_reports.ScanBarcodeField";
    props = useProps(giftshopScanBarcodeProps);
    input = signal.ref();

    setup() {
        this.barcode = useService("barcode");
        this.onBarcodeScanned = this.onBarcodeScanned.bind(this);
        onMounted(() => {
            this.input()?.focus();
            this.barcode.bus.addEventListener("barcode_scanned", this.onBarcodeScanned);
        });
        onWillUnmount(() => {
            this.barcode.bus.removeEventListener("barcode_scanned", this.onBarcodeScanned);
        });
    }

    async onBarcodeScanned(ev) {
        const barcode = ev.detail?.barcode;
        if (barcode) {
            await this.applyBarcode(barcode);
        }
    }

    async onKeydown(ev) {
        if (ev.key === "Enter") {
            ev.preventDefault();
            await this.applyBarcode(this.input()?.value || "");
        }
    }

    async onChange(ev) {
        await this.applyBarcode(ev.target.value || "");
    }

    async applyBarcode(barcode) {
        const value = (barcode || "").trim();
        await this.props.record.update({ [this.props.name]: value });
        const search = [...document.querySelectorAll("button")].find(
            (button) => (button.innerText || "").trim() === "Search" && !button.disabled
        );
        search?.click();
    }
}

export const giftshopScanBarcodeField = {
    component: GiftshopScanBarcodeField,
    supportedTypes: ["char"],
    extractProps: ({ attrs, placeholder }) => ({
        placeholder: placeholder || attrs.placeholder,
    }),
};

registry.category("fields").add("giftshop_scan_barcode", giftshopScanBarcodeField);
