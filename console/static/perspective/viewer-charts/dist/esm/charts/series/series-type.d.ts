import { type GradientStop } from "../../theme/gradient.ts";
export type ChartType = "bar" | "line" | "scatter" | "area";
/**
 * Per-column null handling for line / area glyphs: gap, linear bridge, half-opacity bridge (lines), or drawn at zero (areas).
 */
export type InterpolateMode = "skip" | "solid" | "transparent" | "zero";
/**
 * Per-column entry inside the viewer's `columns_config` map.
 */
export interface ColumnChartConfig {
    /**
     * "Bar" | "Line" | "Scatter" | "Area" (case-insensitive). Invalid / missing → bar.
     */
    chart_type?: string;
    /**
     * Explicit stack override.
     */
    stack?: boolean;
    /**
     * Force this aggregate onto the secondary (right) Y axis,
     * independent of `autoAltYAxis` and the dual-axis ratio
     * heuristic.
     */
    alt_axis?: boolean;
    /**
     * Interpolation mode for line / area glyphs, default `"skip"`; lines treat `"zero"` as `"solid"` and areas treat `"transparent"` as `"solid"`.
     */
    interpolate?: InterpolateMode;
    /**
     * Single series-color override (`#rrggbb`) — the no-`split_by`
     * shape.
     */
    color?: string;
    /**
     * Discrete color palette cycled over this column's split-generated
     * series — the `split_by` shape.
     */
    palette?: string;
    /**
     * Ridge `facet_mode` only: one `color` for every ridge (`"single"`, the default), one `gradient` sample per ridge, or one `palette` entry per ridge.
     */
    color_mode?: RidgeColorMode;
    /**
     * Ridge `color_mode: "gradient"`: the gradient sampled top ridge to bottom.
     */
    gradient?: string;
}
/**
 * How a column colors its ridges in a ridge `facet_mode`.
 */
export type RidgeColorMode = "single" | "gradient" | "series";
/**
 * Resolve the render glyph for an aggregate base name. Lookup key is the
 * *base* (e.g. `"Sales"`); composite arrow columns like `"North|Sales"`
 * should strip the prefix before calling — the bar pipeline already
 * tracks aggregates as base names, so call sites pass the base directly.
 */
export declare function resolveChartType(aggName: string, cfg: Record<string, ColumnChartConfig> | undefined, fallback?: ChartType): ChartType;
/**
 * Resolve whether a series stacks with its aggregate siblings.
 */
export declare function resolveStack(aggName: string, chartType: ChartType, cfg: Record<string, ColumnChartConfig> | undefined): boolean;
/**
 * Resolve whether a column is pinned to the secondary Y axis via
 * `columns_config[aggName].alt_axis`.
 */
export declare function resolveAltAxis(aggName: string, cfg: Record<string, ColumnChartConfig> | undefined): boolean;
/**
 * Resolve a per-series color override from `columns_config`, or `null`
 * when the theme palette applies.
 */
export declare function resolveSeriesColorOverride(series: {
    aggName: string;
    splitIdx: number;
}, facetActive: boolean, cfg: Record<string, ColumnChartConfig> | undefined): [number, number, number] | null;
/**
 * Resolve the interpolation mode for this aggregate.
 */
export declare function resolveInterpolate(aggName: string, chartType: ChartType, cfg: Record<string, ColumnChartConfig> | undefined): InterpolateMode;
/**
 * A ridge-mode series color under its column's `color_mode`: the column `color` (else `themed`), a `palette` entry per ridge, or a `gradient` sample at the ridge's position from top to bottom, where the default gradient fans `themed` across a little hue.
 */
export declare function resolveRidgeColor(series: {
    aggName: string;
    splitIdx: number;
}, ridges: number, themed: [number, number, number], theme: {
    seriesPalette: [number, number, number][];
    gradientStops: GradientStop[];
}, cfg: Record<string, ColumnChartConfig> | undefined): [number, number, number];
