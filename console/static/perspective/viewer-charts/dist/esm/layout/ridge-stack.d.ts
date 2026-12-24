import { PlotLayout } from "./plot-layout.ts";
import type { FacetCell } from "./facet-grid.ts";
export interface RidgeStack {
    /** The whole plot, whose Y axis is in ridge rows once {@link pinRidgeRows} runs. */
    outer: PlotLayout;
    /** One overlapping strip per ridge, ridge 0 at the top. */
    cells: FacetCell[];
    /** The distance between adjacent ridge baselines, in CSS pixels. */
    step: number;
    /** How many rows above its own a ridge's strip reaches. */
    overlap: number;
}
export interface RidgeStackOptions {
    cssWidth: number;
    cssHeight: number;
    hasXLabel: boolean;
    hasYLabel: boolean;
    hasLegend: boolean;
    leftExtra: number;
    bottomExtra: number;
    rightExtra: number;
}
/**
 * Lay out one strip `1 + overlap` rows tall per label inside a single plot rect, with the last baseline on the plot bottom.
 */
export declare function buildRidgeStack(labels: string[], overlap: number, opts: RidgeStackOptions): RidgeStack;
/**
 * Map the outer layout's Y axis to ridge rows, baseline `p` at coordinate `p`, top to bottom.
 */
export declare function pinRidgeRows(stack: RidgeStack): void;
/**
 * The ridges whose strips contain the pixel row `y`, front (lowest) first.
 */
export declare function ridgesAt(stack: RidgeStack, y: number): number[];
