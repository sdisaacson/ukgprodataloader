import type { View } from "@perspective-dev/client";
import type { IPerspectiveViewerPlugin, PerspectiveHitTest, PluginStaticConfig } from "@perspective-dev/viewer";
import { ChartTypeConfig } from "./charts.ts";
import { type TileSourceSpec } from "../map/tile-source.ts";
/**
 * Register a raster XYZ tile provider at runtime. The provider joins
 * the bundled [map/tile-sources.json] entries in the settings panel's
 * `map_tile_provider` enum and resolves on any map chart from its next
 * config forward onward — the resolved spec rides every outgoing
 * `setPluginConfig` / `init` message alongside the config that names
 * it, so no separate registry-sync operation exists. Re-registering an
 * id replaces it (a changed template drops cached tiles via the
 * content-derived cache identity); a chart currently displaying that
 * id picks the replacement up on its next `restore()`. Throws
 * `TypeError` on a malformed spec. Returns the normalized spec.
 *
 * A key-gated provider is registered with the key embedded in its
 * `template` — keys never enter `plugin_config`, so they never appear
 * in `save()` output.
 */
export declare function registerTileSource(spec: unknown): TileSourceSpec;
export declare class HTMLPerspectiveViewerWebGLPluginElement extends HTMLElement implements IPerspectiveViewerPlugin {
    _chartType: ChartTypeConfig;
    private _initialized;
    private _glCanvas;
    private _gridlineCanvas;
    private _chromeCanvas;
    private _renderer;
    private _rendererPromise;
    private _rawEventForwarder;
    private _resetClickAbort;
    /**
     * Plugin-scoped global config. Seeded lazily from
     * `_effectiveDefaults()` (which folds
     * `_chartType.plugin_field_defaults` over `DEFAULT_PLUGIN_CONFIG`)
     * because base-class field initializers run before the subclass
     * `_chartType` assignment. `restore({ plugin_config })` merges
     * incoming values on top of the same effective defaults so fields
     * the host omits fall back to the chart-type default
     * (`include_zero = true` for Y Bar / Y Area / X Bar, `false`
     * elsewhere). Held on the element (not just inside the worker) so
     * a `_buildRenderer` triggered after a `restore` ships the
     * resolved values in the `InitMsg`.
     */
    private _pluginConfigStore;
    /**
     * Per-column config (`alt_axis`, `chart_type`, formats, …), held on
     * the element for the same reason as `_pluginConfigStore`: the host
     * calls `restore()` BEFORE the first draw builds the renderer, so
     * forwarding only to a live renderer silently drops the initial
     * `columns_config` — `_buildRenderer` ships it in the `InitMsg`
     * instead.
     */
    private _columnsConfig;
    private get _pluginConfig();
    private set _pluginConfig(value);
    private _effectiveDefaults;
    connectedCallback(): void;
    private _buildCanvasStack;
    private _clearCanvasStack;
    /**
     * Fires when the host (`<perspective-viewer>`) removes this plugin
     * from the DOM on chart-type switch — see
     * `renderer/activate.rs::remove_inactive_plugin`. Without this,
     * inactive plugin instances retain their `RendererTransport`
     * (worker + WebGL context + compiled shader programs) until the
     * entire viewer is torn down, so a user cycling all 12 chart kinds
     * holds 12 GL contexts per viewer and routinely exceeds the
     * browser's per-page context cap (~16) in workspaces.
     */
    disconnectedCallback(): void;
    /**
     * Lazy renderer construction. Memoizes the in-flight `init()`
     * promise so concurrent `draw()` calls during async setup await
     * the same initialization rather than racing.
     */
    private _ensureRenderer;
    /**
     * Capture raw DOM events on the GL canvas with `RawEventForwarder`
     * and post them over the control channel. The renderer dispatches
     * them through its own resolver + `applyWheel` / `applyPan` for
     * zoom/pan, and through `TooltipController` virtual dispatch for
     * hover/click; `zoomChanged` updates push back so the reset-zoom
     * button visibility tracks the renderer-side state.
     *
     * The `zoomChanged` callback was wired at `RendererTransport`
     * construction time; here we just attach the event forwarder and
     * the reset-button click handler.
     */
    private _setupInteraction;
    private _buildRenderer;
    /**
     * Select the GL presentation strategy for *all* chart-type plugins
     * in this renderer. Static + process-global: the value is shared by
     * every per-chart-type subclass, so it must be set once before the
     * charts that should use it build their renderers (a renderer reads
     * {@link BLIT_MODE} at construction in `_buildRenderer`; charts
     * already built keep their mode until torn down and rebuilt).
     *
     * - `"direct"` — each chart owns a GL context 1:1 with its visible
     *   canvas (lowest latency; bounded by the browser's ~16-context
     *   cap).
     * - `"blit"` — charts render off-screen and share a pool of GL
     *   contexts ([webgl/context-pool.ts]), so a page can exceed the cap.
     */
    static setBlitMode(mode: "direct" | "blit"): void;
    static registerTileSource(spec: unknown): TileSourceSpec;
    static tileSources(): readonly TileSourceSpec[];
    get_static_config(): PluginStaticConfig;
    column_config_schema(column_type: string, group: string | undefined, column_name: string, current_value: Record<string, unknown> | null, viewer_config?: {
        columns?: (string | null)[];
        group_by?: string[];
        split_by?: string[];
        group_rollup_mode?: string;
    }, plugin_config?: Record<string, unknown> | null, role?: "column" | "group_by" | "split_by"): {
        fields: (Record<string, unknown> & {
            kind: string;
        })[];
    };
    plugin_config_schema(_view_config?: {
        group_by?: string[];
        group_rollup_mode?: string;
    }, current_value?: Record<string, unknown> | null): {
        fields: (Record<string, unknown> & {
            kind: string;
        })[];
    };
    /**
     * Whether `config` (the viewer's stored `plugin_config`, or this chart's live one when absent) selects a ridge `facet_mode` this chart type offers.
     */
    private _isRidge;
    /**
     * Whether the host's command schema is scoped to `"chart-tooltip"`,
     * asked with an empty frame so no schema call runs.
     */
    private _hasTooltipCommandScope;
    private _resolvedTheme;
    private static readonly GRADIENT_PALETTE_FALLBACK_COUNT;
    private _themeSeriesPaletteHex;
    private _themeSeriesColorHex;
    private _themeSeriesColor;
    private _themeGradientStopsSpec;
    draw(view: View): Promise<void>;
    update(view: View): Promise<void>;
    /**
     * Shared body of `draw` / `update`. No re-entrancy guard: the host
     * serializes every rendering call (`draw`, `update`, `render`,
     * `resize`) and `delete` on its per-renderer draw lock, so this
     * method never overlaps itself or a teardown. The one exception —
     * an external DOM disconnect `delete()`ing the element mid-draw —
     * is absorbed by `RendererTransport`, whose post-`destroy()`
     * requests settle immediately instead of pending forever.
     */
    private _drawImpl;
    clear(): Promise<void>;
    resize(): Promise<void>;
    /**
     * OPTIONAL host presize protocol: render at the TARGET element box
     * `(width, height)` — the box the host's pending layout commit will
     * produce — holding the resulting frame offscreen, so nothing on
     * screen changes during the round-trip. Resolves, once the resized
     * frame is staged, to a present closure; the host calls it in the
     * same task as the layout commit, landing geometry and pixels in
     * one paint. Plugins without this method get the host's held
     * style-override presize path instead.
     */
    presize(width: number, height: number): Promise<(() => void) | void>;
    restyle(): void;
    /**
     * Clear any active selection state (pinned tooltip) WITHOUT emitting
     * selection events — the host calls this when a global filter
     * contributed by this panel's selection is removed from the global
     * filter bar, so the pin can't outlive the filter it produced. The
     * transport's `_lastInsertConfig` (remove-set memory) is deliberately
     * RETAINED so a subsequent selection still replaces any leftover
     * clauses rather than accumulating.
     */
    deselect(): Promise<void>;
    hit_test(x: number, y: number): Promise<PerspectiveHitTest | undefined>;
    render(view: View): Promise<Blob>;
    restore(config: any, columns_config?: Record<string, any>): void;
    delete(): void;
}
