import { ShaderRegistry } from "./shader-registry.ts";
import { BufferPool } from "./buffer-pool.ts";
import { GLContext, type WebGLCanvas } from "./gl-context.ts";
export type { WebGLCanvas } from "./gl-context.ts";
export interface WebGLContextManagerOptions {
    /**
     * If `true`, compile + link every shader in `SHADER_MANIFEST`
     * during context construction (and again after a context-loss/
     * restore cycle). Trades ~30-100ms of init time for elimination of
     * the compile/link cost on the first-frame path. Ignored when the
     * manager is constructed against an already-built shared
     * {@link GLContext} — that context owns the precompile decision.
     * Default `false` keeps lazy-compile behavior.
     */
    precompile?: boolean;
}
/**
 * Per-chart render handle. Owns the chart's GPU **buffers** and frame
 * bookkeeping, but only *borrows* its GL **context** — either a private
 * one it constructs (the default 1:1 mode, where the manager is handed a
 * raw canvas) or a shared {@link GLContext} from the
 * [ContextPool](./context-pool.ts) (pooled blit mode, where many
 * managers share K contexts to stay under the browser's per-agent
 * context cap).
 *
 * Buffers are always per-manager: {@link BufferPool} keys buffers by
 * name, so two charts sharing one pool would stomp each other's `"x"` /
 * `"y"` / `"color"`. Shaders, the GL context, and the canvas drawing
 * buffer are shared per {@link GLContext}; the scheduler serializes
 * renders of managers that share a context so the shared drawing buffer
 * only ever holds one chart's frame at a time (see {@link beginFrame}).
 */
export declare class WebGLContextManager {
    private _ctx;
    private _ownsCtx;
    private _disposeRestore;
    private _buffers;
    private _uploadedCount;
    private _cssWidth;
    private _cssHeight;
    private _dpr;
    private _destroyed;
    private _frameCallback;
    /**
     * Per-instance `MessageChannel` used by `_yieldToTask` to resume a
     * polling `awaitGpuFence` loop on the next task. Allocated lazily.
     * Must be per-instance: a module-level singleton races when two
     * managers poll concurrently (the second `onmessage` assignment
     * clobbers the first's resolver, hanging that fence wait). Now that
     * fence waits across managers run in parallel within one scheduler
     * drain, concurrent poll loops are the common case.
     */
    private _yieldChannel;
    private _pendingYieldResolve;
    /**
     * @param source A raw canvas (manager constructs and **owns** a
     *   private {@link GLContext}) or an existing shared `GLContext`
     *   (manager borrows it; the pool owns its lifecycle).
     */
    constructor(source: WebGLCanvas | GLContext, options?: WebGLContextManagerOptions);
    get gl(): WebGL2RenderingContext | WebGLRenderingContext;
    /**
     * Identifies the shared GL context behind this manager. The
     * scheduler groups pending renders by this id: managers on the same
     * backend serialize (they share one drawing buffer); managers on
     * different backends render in parallel. In the default 1:1 mode
     * every manager has its own backend, so every render is independent
     * — identical to the pre-pooling behavior.
     */
    get backendId(): number;
    /**
     * True once this manager's context has been lost — its own
     * {@link destroy}, or a browser eviction of the shared context.
     */
    isContextLost(): boolean;
    get isWebGL2(): boolean;
    get shaders(): ShaderRegistry;
    get bufferPool(): BufferPool;
    get uploadedCount(): number;
    set uploadedCount(count: number);
    /**
     * Resize the GL canvas's bitmap to match the host's CSS layout. The
     * host measures the DOM element and DPR — the manager never touches
     * DOM, so the same path works for a transferred `OffscreenCanvas`
     * (direct) or a pool-shared `OffscreenCanvas` (pooled blit).
     */
    resize(cssWidth: number, cssHeight: number, dpr: number): void;
    /**
     * Pending dimensions to apply at the start of the next render.
     * `null` when no resize is queued. See {@link requestResize} /
     * {@link applyPendingResize}.
     */
    private _pendingResize;
    /**
     * Record a dimension change to be applied at the start of the next
     * render's Phase 1, before `_fullRender` runs. The actual
     * `canvas.width = N` assignment (which clears the drawing buffer per
     * the WebGL spec) happens inside {@link applyPendingResize} /
     * {@link beginFrame}, paired in the same synchronous task as the
     * paint that fills the new buffer — eliminating the one-frame blank
     * the compositor would otherwise show in direct mode (where the GL
     * canvas IS the visible canvas).
     *
     * Multiple calls before the next render coalesce to last-write-wins.
     */
    requestResize(cssWidth: number, cssHeight: number, dpr: number): void;
    /**
     * Apply any pending dimension change recorded by
     * {@link requestResize}. Returns `true` when a resize was applied.
     */
    applyPendingResize(): boolean;
    /**
     * Prepare the shared GL surface for *this* manager's render. Called
     * by the scheduler immediately before `_fullRender` (and by the
     * `snapshotPng` bypass).
     *
     * - **Own context (1:1):** identical to the old Phase-1 step — apply
     *   only a *pending* resize. The context isn't shared, so there is
     *   no sibling state to reset and no need to touch the canvas when
     *   dimensions are unchanged.
     * - **Shared context (pooled):** a co-tenant chart rendered last and
     *   left the shared canvas at *its* dimensions with *its* GL state.
     *   Force the canvas to this manager's dimensions and reset the
     *   global GL state a sibling might have left dirty (bound
     *   framebuffer, viewport, scissor/depth enables) so frames can't
     *   bleed across charts. Per-frame draw state (blend, clear) is
     *   re-established by the chart's `clearAndSetupFrame`.
     */
    beginFrame(): void;
    get cssWidth(): number;
    get cssHeight(): number;
    get dpr(): number;
    clear(): void;
    /**
     * Register a per-frame hook invoked at the end of each render. In
     * blit-mode rendering the worker installs a callback that transfers
     * an `ImageBitmap` from the canvas back to the host. In direct mode
     * the callback is null and `endFrame` is a no-op. Pass `null` to
     * detach.
     */
    setFrameCallback(cb: ((bitmap: ImageBitmap) => void) | null): void;
    /**
     * Ship a copy of the current canvas contents as an `ImageBitmap` to
     * the host when a frame callback is registered and the surface is an
     * `OffscreenCanvas`. Otherwise no-op (direct mode paints straight to
     * the visible drawing buffer).
     */
    endFrame(): Promise<void>;
    /**
     * Resolve when every GL command submitted up to this call has been
     * executed by the GPU, polling a WebGL2 fence with a flush on every
     * poll and falling back to a blocking `gl.finish()` on WebGL1 or on
     * `WAIT_FAILED`.
     */
    awaitGpuFence(): Promise<void>;
    ensureBufferCapacity(totalRows: number): void;
    /**
     * Yield to the task queue between fence polls. `setTimeout(0)` is
     * avoided because Chromium clamps nested worker `setTimeout` to
     * ~4ms; a reused per-instance `MessageChannel` resumes in the next
     * task with sub-ms latency. `{ once: true }` over `onmessage = ...`
     * so concurrent resumes can't clobber each other's resolvers.
     */
    private _yieldToTask;
    destroy(): void;
}
