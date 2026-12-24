import type { WebGLContextManager } from "../../webgl/context-manager.ts";
import { type SeriesChart } from "./series.ts";
import { PlotLayout } from "../../layout/plot-layout.ts";
/**
 * Upload bar instance buffers from the columnar `_bars` storage.
 *
 * Overlay mode emits instances in `_bars` order. Facet-grid mode
 * (`_facetActive`) emits them split-major via a counting sort so each
 * facet's instances form a contiguous range — recorded on
 * `chart._facetBarRanges` and drawn per facet with an instance-offset
 * `drawBars` call.
 */
export declare function uploadBarInstances(chart: SeriesChart, glManager: WebGLContextManager): void;
/**
 * Re-upload the per-bar color attribute. Short-circuits when the new
 * colors match the last-uploaded snapshot byte-for-byte. Legacy code
 * ran this every frame regardless; with the cached palette now stable
 * across pan/zoom this becomes a no-op except after data load /
 * `restyle()`.
 */
export declare function uploadBarColors(chart: SeriesChart, glManager: WebGLContextManager): void;
/**
 * Drop persistent vertex buffers for line / scatter / area glyphs.
 * Called from `uploadAndRender` before {@link rebuildGlyphBuffers}.
 */
export declare function invalidateGlyphBuffers(chart: SeriesChart): void;
/**
 * Build persistent vertex buffers for line / scatter / area glyphs.
 * The legacy renderers rebuilt and re-uploaded these every frame inside
 * the per-glyph draw functions; with stable post-build geometry the
 * uploads now happen exactly once per data-load / palette change.
 */
export declare function rebuildGlyphBuffers(chart: SeriesChart, glManager: WebGLContextManager): void;
/**
 * Full-frame render: gridlines → WebGL bars (instanced) → chrome overlay.
 */
export declare function renderBarFrame(chart: SeriesChart, glManager: WebGLContextManager): void;
/**
 * Resolve the `PlotLayout` a record renders in: the record's facet
 * cell in faceted frames, the single plot layout otherwise. Tooltip /
 * pin positioning must map through this so faceted anchors land in the
 * record's own cell.
 */
export declare function layoutForRecord(chart: SeriesChart, b: {
    splitIdx: number;
}): PlotLayout | null;
/**
 * Draw axes chrome + legend + tooltip onto the overlay canvas.
 */
export declare function renderBarChromeOverlay(chart: SeriesChart): void;
export declare function rightAxisDataToPixel(chart: SeriesChart, x: number, y: number, layoutOverride?: PlotLayout): {
    px: number;
    py: number;
};
