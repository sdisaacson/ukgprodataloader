import type { Canvas2D, Context2D } from "../charts/canvas-types.ts";
import type { PlotLayout, PlotRect } from "../layout/plot-layout.ts";
import { LEGEND_LINE_HEIGHT, type LegendAutoFit, type LegendController } from "../interaction/legend-controller.ts";
import { type GradientStop } from "../theme/gradient.ts";
import type { Theme } from "../theme/theme.ts";
export { LEGEND_LINE_HEIGHT };
/**
 * Presentation context threaded into every legend painter. Carries the
 * resolved `legend_mode` branch and the chart's {@link LegendController}
 * — the painter reads its scroll offset and reports the painted
 * geometry back so hit-testing always resolves against what is on
 * screen. `"none"` mode never reaches a painter (call sites skip and
 * `clearPainted()` instead).
 */
export interface LegendPaintView {
    mode: "sidebar" | "floating";
    legend: LegendController;
    title?: string;
    sidebarGutter?: number;
    /**
     * Floating background-fill opacity (`plugin_config.legend_opacity`,
     * default 1). Border, header text, and entries stay opaque.
     */
    opacity?: number;
}
export declare function legendAutoFit(canvas: Canvas2D | null | undefined, theme: Theme, entryCount: number, labels: () => Iterable<string>, opts?: {
    title?: string;
    leading?: number;
    fontPx?: number;
}): LegendAutoFit;
export declare function gradientLegendAutoFit(canvas: Canvas2D | null | undefined, theme: Theme, colorDomain: {
    min: number;
    max: number;
}, formatter?: (v: number) => string, title?: string): LegendAutoFit;
/**
 * Paint the floating panel's chrome — themed background, border, and
 * header strip — and return the content rect inside it. The header
 * carries `title` and doubles as the move grip. `opacity` applies to
 * the background fill only.
 */
export declare function paintFloatingLegendFrame(ctx: Context2D, box: PlotRect, theme: Theme, title: string | undefined, opacity?: number): PlotRect;
/**
 * Paint the scroll thumb on the content rect's right edge. No-op when
 * the content fits.
 */
export declare function paintLegendScrollbar(ctx: Context2D, content: PlotRect, scroll: number, contentHeight: number, theme: Theme): void;
/**
 * Clip `text` to `maxWidth` with a trailing ellipsis. Only called for
 * entries inside the visible window, so the `measureText` cost is
 * bounded by the box height, not the entry count.
 */
export declare function truncateText(ctx: Context2D, text: string, maxWidth: number): string;
/**
 * Render a vertical color gradient legend on the Canvas2D overlay.
 * Only call when a color column is active. When `colorDomain` crosses
 * zero the 50% stop (sign pivot) is annotated with a tick + `0` label.
 *
 * Per-facet wrapper; computes the anchor from `layout` and delegates
 * to {@link renderLegendAt}. Facet grids render one shared gradient
 * legend and pass an explicit rect to `renderLegendAt` directly.
 */
export declare function renderLegend(canvas: Canvas2D, layout: PlotLayout, colorDomain: {
    min: number;
    max: number;
    label: string;
}, stops: GradientStop[], theme: Theme, formatter?: (v: number) => string, view?: LegendPaintView): void;
/**
 * Render a gradient legend at an explicit canvas-absolute rect.
 * Used by facet grids that paint one legend for the whole grid and
 * by single-plot charts through {@link renderLegend}.
 */
export declare function renderLegendAt(canvas: Canvas2D, rect: PlotRect, colorDomain: {
    min: number;
    max: number;
    label: string;
}, stops: GradientStop[], theme: Theme, formatter?: (v: number) => string, view?: LegendPaintView): void;
/**
 * Render a categorical legend with discrete colored swatches.
 * Used when split_by or string color columns produce distinct categories.
 *
 * The per-facet wrapper; computes the anchor from `layout` and delegates
 * to {@link renderCategoricalLegendAt}. Facet grids that render one
 * shared legend pass an explicit rect to `renderCategoricalLegendAt`
 * directly.
 */
export declare function renderCategoricalLegend(canvas: Canvas2D, layout: PlotLayout, labels: Map<string, number>, palette: [number, number, number][], theme: Theme, view?: LegendPaintView): void;
/**
 * Render a categorical legend at an explicit canvas-absolute rect.
 * Used by facet grids that paint one legend for the whole grid and by
 * single-plot charts through {@link renderCategoricalLegend}.
 */
export declare function renderCategoricalLegendAt(canvas: Canvas2D, rect: PlotRect, labels: Map<string, number>, palette: [number, number, number][], theme: Theme, view?: LegendPaintView): void;
