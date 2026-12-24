import type { WebGLContextManager } from "../../../webgl/context-manager.ts";
import type { CandlestickChart } from "../candlestick.ts";
type GL = WebGL2RenderingContext | WebGLRenderingContext;
type Vec3 = [number, number, number];
/**
 * One color per series of a box plot, from the theme's series palette; a faceted chart uses the first for every series.
 */
export declare function boxSeriesPalette(chart: CandlestickChart): Vec3[];
/**
 * Box plot glyph: a `Q1..Q3` body, a `Low..High` stem with caps, and a median line.
 */
export declare class BoxGlyph {
    private _program;
    private _buffers;
    private ensureProgram;
    invalidateBuffers(chart: CandlestickChart): void;
    rebuildBuffers(chart: CandlestickChart, glManager: WebGLContextManager): void;
    draw(chart: CandlestickChart, gl: GL, glManager: WebGLContextManager, projection: Float32Array, split?: number): void;
    destroy(chart: CandlestickChart): void;
}
export {};
