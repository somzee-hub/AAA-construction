import { registry } from "@web/core/registry";
import { useService } from "@web/core/utils/hooks";
import { standardActionServiceProps } from "@web/webclient/actions/action_plugin";
import { Component, onWillStart, proxy, useProps } from "@odoo/owl";

export class SiteCostDesk extends Component {
    static template = "ochre_aaa_construction.SiteCostDesk";
    props = useProps({ ...standardActionServiceProps });

    setup() {
        this.orm = useService("orm");
        this.action = useService("action");
        this.state = proxy({ data: null });
        onWillStart(async () => {
            await this.load();
        });
    }

    async load() {
        this.state.data = await this.orm.call("road.dashboard", "get_data", []);
    }

    openTile(tile) {
        if (!tile.model) {
            return;
        }
        this.action.doAction({
            type: "ir.actions.act_window",
            name: tile.label,
            res_model: tile.model,
            domain: tile.domain,
            views: [[false, "list"], [false, "form"]],
            target: "current",
        });
    }

    openRecord(model, id) {
        this.action.doAction({
            type: "ir.actions.act_window",
            res_model: model,
            res_id: id,
            views: [[false, "form"]],
            target: "current",
        });
    }

    openParty(id) {
        this.action.doAction({
            type: "ir.actions.act_window",
            name: "Work orders",
            res_model: "road.contract",
            domain: [["partner_id", "=", id]],
            views: [[false, "list"], [false, "form"]],
            target: "current",
        });
    }
}

registry.category("actions").add("ochre_aaa_construction.site_cost_desk", SiteCostDesk);
