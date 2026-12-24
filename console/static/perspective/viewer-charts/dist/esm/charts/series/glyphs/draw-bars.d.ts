import type { WebGLContextManager } from "../../../webgl/context-manager.ts";
import type { SeriesChart } from "../series.ts";
/**
 * Re-export of the bar discriminator value so `series-render.ts` can
 * filter the `_bars` columnar storage without pulling the full
 * `series-build` types into its import surface.
 */
export declare const BAR_TYPE_BAR_VAL = 0;
type GL = WebGL2RenderingContext | WebGLRenderingContext;
/**
 * Draw the bar-typed subset of `chart._bars` as instanced quads. Assumes
 * the caller has already `useProgram`'d the bar shader and set uniforms.
 *
 * `range` draws a contiguous instance sub-range instead of the full
 * uploaded set — the faceted renderer uploads instances split-major
 * (see `uploadBarInstances`) and dispatches one range per facet.
 */
export declare function drawBars(chart: SeriesChart, gl: GL, glManager: WebGLContextManager, range?: {
    start: number;
    count: number;
}): void;
export {};
