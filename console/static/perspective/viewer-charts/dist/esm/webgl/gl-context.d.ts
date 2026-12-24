import { ShaderRegistry } from "./shader-registry.ts";
export type WebGLCanvas = HTMLCanvasElement | OffscreenCanvas;
export declare class GLContext {
    readonly id: number;
    readonly canvas: WebGLCanvas;
    readonly gl: WebGL2RenderingContext | WebGLRenderingContext;
    readonly isWebGL2: boolean;
    shaders: ShaderRegistry;
    private _maxVertexAttribs;
    private _angle;
    private _precompile;
    private _destroyed;
    /**
     * Per-tenant hooks fired after a `webglcontextrestored`. Each
     * {@link WebGLContextManager} on this context registers one that
     * rebuilds its `BufferPool` (the shaders are rebuilt here, once, for
     * all tenants). On an intentional {@link destroy} these are dropped
     * without firing.
     */
    private _onRestore;
    constructor(canvas: WebGLCanvas, options?: {
        precompile?: boolean;
    });
    /**
     * Return every vertex-attribute slot to its default state: disabled,
     * with a zero instance divisor. Vertex-array state (enable flags,
     * pointers, divisors) is global to a context's default VAO — there
     * are no per-chart VAOs in this codebase — so when many charts share
     * one pooled context, a slot a prior chart enabled stays enabled for
     * the next chart, now pointing at a buffer the prior chart's
     * teardown deleted. Its next `drawArraysInstanced` then fails GL
     * validation: "no buffer is bound to enabled attribute", silently
     * dropping the draw.
     *
     * Glyphs already (re)enable + bind + set the divisor for every slot
     * they use on each frame, so clearing to the default here is a safe
     * baseline — it only removes the *leftover* enables a sibling chart
     * left behind. Called from {@link WebGLContextManager.beginFrame} in
     * shared (pooled) mode only; the 1:1 default never shares a context
     * and so keeps its original, reset-free path.
     */
    resetVertexArrayState(): void;
    /**
     * Register a tenant's post-restore rebuild hook. Returns a disposer.
     */
    onRestore(cb: () => void): () => void;
    /**
     * True once lost — either our own {@link destroy} or a browser
     * eviction of the oldest context past the per-agent cap.
     */
    isContextLost(): boolean;
    get destroyed(): boolean;
    destroy(): void;
}
