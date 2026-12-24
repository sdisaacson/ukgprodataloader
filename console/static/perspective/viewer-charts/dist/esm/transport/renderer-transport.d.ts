import type { Client, View } from "@perspective-dev/client";
import type { FacetConfig, PluginConfig } from "../charts/chart.ts";
import type { InteractionEvent } from "./protocol.ts";
import { type ChartHit } from "../event-detail.ts";
/**
 * Host-side driver for one chart's `WorkerRenderer` session in the shared renderer `Worker`.
 */
export declare class RendererTransport {
    private _handle;
    /**
     * Set by {@link destroy}. Requests allocated after teardown settle
     * immediately in `_allocPending` — `_post` is already a no-op once
     * `_handle` is null, so a late request would otherwise never
     * receive its reply and pend forever.
     */
    private _destroyed;
    private _proxyChannel;
    private _proxySession;
    private _client;
    private _view;
    /** The name of the view the worker currently holds, from `init` or `setViewByName`. */
    private _postedViewName;
    private _tableName;
    /** Source panel `slot`, tagged onto dispatched interaction events so the
     * host can route them (master/detail, global filter) to the right panel. */
    private _panel;
    private _clientWorkerURL;
    private _clientWasm;
    private _chartTag;
    private _maxCells;
    private _precompileShaders;
    private _ready;
    private _resolveReady;
    private _rejectReady;
    /**
     * Pending request/reply promises across all worker round-trips —
     * `saveZoom`, `uploadChunk` ACKs, and `snapshotPng`. Each entry
     * carries its `kind` so `destroy()` can apply per-kind teardown
     * semantics (uploadChunk resolves silently, the rest reject with
     * a teardown error).
     *
     * Keyed by a single monotonic counter; the worker's reply messages
     * carry that id back verbatim. One counter for all kinds is safe
     * because the host's switch already keys on `msg.kind` before
     * resolving.
     */
    private _pending;
    private _pendingCounter;
    private _onZoomChanged;
    private _onPluginConfigDelta;
    /**
     * Cached zoom-default flag pushed by the renderer after each zoom
     * mutation. Surfaced sync via `allZoomsDefault()`; updates between
     * calls are best-effort.
     */
    private _allZoomsDefault;
    private _hostGlCanvas;
    /**
     * Blit-mode only: the visible `.webgl-canvas`'s 2D context. The
     * worker emits each completed GL frame as a `FrameBitmapMsg`; on
     * receipt we `drawImage` the bitmap into this context and `close()`
     * it to release the GPU surface. Null in direct mode (the visible
     * canvas's drawing buffer is the worker's transferred GL canvas).
     */
    private _displayCtx;
    /**
     * Present-hold state for the staged-present presize protocol
     * ({@link presize}). While holding, inbound `frameBitmap`s are
     * STAGED (latest wins) instead of blitted, so the on-screen frame
     * — old dimensions in the old, unchanged box — stays put until the
     * host invokes the present closure `presize` resolved to, in the
     * same task as its layout commit. Entered only by `presize`;
     * exited by the present closure, by `presize`'s rejection path, or
     * by `destroy` — every settle path releases the hold or hands the
     * caller the release.
     */
    /**
     * The last `(cssWidth, cssHeight, dpr)` posted to the worker — at init
     * or any resize — i.e. the dimensions the worker has already rendered
     * (or has an in-flight render for). {@link resize} short-circuits when
     * its measurement matches (±0.5px, the presize protocol's own
     * threshold): reactive resizes fan in from several host paths per
     * layout transition (the post-commit fan-out, activation nudges, the
     * fresh-restore tail), and every worker resize is an unconditional
     * full re-render.
     */
    private _lastPostedSize;
    private _holdPresent;
    private _stagedFrame;
    /**
     * Host-side sink for tooltip + cursor side-effects. The chart
     * inside the renderer calls into a `MessageHostSink` that posts
     * `pinTooltip` / `dismissTooltip` / `setCursor` over the control
     * channel; this sink applies them to the DOM. Initialized lazily
     * on first signal so we don't pay for the parent-style lookup
     * unless a user interacts.
     */
    private _hostSink;
    /** `plugin_config.tooltip_commands`, applied to the host sink. */
    private _tooltipCommands;
    /**
     * Last `insertConfig` accepted by a `userSelect { selected: true }`
     * message. Used to populate `removeConfigs` on the next
     * `selected: false` (unpin / drill-up / view-change) — mirrors
     * datagrid's `model._last_insert_configs` so coordinated-filter
     * consumers can roll back the previous select when a new one
     * supplants it.
     */
    private _lastInsertConfig;
    constructor(opts: {
        client: Client;
        view: View;
        tableName?: string;
        panel?: string;
        clientWasm: WebAssembly.Module;
        clientWorkerURL: URL;
        chartTag: string;
        maxCells: number;
        precompileShaders?: boolean;
        onZoomChanged?: (isDefault: boolean) => void;
        onPluginConfigDelta?: (fields: Record<string, string | number | boolean>) => void;
    });
    init(opts: {
        gl: HTMLCanvasElement;
        gridlines: HTMLCanvasElement;
        chrome: HTMLCanvasElement;
        facetConfig: FacetConfig;
        pluginConfig: PluginConfig;
        columnsConfig?: Record<string, any>;
        defaultChartType?: string;
        renderBlitMode: "blit" | "direct";
    }): Promise<void>;
    /**
     * Opens a session on the module-shared renderer `Worker`.
     */
    private _createHandle;
    setView(view: View): void;
    setColumnsConfig(cfg: Record<string, any>): void;
    setPluginConfig(cfg: PluginConfig): void;
    setBufferMaxCapacity(n: number): void;
    /**
     * Trigger a worker-side data fetch + render cycle. The worker
     * resolves all schema / row-count metadata against its own `View`
     * and `Table`, runs `view.with_typed_arrays`, and pipes the
     * resulting `ColumnDataMap` directly into `chartImpl.uploadAndRender`
     * — no host-side `Client`/`Table`/`View` await, no `postMessage` of
     * column buffers.
     *
     * The returned promise resolves when the worker replies with
     * `loadAndRenderAck`. Per the worker's "resolve on stale"
     * contract, a mid-flight cancellation (a newer `loadAndRender`
     * superseding this one) still acks — the host's awaiter just
     * resolves quietly. Calls issued after `destroy()` resolve
     * immediately (see `_allocPending`).
     */
    loadAndRender(opts: {
        viewerConfig: {
            group_by: string[];
            split_by: string[];
            columns: (string | null)[];
        };
        options?: {
            float32?: boolean;
        };
    }): Promise<void>;
    redraw(): void;
    /**
     * Silently clear the worker chart's selection state (pinned tooltip) —
     * no selection events are emitted; the worker echoes `dismissTooltip`
     * to drop the host-side pinned artifact. See `DeselectMsg`.
     */
    deselect(): void;
    /**
     * Resize the chart to the GL canvas's CURRENT CSS box and resolve
     * once the resized frame has PRESENTED (the worker's `resizeAck`) —
     * not at message-post, which would let callers proceed while the
     * old-dimensions bitmap is still on screen. Reactive geometry
     * changes only; anticipated ones go through {@link presize}.
     *
     * A measurement matching {@link _lastPostedSize} resolves immediately
     * WITHOUT a worker round trip: the worker has already rendered (or is
     * presenting) that exact frame, and re-posting would be a full
     * re-render of an identical bitmap.
     */
    resize(): Promise<void>;
    /**
     * Staged-present variant of {@link resize}: render at the given
     * TARGET canvas CSS box (no measurement — the caller supplies the
     * box the pending layout commit will produce), HOLDING the
     * resulting frame (and any others that arrive meanwhile) offscreen
     * instead of blitting, so nothing on screen changes. Resolves,
     * once the resized frame is staged, to a present closure: calling
     * it blits the latest staged frame and exits the hold — the host
     * runs it in the same task as its layout commit so geometry and
     * pixels land in one paint. On rejection (teardown) the hold is
     * released here, so every settle path either frees the display or
     * hands the caller the release.
     */
    presize(cssWidth: number, cssHeight: number): Promise<(() => void) | void>;
    private _postResize;
    private _presentStaged;
    clear(): void;
    invalidateTheme(): void;
    saveZoom(): Promise<void>;
    /**
     * Allocate a pending request slot of the given `kind`. Returns the
     * id (encoded into the outgoing `ControlMsg`) and a promise that
     * resolves / rejects when the matching reply arrives or
     * `destroy()` drains the table. Requests issued *after* `destroy()`
     * settle immediately with the same per-kind semantics as the drain.
     */
    private _allocPending;
    restoreZoom(state: any): void;
    allZoomsDefault(): boolean;
    resetAllZooms(): void;
    resetExpandedDomain(): void;
    /**
     * Request a PNG snapshot of the current frame. The worker flushes a
     * synchronous render across the GL + gridlines + chrome layers,
     * composites them into a single `OffscreenCanvas`, fills the theme
     * background, and replies with the `convertToBlob` result.
     */
    snapshotPng(): Promise<Blob>;
    /**
     * The `{ frame, ref }` of the mark at canvas-relative `(mx, my)`, or
     * `null` over nothing.
     */
    hitTest(mx: number, my: number): Promise<ChartHit | null>;
    forwardInteraction(event: InteractionEvent): void;
    destroy(): void;
    private _post;
    private _postRaw;
    private _handleRendererMsg;
    /**
     * Look up a pending request by id, verify the recorded kind
     * matches the inbound reply, resolve, and remove. Mismatches are
     * silently dropped — they would only fire if the worker echoed
     * the wrong kind for a given id, which would itself be a bug
     * worth catching at the worker side.
     */
    private _resolvePending;
    private _rejectPending;
    /**
     * Blit-mode handler: draw a renderer-emitted frame into the
     * visible 2D-context display canvas, then close the bitmap so its
     * GPU-backed surface is released. Resizes the visible canvas's
     * drawing buffer to the bitmap dimensions on first frame and
     * after any worker-side resize — the host doesn't directly
     * control GL canvas size in blit mode, so we follow whatever the
     * renderer emits.
     */
    private _drawFrameBitmap;
    /**
     * Dispatch a `CustomEvent` on the `<perspective-viewer>` ancestor
     * of this transport's GL canvas. Walks the parent chain so the
     * event bubbles from the viewer (matching where datagrid
     * dispatches its `perspective-click` / `perspective-global-filter`
     * events). No-op when the canvas is detached or no viewer ancestor
     * exists (test harnesses, snapshot mode).
     */
    private _dispatchOnViewer;
    /**
     * Lazily construct a `DomHostSink` rooted at the host GL canvas
     * (cursor mutations) and its parent (pinned-tooltip `<div>`).
     * Returns `null` if the canvas has been detached.
     */
    private _ensureHostSink;
}
