import { GLContext } from "./gl-context.ts";
/**
 * Renderer-scope pool of shared {@link GLContext}s for pooled blit mode.
 *
 * The browser caps live WebGL contexts per agent (~16 in Chromium) and
 * force-loses the oldest past that cap. A page with more than ~16 charts
 * therefore can't give each its own context. This pool caps the number
 * of live contexts at `size`, distributing renderers across them
 * round-robin (sticky for a renderer's lifetime — a renderer keeps the
 * same context so its resident GPU buffers and any cached textures/FBOs
 * stay valid frame to frame). N charts render through K = `size`
 * contexts; the scheduler serializes renders that land on the same
 * context.
 *
 * Pooling applies to blit mode only: direct mode renders into the host's
 * transferred visible canvas, which is permanently 1:1 with a context.
 *
 * One pool per renderer worker. Contexts are created lazily on first
 * `acquire` and live until worker teardown — like the contexts they replace,
 * they are not refcounted, because a shared context outlives any single
 * borrowing renderer.
 */
export declare class ContextPool {
    private _size;
    private _precompile;
    private _contexts;
    private _next;
    constructor(size: number, options?: {
        precompile?: boolean;
    });
    /**
     * Borrow a context for a new renderer. Fills the pool to `size`
     * before reusing, then round-robins. A dead context (browser
     * eviction) is replaced in place so a borrower never receives a lost
     * context.
     */
    acquire(): GLContext;
    private _make;
}
