import type { WebGLContextManager } from "../webgl/context-manager.ts";
/**
 * Request a coalesced render of `glManager`. `fullRender` submits the
 * GL commands (Phase 1, synchronous); `render2D` draws the 2D layers
 * (gridlines + chrome) and runs in Phase 2 *after* `awaitGpuFence`, so
 * the 2D canvases don't present ahead of the GL frame. Returns a
 * promise that resolves when this entry's Phase 2 (`awaitGpuFence` +
 * `render2D` + `endFrame`) completes.
 *
 * If a request is already pending for the same glManager, the new
 * call's `fullRender` / `render2D` closures replace the prior ones
 * (latest call wins; closures read chart state lazily so this is
 * functionally a no-op, but keeps the closures fresh) and the returned
 * promise resolves alongside the existing waiters.
 */
export declare function requestRender(glManager: WebGLContextManager, fullRender: () => void, render2D: () => void): Promise<void>;
/**
 * Run `op` synchronously if no drain `present()` is currently active
 * for `glManager`. Otherwise queue `op` to run as soon as that
 * glManager's in-flight `present()` completes (after `endFrame`,
 * after the resolved/rejected waiters).
 *
 * Used by canvas-mutating callers — `WorkerRenderer.resize`,
 * `WorkerRenderer.clear` — to avoid wiping the offscreen between
 * Phase 1 paint and Phase 2 `endFrame`. `glManager.resize` setting
 * `canvas.width = N` clears the drawing buffer immediately
 * (per the WebGL spec, out-of-band from the GL command queue), and
 * a clear that lands in Phase 2's fence-wait yield window corrupts
 * the bitmap that `transferToImageBitmap` ships, producing a blank
 * frame on the host.
 *
 * Deferred ops execute in `present()`'s `finally` clause, so they
 * land *after* the in-flight drain's bitmap has been shipped and
 * before the next drain starts. If a deferred op itself triggers a
 * `requestRender`, the resulting entry queues into `pending` and
 * the drain's tail check (`pending.size > 0 → scheduleFrame(drain)`)
 * picks it up for the next RAF.
 */
export declare function deferIfDraining(glManager: WebGLContextManager, op: () => void): void;
/**
 * Drop every scheduler reference to `glManager` — called from
 * `WebGLContextManager`'s owning renderer at teardown, *before*
 * `glManager.destroy()` loses the GL context.
 *
 * Without this, a frame queued for the next RAF (an `Entry` in
 * `pending`) or a `deferIfDraining` op still parked in `deferred`
 * would survive the destroy and, on the next `drain()`, drive
 * `fullRender` / `present` against a context-lost manager. In blit
 * mode that surfaces as `endFrame`'s `transferToImageBitmap` throwing
 * "Cannot transfer to ImageBitmap because WebGL context is lost" —
 * logged as "scheduler: present failed". In direct mode it's a wasted
 * paint against a dead context.
 *
 * Outstanding waiters for a destroyed manager are resolved (not
 * rejected): the caller asked to tear the chart down, so its awaited
 * `draw()` should observe a clean no-op rather than an error it would
 * have to suppress. An in-flight `present()` (manager in `inFlight`)
 * is left to unwind on its own — its `finally` clause will not find a
 * `deferred` entry to flush, and the manager is already gone from
 * `pending`, so it cannot re-enqueue.
 */
export declare function unregister(glManager: WebGLContextManager): void;
/**
 * Test-only: clear pending state. Production callers must not use
 * this — outstanding waiters are silently dropped.
 */
export declare function _resetForTest(): void;
