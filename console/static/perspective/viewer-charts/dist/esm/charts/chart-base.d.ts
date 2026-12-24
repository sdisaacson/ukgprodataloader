import type { View } from "@perspective-dev/client";
import type { DateFormatModifiers } from "@perspective-dev/viewer";
import type { ColumnDataMap } from "../data/view-reader.ts";
import { LazyRowFetcher } from "../data/lazy-row.ts";
import type { WebGLContextManager } from "../webgl/context-manager.ts";
import { ZoomController, type ZoomConfig } from "../interaction/zoom-controller.ts";
import { type ChartImplementation, type FacetConfig, type PluginConfig } from "./chart.ts";
import { TooltipController, type HostSink, type TooltipCallbacks } from "../interaction/tooltip-controller.ts";
import { LegendController } from "../interaction/legend-controller.ts";
import type { ChartHit, ClickTarget, PerspectiveClickDetail } from "../event-detail.ts";
import type { ViewConfig } from "@perspective-dev/client";
import { type Theme } from "../theme/theme.ts";
/**
 * Base class for WebGL chart implementations. Owns the common lifecycle
 * plumbing (canvas wiring, viewer config setters, tooltip controller)
 * so each concrete chart only implements data pipeline, rendering, and
 * destruction hooks.
 *
 * ## Frame lifecycle (three phases)
 *
 * Every render of a chart passes through three phases:
 *
 * 1. `uploadAndRender(glManager, columns, startRow, endRow)`.
 *    Driven by the plugin wrapper once per data chunk. The subclass
 *    runs its build pipeline (axis/series resolution, record
 *    generation, domain accumulation) and pushes typed-array results
 *    into GPU buffers via `glManager.bufferPool`. Most charts also
 *    compile their shaders lazily here on first call.
 *
 * 2. `requestRender(glManager)` — single entrypoint for triggering a
 *    paint. Routes through the module-level scheduler
 *    ([render/scheduler.ts]) which coalesces by glManager and runs
 *    `_fullRender` + `awaitGpuFence` + `endFrame` on the next RAF.
 *    Concurrent requests collapse to one `_fullRender` per frame and
 *    fence waits across charts run in parallel, so per-chart latency
 *    is bounded by that chart's own GPU work.
 *
 * 3. `_fullRender(glManager)` — the subclass implements its own draw
 *    loop: resolve visible domains from the zoom controller, build
 *    projection matrices, call into its glyph draw helpers, and paint
 *    the chrome overlay (axes, legend, tooltip).
 *
 * `destroy()` is called by the plugin wrapper on teardown. It detaches
 * tooltip listeners, then invokes the subclass's `destroyInternal()`
 * to free chart-specific GL resources.
 *
 * ## What subclasses implement
 *   - `uploadAndRender` — phase 1; ends by `await this.requestRender(glManager)`.
 *   - `tooltipCallbacks()` — return chart-specific hover/click handlers.
 *   - `_fullRender` — phase 3; must be safe to call with no data
 *     (subclass guards on its own state machine — empty trees, missing
 *     programs, etc — and returns early without touching GL).
 *   - `destroyInternal` — release chart-specific resources.
 *
 * `getZoomConfig()` is an optional override; default = both axes
 * zoom-unlocked. See {@link ZoomConfig}.
 */
export declare abstract class AbstractChart implements ChartImplementation {
    _glManager: WebGLContextManager | null;
    _gridlineCanvas: HTMLCanvasElement | OffscreenCanvas | null;
    _chromeCanvas: HTMLCanvasElement | OffscreenCanvas | null;
    _overlayPresenter: (() => void) | null;
    /**
     * 2D-canvas draw closures collected during `_fullRender` (the GL
     * pass) and flushed by {@link _flush2D} *after* the scheduler's
     * `awaitGpuFence`. Deferring the gridline/chrome draws past the GPU
     * fence stops the 2D placeholder canvases from pushing a resized
     * frame to the compositor a frame ahead of the GL present — the
     * visible GL/2D misalignment on resize.
     *
     * Renderers wrap their 2D drawing in {@link _defer2D}; the closures
     * capture the exact per-frame locals (layout, ticks, theme) so no
     * state needs to be recomputed or replayed from cache at flush time.
     * Reset at the start of every GL pass (see {@link requestRender} /
     * {@link renderFrameSync}) so a `_fullRender` that throws mid-way
     * can't leak stale closures into the next frame.
     */
    _deferred2D: Array<() => void>;
    /**
     * Host-supplied CSS-variable map. The host snapshots its DOM via
     * `snapshotThemeVars(el)` and ships it over the control channel;
     * the chart decodes via `resolveThemeFromVars` lazily in
     * `_resolveTheme()`. The chart never reads the DOM itself (it
     * always runs inside `WorkerRenderer`, possibly off-thread).
     */
    _themeVars: Record<string, string>;
    _zoomController: ZoomController | null;
    /**
     * Per-facet zoom controllers. Populated when `zoom_mode ===
     * "independent"` and the chart enters faceted mode; each facet's
     * render path reads its own viewport from the matching entry.
     *
     * Shared-zoom mode leaves this empty; `_zoomController` is the
     * single domain used for every facet.
     */
    _facetZoomControllers: ZoomController[];
    _columnSlots: (string | null)[];
    _groupBy: string[];
    _splitBy: string[];
    _columnTypes: Record<string, string>;
    /**
     * Effective shared-axis flags for the most recent faceted frame.
     * Derived per-frame from `_facetConfig.shared_x_axis` /
     * `shared_y_axis` and `zoom_mode` via
     * {@link computeEffectiveFacetFlags} — independent-zoom mode forces
     * both off because an outer axis band has no single domain it could
     * display. Stored here (rather than mutated back onto
     * `_facetConfig`) so the user's configured shared-axis preferences
     * survive a "shared → independent → shared" round-trip. Read by
     * chrome-overlay code (e.g. `renderFacetedChromeOverlay`,
     * `renderFacetedHeatmapChromeOverlay`) after the main render pass
     * sets them.
     */
    _lastEffectiveSharedX: boolean;
    _lastEffectiveSharedY: boolean;
    /**
     * Source-column types for `group_by` columns — sourced from
     * `table.schema()` (plain columns) merged with `view.expression_schema()`
     * (expression-typed group_bys). Distinct from `_columnTypes` (which
     * is the post-aggregation `view.schema()` map): the level-type
     * lookup for `__ROW_PATH_N__` columns must use the unaggregated
     * type, since `view.schema()` doesn't key these synthetic columns.
     */
    _groupByTypes: Record<string, string>;
    _columnsConfig: Record<string, any>;
    /**
     * Pre-compiled per-column value formatters, keyed by the **source**
     * column name (synthetic split-by paths are normalized via
     * `source_column`). Rebuilt by `setColumnsConfig` from the active
     * plugin's `column_config_schema` output, then consulted by axis /
     * tooltip / legend paths via {@link getColumnFormatter}.
     *
     * `undefined` means "no configured formatter for this column" — the
     * caller falls back to the chart's hand-rolled tick formatter.
     */
    _columnFormatters: Map<string, (v: number) => string>;
    /**
     * Per-column `timeZone`/`hour12` of a datetime `date_format` that sets
     * no display fields, which adaptive axis labels apply.
     */
    _columnDateModifiers: Map<string, DateFormatModifiers>;
    /** Per-column value formatters for those same columns. */
    _columnValueFormatters: Map<string, (v: number) => string>;
    _defaultChartType: string | undefined;
    _facetConfig: FacetConfig;
    /**
     * Plugin-scoped global configuration. Updated by `setPluginConfig`
     * (driven from the host's `plugin.restore()`) and read by render-
     * path glyphs (`line_width_px`, `point_size_px`, etc.) and by the
     * build pipelines (`auto_alt_y_axis`, `band_inner_frac`,
     * `bar_inner_pad`, `group_pad`). Defaults preserve the previous
     * compile-time constants so first-frame rendering before `restore()`
     * matches the pre-refactor output.
     */
    _pluginConfig: PluginConfig;
    _legend: LegendController;
    _tooltip: TooltipController;
    /**
     * Reference to the active host sink, captured in {@link attachTooltip}.
     * Used to emit `perspective-click` / `perspective-global-filter` user
     * events back to the host. Distinct from `_tooltip._host` to avoid
     * reaching into the tooltip controller's internals.
     */
    _hostSink: HostSink | null;
    /**
     * Promise chain that serializes user-event emissions so a rapid
     * pin → unpin sequence stays in order even when `buildClickDetail`
     * awaits `_lazyRows.fetchRow`. Without the queue, click 1's async
     * row fetch could resolve AFTER click 2's synchronous `emitUnselect`
     * — flipping the host's observed event order. All emit helpers
     * (`emitClickAndSelect`, `emitUserClick`, `emitUserSelect`,
     * `emitUnselect`) chain through this.
     */
    _emitQueue: Promise<void>;
    /**
     * Cached resolved theme — populated on first `_resolveTheme()` call,
     * cleared by `invalidateTheme()` (driven from `plugin.restyle()`)
     * and by `setColumnsConfig` (per-column color overrides patch the
     * resolved theme). `getComputedStyle` / `getPropertyValue` reads
     * cost ~100µs each; zoom/hover dispatch redraws at 60Hz so we
     * resolve once and reuse.
     */
    _theme: Theme | null;
    _themeColorColumn: string | null;
    /**
     * On-demand single-row fetcher used by lazy tooltip column
     * lookups. Reset on every `setView` call; subclasses read
     * `_lazyRows.fetchRow(rowIdx)` from their hover/pin paths and
     * compare a captured serial against the current hovered/pinned
     * state at resolution time, so stale fetches never paint.
     *
     * Can be `null` on chart types that don't surface the View
     * (unit-tested charts) or before the first `draw`.
     */
    _lazyRows: LazyRowFetcher | null;
    setGridlineCanvas(canvas: HTMLCanvasElement | OffscreenCanvas): void;
    setChromeCanvas(canvas: HTMLCanvasElement | OffscreenCanvas): void;
    setOverlayPresenter(cb: () => void): void;
    /**
     * Present a chrome-overlay repaint that ran outside the scheduler's
     * frame chain.
     */
    presentOverlay(): void;
    setTheme(vars: Record<string, string>): void;
    setZoomController(zc: ZoomController): void;
    /**
     * Resolve the zoom controller that owns facet `idx`. In shared-zoom
     * mode (default) this is always the chart's single `_zoomController`.
     * In independent-zoom mode the router provisions one controller per
     * facet; this returns the matching entry, allocating on demand so
     * the render path never has to check `zoom_mode` itself.
     */
    getZoomControllerForFacet(idx: number): ZoomController | null;
    /**
     * Derive the effective shared-X / shared-Y flags for the current
     * frame and stamp them onto `_lastEffectiveSharedX/Y` for downstream
     * chrome-overlay code to consume. Independent-zoom mode forces both
     * shared flags off — the outer axis band cannot display per-cell
     * viewports — without mutating the user's stored `_facetConfig`.
     *
     * Returns `{ independentZoom, effectiveSharedX, effectiveSharedY }`
     * for callers that need the values immediately (e.g. to pass
     * `xAxis: "outer" | "cell"` into `buildFacetGrid`).
     */
    computeEffectiveFacetFlags(): {
        independentZoom: boolean;
        effectiveSharedX: boolean;
        effectiveSharedY: boolean;
    };
    /**
     * Wire every active zoom controller's layout pointer for the
     * supplied facet cells. In shared-zoom mode every
     * `getZoomControllerForFacet(i)` returns the same `_zoomController`,
     * so iterating past the first cell would just re-write the same
     * pointer — `break`-on-shared keeps the cost O(1) and avoids the
     * subtle bug where every facet's `updateLayout` overwrites the
     * previous one with the last cell's layout.
     */
    syncFacetZoomLayouts(cells: ReadonlyArray<{
        layout: import("../layout/plot-layout.ts").PlotLayout;
    }>): void;
    /**
     * Set base domain on every zoom controller owned by this chart.
     */
    setZoomBaseDomain(xMin: number, xMax: number, yMin: number, yMax: number): void;
    /**
     * Zoom-controller config for this chart type. Subclasses override to
     * pin an axis (e.g. bar charts pin the categorical axis). Default:
     * both axes freely zoomable.
     */
    protected getZoomConfig(): ZoomConfig;
    setColumnSlots(slots: (string | null)[]): void;
    setViewPivots(groupBy: string[], splitBy: string[]): void;
    setColumnTypes(schema: Record<string, string>): void;
    /**
     * Clear any `domain_mode: "expand"` accumulator state. Driven by
     * `plugin.draw()` (a fresh `draw` always indicates a view-level
     * change — viewer config, filters, sorts, etc. — that invalidates
     * the previously-accumulated extent) and by the worker's
     * `resetAllZooms` path (user clicked "Reset Zoom"). `plugin.update()`
     * deliberately does *not* call this — same view, more data, the
     * accumulator should keep growing. No-op on the base; chart
     * families that hold accumulator fields override.
     */
    resetExpandedDomain(): void;
    setGroupByTypes(schema: Record<string, string>): void;
    setColumnsConfig(cfg: Record<string, any>): void;
    /**
     * Rebuild {@link _columnFormatters} from `_columnsConfig` +
     * `_columnTypes` / `_groupByTypes`. Called from `setColumnsConfig`,
     * `setColumnTypes` and `setGroupByTypes` since the config and types
     * can arrive in any order. Idempotent.
     */
    private _rebuildColumnFormatters;
    private _compileColumnFormatter;
    /**
     * Returns the formatter for `columnName` if one has been configured
     * (via `column_config_schema` + the user's sidebar choices), else a
     * type-appropriate fallback for the chart context.
     *
     * @param columnName May be a synthetic split-by path
     *   (`<split_val>|...|<source_col>`); the source column is recovered
     *   internally before lookup.
     * @param context `"tick"` returns `undefined` when no per-column
     *   formatter is configured, so the receiving axis renderer can
     *   apply its own step-aware default (adaptive date precision from
     *   tick spacing, K/M/B suffixes for numerics). `"value"` returns
     *   a precise `Intl.NumberFormat` / `Intl.DateTimeFormat` fallback —
     *   appropriate for tooltips, legends, overlays where the caller
     *   invokes the formatter directly and needs a guaranteed function.
     */
    getColumnFormatter(columnName: string | null | undefined, context: "tick"): ((v: number) => string) | undefined;
    getColumnFormatter(columnName: string | null | undefined, context?: "value"): (v: number) => string;
    /**
     * The `timeZone`/`hour12` adaptive labels for `columnName` apply, when
     * its `date_format` sets only those.
     */
    getDateModifiers(columnName: string | null | undefined): DateFormatModifiers | undefined;
    setDefaultChartType(chartType: string): void;
    setFacetConfig(cfg: FacetConfig): void;
    /**
     * Apply plugin-scoped global config. Stores `cfg` for later reads
     * and mirrors the overlapping fields onto adjacent state so deep
     * render code keeps reading the single struct it already does:
     *
     *  - `facet_mode` / `facet_zoom_mode` sync into `_facetConfig` so
     *    `cartesian-render.ts` (and the treemap/sunburst grid checks)
     *    keep working unchanged.
     *  - `series_zoom_mode` toggles the `_autoFitValue` flag declared
     *    on `CategoricalYChart` ("dynamic" = refit on zoom, "fixed" =
     *    pinned to full extent). Harmless write on charts that don't
     *    expose the field.
     *
     * Render-path uniform fields (`line_width_px`, `point_size_px`,
     * `wick_width_px`, `ohlc_line_width_px`) are read directly from
     * `_pluginConfig` by their respective glyphs on each draw — no
     * sync needed. Build-time fields (`auto_alt_y_axis`,
     * `band_inner_frac`, `bar_inner_pad`, `group_pad`, `line_shape`) are read by
     * the pipeline inputs in `uploadAndRender`; they take effect on next
     * data load.
     */
    setPluginConfig(cfg: PluginConfig): void;
    protected colorScaleColumn(): string | null;
    /**
     * Lazily decode the host-supplied theme vars, then patch in any
     * per-column color-scale override for `colorScaleColumn()`.
     * Subsequent calls hit the cache until `invalidateTheme()` /
     * `setColumnsConfig` clears it or the color column changes.
     * Render-path callers should always read theme values through this
     * method so the parsed `Theme` (gradient stops, palette, etc.)
     * amortizes across an entire frame.
     */
    _resolveTheme(): Theme;
    /**
     * Drop the cached theme so the next `_resolveTheme()` call re-decodes
     * from `_themeVars`. Wired to `plugin.restyle()` — the host pushes
     * a fresh var snapshot before invalidating.
     */
    invalidateTheme(): void;
    /**
     * Install a new view for lazy row fetches. Disposes any prior
     * fetcher and dismisses the pinned tooltip — the prior pinned
     * row index has no guaranteed correspondence in the new view
     * (pivot / filter / sort changes can all reshuffle rows).
     */
    setView(view: View): void;
    /**
     * Re-pin the active tooltip against the build an upload just produced,
     * dismissing it (with an unselect) only when its mark is gone; a chart
     * whose build clears its hover re-derives it before its own render.
     */
    refreshInteraction(): void;
    /**
     * Re-pin the active tooltip against the current build, returning
     * `false` when its mark no longer exists.
     */
    protected repin(): boolean;
    /**
     * Silently dismiss any pinned tooltip (the chart's selection visual)
     * WITHOUT emitting `perspective-global-filter` — unlike the `setView`
     * implicit dismiss above, the HOST initiated this (its global filter
     * bar removed the clause this selection contributed), so an unselect
     * emit would double-mutate the host's filter set.
     * `TooltipController.dismiss()` posts the host-side pin teardown but
     * never fires `onUnpin` (that emit belongs to `dispatchClick`'s
     * click-to-unpin gesture), so this is emit-free by construction.
     */
    deselect(): void;
    /**
     * Build the chart-specific {@link TooltipCallbacks} object — the
     * `onHover` / `onLeave` / `onClickPre` / `onPin` / `onDblClick`
     * surface that mediates between the cursor and chart state.
     * Subclasses override this; the base returns a no-op pair.
     */
    protected tooltipCallbacks(): TooltipCallbacks;
    /**
     * Wire the chart's `TooltipController` for virtual-dispatch
     * `InteractionEvent`s forwarded from the host, and install the
     * host sink that materializes pinned tooltips and cursor changes
     * host-side.
     */
    attachTooltip(host: HostSink): void;
    /**
     * Build a `PerspectiveClickDetail` payload from a per-family
     * resolved click target. Fetches the source-view row via
     * `_lazyRows` (returns `row: {}` if the row can't be resolved —
     * e.g., aggregate / density cells), and concatenates the
     * `group_by` and `split_by` pivot values into a
     * `viewer.restore({ filter })`-shaped patch.
     *
     * Mirrors the filter-building logic in datagrid's
     * `getCellConfig` ([packages/viewer-datagrid/src/ts/get_cell_config.ts]),
     * but operates on `AbstractChart` state rather than a `DatagridModel`.
     */
    buildClickDetail(target: ClickTarget): Promise<PerspectiveClickDetail>;
    /**
     * The click target under canvas point `(mx, my)`, or `null` when there
     * is none.
     */
    clickTargetAt(_mx: number, _my: number): ClickTarget | null;
    /**
     * The `{ frame, ref }` of the mark under canvas point `(mx, my)`, or
     * `null` when there is none; no row fetch runs.
     */
    resolveHit(mx: number, my: number): Promise<ChartHit | null>;
    /**
     * Forward a `perspective-click` to the host. No-op when the chart
     * has not been wired to a host sink (e.g., unit-tested charts).
     * Synchronous; callers needing ordering with async emits should
     * chain through `_emitQueue`.
     */
    emitUserClick(detail: PerspectiveClickDetail): void;
    /**
     * Forward a `perspective-global-filter` to the host. The host
     * transport materializes a `PerspectiveSelectDetail` from this plus
     * its cached previous-insert config and dispatches. Synchronous.
     */
    emitUserSelect(args: {
        selected: boolean;
        row: Record<string, unknown>;
        column_names: string[];
        insertConfig: Partial<ViewConfig>;
    }): void;
    /**
     * Convenience: fire both `perspective-click` and
     * `perspective-global-filter` (`selected: true`) from a resolved
     * click target. Used by chart families where every click both
     * "selects" and "filters" (series, heatmap, candlestick, scatter,
     * treemap-leaf, etc.). Treemap branch / breadcrumb gestures use
     * the lower-level helpers directly.
     *
     * Chains through `_emitQueue` so the row-fetch await can't reorder
     * this emit behind a follow-up `emitUnselect`.
     */
    emitClickAndSelect(target: ClickTarget): Promise<void>;
    /**
     * Fire a `perspective-global-filter` with `selected: false`. Used
     * by treemap / sunburst breadcrumb navigation and by chart-base's
     * own `setView` when a view change implicitly dismisses any active
     * pin. Chains through `_emitQueue` so it lands AFTER any in-flight
     * `emitClickAndSelect`.
     */
    emitUnselect(args?: {
        row?: Record<string, unknown>;
        column_names?: string[];
    }): void;
    /**
     * Public coalesced render. Routes through the module-level
     * scheduler so concurrent calls collapse to one `_fullRender` per
     * RAF and the host blitter receives one bitmap per frame. The
     * returned promise resolves after this chart's `awaitGpuFence` +
     * `render2D` + `endFrame` chain — independent of other charts in the
     * same RAF, which run their fence waits in parallel.
     *
     * `_fullRender` submits the GL commands and stashes the frame's 2D
     * draws (gridlines + chrome) via {@link _defer2D}; the scheduler
     * flushes them with {@link _flush2D} *after* the GPU fence, so the
     * 2D canvases don't present ahead of the GL frame. The GL pass
     * resets `_deferred2D` first so a mid-pass throw can't leak stale
     * closures into the next frame.
     *
     * Every render-triggering caller — upload chunks, zoom / pan,
     * resize, theme invalidation, host-driven redraws — calls this.
     * The only sanctioned bypass is `snapshotPng`, which uses
     * {@link renderFrameSync} to keep the GL backbuffer intact for
     * `gl.readPixels`.
     */
    requestRender(glManager: WebGLContextManager): Promise<void>;
    /**
     * Queue a 2D-canvas draw (gridline or chrome) to run after the
     * GPU fence. Called from the chart renderers in place of drawing to
     * the gridline/chrome canvases inline during the GL pass. See
     * {@link _deferred2D}.
     */
    _defer2D(fn: () => void): void;
    /**
     * Run and clear the queued 2D-canvas draws. Invoked by the scheduler
     * after `awaitGpuFence` (Phase 2), and by {@link renderFrameSync}.
     */
    _flush2D(): void;
    /**
     * Synchronous full frame (GL + 2D) for the `snapshotPng` bypass,
     * which sits outside the scheduler and needs the gridline/chrome
     * canvases painted before it composites them. Resets the deferred
     * queue, runs the GL pass, then flushes the 2D draws immediately
     * (no fence split — a snapshot isn't presented to the compositor).
     */
    renderFrameSync(glManager: WebGLContextManager): void;
    destroy(): void;
    abstract uploadAndRender(glManager: WebGLContextManager, columns: ColumnDataMap, startRow: number, endRow: number): Promise<void>;
    abstract _fullRender(glManager: WebGLContextManager): void;
    /**
     * Release chart-specific GL/CPU resources. `destroy` calls this.
     */
    protected abstract destroyInternal(): void;
}
