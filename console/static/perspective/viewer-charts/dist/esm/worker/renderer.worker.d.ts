import "./boot";
import type { Client, Table, View } from "@perspective-dev/client";
import { WebGLContextManager } from "../webgl/context-manager.ts";
import { ChartImplementation, type PluginConfig } from "../charts/chart.ts";
import { ZoomController } from "../interaction/zoom-controller.ts";
import type { InitMsg, InteractionEvent, LoadAndRenderMsg, WorkerMsg } from "../transport/protocol.ts";
import { type TileSourceSpec } from "../map/tile-source.ts";
export declare class WorkerRenderer {
    chartImpl: ChartImplementation;
    glManager: WebGLContextManager;
    zoomController: ZoomController | null;
    gridlines: OffscreenCanvas;
    chrome: OffscreenCanvas;
    cssWidth: number;
    cssHeight: number;
    dpr: number;
    /**
     * Blit-mode compose surface: gridlines + GL frame + chrome are
     * drawn here each `endFrame` and shipped as ONE `ImageBitmap`, so
     * every layer rides the host's staged-present hold (see
     * `InitMsg.gridlinesCanvas`). `null` in direct mode.
     */
    private _composeCanvas;
    private _composeCtx;
    private _lastPlot;
    private _frameSerial;
    private _overlayPresentQueued;
    client: Client;
    view: View;
    /**
     * Source `Table` opened once at bootstrap from the host-supplied
     * `tableName`. Used by `loadAndRender` to fetch the source schema
     * for group-by level types — the worker resolves it itself so the
     * host's render path makes zero `Client`/`Table`/`View` awaits.
     * Null when the host had no table loaded at init time.
     */
    table: Table | null;
    controlPort: MessagePort;
    /**
     * Monotonic counter bumped by every `loadAndRender` entry. Captured
     * locally as `myGen` and re-checked after each await — a stale
     * value means a newer call has superseded this one and we must
     * bail (throwing inside the `with_typed_arrays` callback so the
     * wasm Arrow buffer release runs cleanly).
     */
    private _renderGen;
    /**
     * Active drag state. `pointerdown` resolves a target via the
     * facet grid and stores it; `pointermove` consults this until
     * `pointerup` clears it. Pointer capture itself is host-side.
     */
    private _dragTarget;
    private _lastDragX;
    private _lastDragY;
    constructor(msg: InitMsg, client: Client, view: View, table: Table | null, controlPort: MessagePort, ImplClass: new () => ChartImplementation);
    setViewByName(name: string): void;
    /**
     * Registry write precedes the config apply — `cfg` may name the
     * spec riding alongside it (see `SetPluginConfigMsg.tileSource`),
     * and a replaced template must be registered first so the map
     * chart's rebind sees the new content-derived cache id.
     */
    setPluginConfig(cfg: PluginConfig, tileSource?: TileSourceSpec): void;
    /**
     * Full data-fetch + render pipeline. Owns every `Client`/`Table`/
     * `View` await on the render path:
     *
     *  1. Resolve metadata (`view.num_rows`, `view.schema`,
     *     `view.expression_schema`, `table.schema`) in parallel.
     *  2. Apply schema + viewer-config to the chart impl (replaces the
     *     individual `setColumnTypes` / `setGroupByTypes` /
     *     `setViewPivots` / `setColumnSlots` setters that used to
     *     stream from the host).
     *  3. Compute `totalRows` from `bufferPool.maxCapacity / numCols`
     *     and grow the buffer pool to fit.
     *  4. Run `view.with_typed_arrays`; the inner callback hands the
     *     resulting `ColumnDataMap` straight to
     *     `chartImpl.uploadAndRender` — no `postMessage`, no transfer.
     *
     * Mid-flight cancellation: each entry bumps `_renderGen` and
     * captures `myGen`. After the metadata await we re-check; if a
     * newer call has superseded this one, ack-and-return so the host
     * promise resolves cleanly. Inside the `with_typed_arrays`
     * callback the same check throws `StaleGenerationError` so the
     * wasm Arrow buffer release path runs (callback's promise must
     * reject for `with_typed_arrays` to unwind) before the next call
     * proceeds — caught and swallowed here.
     *
     * Always sends `loadAndRenderAck` (even on stale drop) per the
     * "resolve on stale" host contract.
     */
    loadAndRender(msg: LoadAndRenderMsg): Promise<void>;
    redraw(): void;
    /**
     * `redraw`, acked to the host AFTER the frame's present completes —
     * the reply backing the viewer's presize contract (`ResizeAckMsg`):
     * `plugin.resize()` must not resolve until the resized frame is
     * actually on screen. A resize landing mid-present defers its
     * canvas mutation (`deferIfDraining`), but the redraw's own frame
     * applies pending dimensions in `beginFrame`, so the present this
     * awaits IS at the new size. Always acks — a failed present or a
     * torn-down chart resolves the host's await rather than stranding
     * it (completion, not success, is the contract).
     */
    redrawAck(msgId: number): void;
    resize(cssWidth: number, cssHeight: number, dpr: number): void;
    clear(): void;
    saveZoom(): any;
    restoreZoom(state: any): void;
    allZoomsDefault(): boolean;
    resetAllZooms(): void;
    resetExpandedDomain(): void;
    /**
     * Hit-test the cursor against the chart's facet grid (in faceted
     * mode) or its current layout (single-plot). The worker owns the
     * facet grid and controllers, so the resolution runs here.
     */
    private _resolveTarget;
    /**
     * Legend-first interaction routing. The chart's `LegendController`
     * sees every forwarded event BEFORE the zoom / tooltip paths, so
     * legend gestures (scroll, width drag, floating move / resize)
     * structurally preempt plot pan / zoom / hover — a wheel over the
     * legend can never zoom the plot under it, and a floating-panel
     * drag can never start a pan.
     */
    private _legendInteraction;
    onInteraction(event: InteractionEvent): void;
    private _routeInteraction;
    /**
     * Read the chart impl's `TooltipController`. Charts that don't use
     * one (no `attachTooltip` override) yield `null` and the
     * mouse-event branches fall through.
     */
    private _tooltip;
    /**
     * Blit-mode frame composite: draw the gridlines (bottom), the GL
     * plot bitmap (middle) and the chrome/axes (top) into the compose
     * surface and transfer the result — the single `ImageBitmap` the
     * host blits, and the unit the staged-present hold stages. Runs in
     * `endFrame`, which the scheduler orders after `render2D`'s 2D
     * flush, so both layers hold this frame's content.
     *
     * A layer whose buffer differs from the plot's dimensions is
     * skipped rather than scaled: its content is a stale-sized frame
     * mid-resize (the 2D draws re-size their canvas to `css × dpr` on
     * the next flush), and scaling it would re-introduce exactly the
     * warp this composite exists to prevent.
     */
    private _composeFrame;
    private _presentOverlay;
    /**
     * Composite the three layers into a single PNG `Blob`.
     */
    snapshotPng(): Promise<Blob>;
    destroy(): void;
    post(msg: WorkerMsg, transfer?: Transferable[]): void;
}
