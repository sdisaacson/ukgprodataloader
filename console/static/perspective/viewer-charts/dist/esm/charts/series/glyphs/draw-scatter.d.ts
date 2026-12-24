import type { WebGLContextManager } from "../../../webgl/context-manager.ts";
import type { SeriesChart } from "../series.ts";
import type { SeriesInfo } from "../series-build.ts";
type GL = WebGL2RenderingContext | WebGLRenderingContext;
/**
 * Scatter glyph for {@link SeriesChart}. Owns the program + per-axis
 * (position, color) GPU buffers. Single program/buffer set; left and
 * right axes are merged into shared buffers with sub-ranges.
 */
export declare class ScatterGlyph {
    private _program;
    private _buffers;
    private readonly _sizePx;
    /** `sizePx` gives the point diameter in CSS pixels, `point_size_px` by default. */
    constructor(sizePx?: (chart: SeriesChart) => number);
    private ensureProgram;
    /**
     * Drop persistent scatter buffer state. The underlying GL buffer
     * objects on `_program` are reused (owned by the program cache,
     * not the per-build buffer view).
     */
    invalidateBuffers(_chart: SeriesChart): void;
    /**
     * Build merged per-axis (position, color) buffers for every visible
     * scatter series and upload them. Hidden series are excluded — call
     * this from data-load and from the legend-toggle path so the GPU
     * buffers always reflect the current visible mask. `series` and `keep`
     * let another glyph draw a subset of its own real cells as points.
     */
    rebuildBuffers(chart: SeriesChart, glManager: WebGLContextManager, scatterSeries?: readonly SeriesInfo[], keep?: (s: SeriesInfo, c: number) => boolean): void;
    /**
     * Bind the persistent left/right buffers and issue up to two draw
     * calls. No per-frame allocations or buffer uploads. `splitFilter`
     * (faceted frames) and/or `aggRange` (mixed glyph-run frames)
     * instead draw each matching series' contiguous bucket sub-range —
     * one `drawArrays(POINTS, first, count)` per matching series.
     */
    draw(chart: SeriesChart, gl: GL, glManager: WebGLContextManager, projLeft: Float32Array, projRight: Float32Array, splitFilter?: number, aggRange?: {
        start: number;
        end: number;
    }): void;
    destroy(chart: SeriesChart): void;
}
export {};
