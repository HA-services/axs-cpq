/** @odoo-module **/

import { registry } from "@web/core/registry";
import { X2ManyField, x2ManyField } from "@web/views/fields/x2many/x2many_field";

/**
 * Configurator options: the configuration lines shown as cards grouped by option group.
 * Clicking a card selects or removes the option; in a "choose one" group the other options are removed.
 */
export class AxcpqOptionsField extends X2ManyField {
    static template = "axs_cpq.OptionsField";

    get checks() {
        try {
            return JSON.parse(this.props.record.data.check_data || "{}");
        } catch {
            return {};
        }
    }

    issueOf(record) {
        return ((this.checks.options || {})[record.data.option_ref]) || "";
    }

    get sections() {
        const checks = this.checks;
        const sections = [];
        const index = {};
        for (const record of this.list.records) {
            const data = record.data;
            const key = data.section_key || "0";
            if (!(key in index)) {
                index[key] = sections.length;
                sections.push({
                    key,
                    name: data.section_name,
                    help: data.section_help,
                    required: data.section_required,
                    single: data.section_single,
                    records: [],
                });
            }
            sections[index[key]].records.push(record);
        }
        for (const section of sections) {
            const ref = section.records[0].data.section_ref;
            section.issue = ((checks.sections || {})[ref]) || "";
            section.count = section.records.filter((r) => r.data.selected).length;
        }
        return sections;
    }

    get isLocked() {
        return this.props.readonly;
    }

    cardClass(record) {
        const data = record.data;
        const classes = ["o_axcpq_card"];
        if (data.selected) {
            classes.push("o_axcpq_selected");
        }
        if (data.mandatory) {
            classes.push("o_axcpq_mandatory");
        }
        if (this.issueOf(record)) {
            classes.push("o_axcpq_has_issue");
        }
        if (this.isLocked) {
            classes.push("o_axcpq_locked");
        }
        return classes.join(" ");
    }

    async onToggle(section, record) {
        if (this.isLocked || record.data.mandatory) {
            return;
        }
        const value = !record.data.selected;
        const id = record.id;
        const sectionKey = record.data.section_key;
        await record.update({ selected: value });
        if (value && section.single) {
            // records can be replaced after each change: read them again from the list
            for (const other of this.list.records) {
                if (other.id !== id && other.data.section_key === sectionKey && other.data.selected
                        && !other.data.mandatory) {
                    await other.update({ selected: false });
                }
            }
        }
    }

    async onQuantity(record, ev) {
        const value = parseFloat(ev.target.value);
        if (!isNaN(value) && value !== record.data.qty) {
            await record.update({ qty: value });
        }
    }
}

export const axcpqOptionsField = { ...x2ManyField, component: AxcpqOptionsField };

registry.category("fields").add("axcpq_options", axcpqOptionsField);
