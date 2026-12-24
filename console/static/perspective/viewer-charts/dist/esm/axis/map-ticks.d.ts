import type { PlotLayout } from "../layout/plot-layout.ts";
export interface MapDegreeTicks {
    xTicks: number[];
    yTicks: number[];
    formatX: (meters: number) => string;
    formatY: (meters: number) => string;
}
/**
 * Compute "nice" longitude/latitude ticks for the visible window of a
 * map layout. Must be called AFTER `buildProjectionMatrix` has seeded
 * the layout's padded-domain fields — the ticks are derived from the
 * exact meter domain the projection maps, or labels would misalign
 * with glyphs.
 */
export declare function computeMapDegreeTicks(layout: PlotLayout): MapDegreeTicks;
