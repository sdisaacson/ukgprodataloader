import type { WebGLContextManager } from "../../../webgl/context-manager.ts";
import type { SeriesChart } from "../series.ts";
type GL = WebGL2RenderingContext | WebGLRenderingContext;
/**
 * Line glyph for {@link SeriesChart}. Owns its program + per-series
 * GPU buffers privately; chart routes lifecycle through
 * `_glyphs.lines`.
 */
export declare class LineGlyph {
    private _program;
    private _buffers;
    /** Points for real values that no visible segment touches, drawn as scatter points. */
    private _isolated;
    private ensureProgram;
    /**
     * Drop persistent line buffers. Subsequent draws will no-op until
     * the next `rebuildBuffers` call.
     */
    invalidateBuffers(chart: SeriesChart): void;
    /**
     * Rebuild the per-series GPU buffers for line glyphs. Called once
     * per data load (and once after `restyle()` because palette colors
     * are captured on the {@link LineSeriesEntry}). The buffer contents
     * encode `[x,y]` points for every cat in `[start, end]`; one
     * `bufferData` per series. After this, every `draw` call rebinds +
     * dispatches with no further uploads until the next data load.
     *
     * Gap behavior at synthesized cells is handled in the shader via
     * `u_interp_alpha` (set per draw based on the series'
     * `interpolateMode`): `skip` → 0 (invisible segments touching a
     * synthesized endpoint), `solid` → 1, `transparent` → 0.5.
     */
    rebuildBuffers(chart: SeriesChart, glManager: WebGLContextManager): void;
    /**
     * Bind the persistent vertex buffers and dispatch one instanced draw
     * per series. Skips hidden series via `_hiddenSeries`. Gap /
     * transparency rendering is governed by `u_interp_alpha`, set per
     * series. `splitFilter` (faceted frames) draws only the series
     * whose `splitIdx` matches — one call per facet. `aggRange` (mixed
     * glyph-run frames) draws only the series whose `aggIdx` lies in
     * the inclusive run span. Real values that no visible segment touches
     * then draw as scatter points `line_width_px * 2` across.
     */
    draw(chart: SeriesChart, gl: GL, glManager: WebGLContextManager, projLeft: Float32Array, projRight: Float32Array, splitFilter?: number, aggRange?: {
        start: number;
        end: number;
    }): void;
    private drawSegments;
    private drawEntry;
    /**
     * Draw one solid polyline through the `segments + 1` points of `buffer` that start at `firstByte` and lie `strideBytes` apart.
     */
    drawStrided(chart: SeriesChart, gl: GL, glManager: WebGLContextManager, buffer: WebGLBuffer, firstByte: number, strideBytes: number, segments: number, color: readonly [number, number, number], proj: Float32Array): void;
    destroy(chart: SeriesChart): void;
}
export {};
