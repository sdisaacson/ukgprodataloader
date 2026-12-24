import type { WebGLContextManager } from "../../../webgl/context-manager.ts";
import type { SeriesChart } from "../series.ts";
type GL = WebGL2RenderingContext | WebGLRenderingContext;
interface AreaStrip {
    /**
     * Byte offset of the strip start within the per-series GPU buffer.
     */
    offsetBytes: number;
    /**
     * Vertex count (= 2 × number of categories in this run).
     */
    vertexCount: number;
}
/**
 * Area glyph for {@link SeriesChart}. Owns its program + per-series
 * strip buffers privately.
 */
export declare class AreaGlyph {
    private _program;
    private _buffers;
    private ensureProgram;
    /**
     * Drop persistent area buffers. Subsequent draws no-op until rebuild.
     */
    invalidateBuffers(chart: SeriesChart): void;
    /**
     * Build per-series strip buffers for area glyphs. Reads stacked
     * y0/y1 through `chart._slotOf` (cached at data load) and
     * unstacked values from `_samples`. Single GPU upload per series;
     * subsequent frames just rebind.
     */
    rebuildBuffers(chart: SeriesChart, glManager: WebGLContextManager): void;
    /**
     * Bind persistent strip buffers and dispatch one TRIANGLE_STRIP per
     * series-run. Skips hidden series. `splitFilter` (faceted frames)
     * draws only the series whose `splitIdx` matches, visiting them
     * through the per-series index; `aggRange` (mixed glyph-run frames)
     * only those whose `aggIdx` lies in the inclusive run span. `over`
     * replaces each series color with an opaque fill read at
     * `seriesId * 3`.
     */
    draw(chart: SeriesChart, gl: GL, _glManager: WebGLContextManager, projLeft: Float32Array, projRight: Float32Array, opacity: number, splitFilter?: number, aggRange?: {
        start: number;
        end: number;
    }, over?: Float32Array | null): void;
    private drawEntry;
    /**
     * The GPU buffer and strip descriptors of one series, or `undefined` when it has no area strips.
     */
    stripsOf(seriesId: number): {
        gpuBuffer: WebGLBuffer;
        strips: readonly AreaStrip[];
    } | undefined;
    destroy(chart: SeriesChart): void;
}
export {};
