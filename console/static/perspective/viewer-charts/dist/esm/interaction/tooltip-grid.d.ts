import type { Context2D } from "../charts/canvas-types.ts";
import type { Theme } from "../theme/theme.ts";
export type TooltipRow = string[];
export type TooltipContent = TooltipRow[];
export interface TooltipStyle {
    opacity: number;
    maxColumnPx: number;
}
export declare const DEFAULT_TOOLTIP_STYLE: TooltipStyle;
export declare function tooltipStyleOf(cfg: {
    tooltip_opacity: number;
    tooltip_max_column_px: number;
}): TooltipStyle;
export declare const NUMERIC_RE: RegExp;
export declare const TOOLTIP_ROW_HEIGHT = 16;
export declare const TOOLTIP_PADDING = 8;
export declare const TOOLTIP_COL_GAP = 8;
export interface MeasuredTooltipGrid {
    rows: string[][];
    colWidths: number[];
    colRightAlign: boolean[];
    boxW: number;
    boxH: number;
}
/**
 * Measure a tooltip grid under the current `ctx.font`.
 */
export declare function measureTooltipGrid(ctx: Context2D, grid: TooltipContent, maxColumnPx: number): MeasuredTooltipGrid;
/**
 * Paint a measured tooltip grid at `(tx, ty)`.
 */
export declare function paintTooltipGrid(ctx: Context2D, measured: MeasuredTooltipGrid, tx: number, ty: number, theme: Theme, opacity: number): void;
export declare function ellipsize(ctx: Context2D, text: string, maxW: number): string;
