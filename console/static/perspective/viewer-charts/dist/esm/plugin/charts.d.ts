import type { PluginConfig } from "../charts/chart.ts";
export type ChartType = "bar" | "line" | "scatter" | "area";
export type PluginChartType = ChartType | "candlestick" | "ohlc" | "box";
/**
 * Subset of `PluginConfig` keys that a chart impl actually consumes.
 * Drives `plugin_config_schema()` filtering — the host only renders
 * the controls listed here, and `plugin.restore({ plugin_config })`
 * still hands the full struct to the worker (other keys are inert).
 */
export type PluginConfigField = keyof PluginConfig;
export interface ChartTypeConfig {
    name: string;
    tag: string;
    category: string;
    selectMode: "select" | "toggle";
    initial: {
        count: number;
        names: string[];
        /** The aggregate each named slot suggests for a column placed in it. */
        aggregates?: (string | null)[];
    };
    max_cells: number;
    max_columns: number;
    default_chart_type?: PluginChartType;
    /**
     * Plugin-config keys this chart type renders controls for. Empty
     * for plugins with no global settings (heatmap / treemap /
     * sunburst). See {@link PluginConfig} for field semantics.
     */
    applicable_plugin_fields: readonly PluginConfigField[];
    /**
     * The `facet_mode` variants this chart type offers; the two
     * `last_group_by_*` modes need the series band pipeline, so only
     * the series family lists them. Defaults to {@link FACET_MODES}.
     */
    facet_modes?: readonly PluginConfig["facet_mode"][];
    /**
     * What `group_by` DRAWS in this chart, e.g. `"X Axis"` for the
     * Y-series charts. Omitted where the field has no visual role of
     * its own and is a plain aggregation key — the X/Y and map charts,
     * whose axes both come from `columns`.
     *
     * The `group_by` counterpart of `initial.names`: one declaration
     * says what every view field draws, so the settings UI's labels and
     * the agent's `list_plugins` contract read the same source instead
     * of restating the mapping.
     */
    group_by_role?: string;
    /** What `split_by` DRAWS in this chart. See {@link group_by_role}. */
    split_by_role?: string;
    /**
     * Set on the charts that CONNECT their points in row order, so the
     * view's row order shows up in the drawing: without a `sort` the
     * line follows the table's natural order, which reads as a tangle
     * unless the rows already arrive ordered along the X axis. The point
     * charts (scatter, density) are unaffected, and a pre-ordered table
     * needs no `sort` — which is why this is declared per chart rather
     * than inferred from an empty `sort`.
     */
    connects_row_order?: boolean;
    /**
     * Per-chart-type overrides for `DEFAULT_PLUGIN_CONFIG`. Used when a
     * field's sensible default differs by chart family — currently
     * `include_zero` (true for Y Bar / Y Area / X Bar, false for line
     * / scatter / cartesian / financial) and `facet_mode` ("overlay"
     * for the band-pipeline families — series / financial — whose
     * historical split_by rendering is the single stacked/colored
     * plot; "grid" elsewhere). Applied at schema generation and at
     * `restore({})` so the effective default matches the surfaced UI
     * default.
     */
    plugin_field_defaults?: Partial<PluginConfig>;
}
export declare const LEGEND_FIELDS: readonly PluginConfigField[];
export declare const TOOLTIP_FIELDS: readonly PluginConfigField[];
export declare const FACET_MODES: readonly PluginConfig["facet_mode"][];
declare const CHARTS: ChartTypeConfig[];
export default CHARTS;
