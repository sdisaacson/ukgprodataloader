import { type PluginConfig } from "../charts/chart.ts";
import type { PlotRect } from "../layout/plot-layout.ts";
import type { InteractionEvent } from "../transport/protocol.ts";
/** Minimum legend width for any mode (drag clamp + config clamp). */
export declare const LEGEND_MIN_WIDTH = 48;
/** Maximum configurable legend width (further clamped to canvas/2). */
export declare const LEGEND_MAX_WIDTH = 512;
/** Minimum floating-panel height. */
export declare const LEGEND_MIN_HEIGHT = 48;
/** Floating-panel header strip height (title + move grip). */
export declare const LEGEND_HEADER_H = 18;
/** Entry row height shared by every swatch-list legend painter. */
export declare const LEGEND_LINE_HEIGHT = 18;
/**
 * Floating-frame chrome, as consumed from the panel box by
 * `paintFloatingLegendFrame`: `PAD_L` insets the content from the left
 * edge, `W` is the total width the frame takes, and `H` the total
 * height it takes BELOW the header (split evenly above/below). The
 * auto-size math is the frame's inverse, so both must read the same
 * constants — a drifted pair sizes a panel that clips its own last row.
 */
export declare const LEGEND_FRAME_PAD_L = 8;
export declare const LEGEND_FRAME_W = 12;
export declare const LEGEND_FRAME_H = 8;
/** Width the header title is laid out against: `box.width - PAD`. */
export declare const LEGEND_TITLE_PAD = 16;
/**
 * Entry-row chrome left of the label text: swatch (10) + gap (6).
 * Gradient legends substitute their own (bar 16 + gap 5).
 */
export declare const LEGEND_ENTRY_LEADING = 16;
/**
 * Sidebar gutter width when the sidebar legend is active: the
 * configured `legend_width_px`, or `legacy` (the chart family's
 * historical gutter constant) when the config is 0 (auto).
 */
export declare function legendSidebarWidth(cfg: PluginConfig, legacy: number): number;
/**
 * `legend_mode` with `"auto"` resolved away — the only form the
 * layout/paint/interaction paths consume. Painters record the resolved
 * mode in `setPainted`, so the controller's drag semantics follow it
 * with no separate resolution.
 */
export type ResolvedLegendMode = "sidebar" | "none" | "floating";
/**
 * `"auto"` resolves to `"floating"` when every legend entry fits the
 * DEFAULT floating panel (160 px ≈ header + 7 rows) without scrolling —
 * a compact overlay that frees the whole gutter — and to `"sidebar"`
 * otherwise, where a long list gets dedicated, scrollable space instead
 * of occluding the plot. Continuous gradient legends have no entry
 * list; callers pass `entryCount = 0` and they resolve to floating.
 */
export declare const AUTO_FLOATING_MAX_ROWS = 7;
export declare function resolveLegendMode(cfg: PluginConfig, entryCount: number): ResolvedLegendMode;
/**
 * Right-margin width a plot layout should reserve for the legend.
 * `legacy` is the family's historical `hasLegend` gutter (80 for
 * single-plot layouts, 96 for facet grids). Modes `"none"` and
 * `"floating"` collapse the gutter to the no-legend breathing margin —
 * the plot widens and the floating panel overlays it. `entryCount`
 * feeds the `"auto"` resolution ({@link resolveLegendMode}); pass the
 * same count the legend painter will enumerate.
 */
export declare function legendRightGutter(cfg: PluginConfig, hasLegend: boolean, legacy?: number, entryCount?: number): number;
/**
 * Tree-chart variant of {@link legendRightGutter}: trees reserve `0`
 * (fully flush cells) rather than a 16px breathing margin when no
 * sidebar legend is present.
 */
export declare function legendTreeGutter(cfg: PluginConfig, hasLegend: boolean, legacy: number, entryCount?: number): number;
/**
 * Content measurements a floating panel needs to size itself in
 * `legend_size_mode: "auto"`. Supplied by the call site (which owns the
 * chrome canvas and the label set) and consumed ONLY by that mode, so a
 * `"fixed"` panel — and every sidebar legend — pays nothing.
 */
export interface LegendAutoFit {
    /**
     * Entry rows the painter will enumerate. `0` marks a continuous
     * gradient legend, which has no row list and keeps the default
     * panel height.
     */
    entryCount: number;
    /**
     * Panel width in CSS px that fits the widest entry label AND the
     * header title, frame chrome included. Invoked at most once per
     * `floatingBox` call; see `legendAutoFit`.
     */
    boxWidth?: () => number;
}
/**
 * Cursor-zone classification for a point over the painted legend.
 * Sidebar legends expose only `resize-w` (their left edge) plus
 * `scrollbar` / `body`; floating panels add the E/S/SE handles and the
 * `move` grip (header strip — the body also moves, gated by
 * {@link MOVE_THRESHOLD} so entry clicks still land).
 */
export type LegendHitZone = "none" | "body" | "move" | "scrollbar" | "resize-w" | "resize-e" | "resize-s" | "resize-se";
/**
 * Frame snapshot the legend painters hand back after painting: the
 * panel's outer box, the scrollable content rect inside it, and the
 * full (unclipped) content height. Hit-testing and wheel/drag routing
 * all consult the LAST PAINTED geometry — between paints the on-screen
 * pixels are exactly this snapshot, so events resolve against what the
 * user actually sees.
 */
export interface PaintedLegend {
    mode: "sidebar" | "floating";
    box: PlotRect;
    content: PlotRect;
    contentHeight: number;
    /**
     * The resolved right-gutter width this frame (sidebar mode only).
     * The width-drag applies its delta to this — NOT to `box.width`,
     * which excludes the gutter's padding — so a drag that starts on
     * an auto-width (config 0) legend continues from the family's
     * legacy width without a jump.
     */
    sidebarGutter?: number;
}
/**
 * Per-event services the worker renderer supplies. The controller is
 * pure state — it never reaches into the chart or transport itself.
 */
export interface LegendEventCtx {
    /**
     * The chart's live plugin config. Drag gestures mutate the legend
     * fields on this object directly (the worker-local copy), so the
     * next paint lays out from the in-progress values; the persisted
     * delta is posted once at pointerup.
     */
    cfg: PluginConfig;
    cssWidth: number;
    cssHeight: number;
    /**
     * Visible toggleable entry rects (series legends). A floating-panel
     * click that lands on one passes through to the chart's own legend
     * click handler instead of being consumed.
     */
    legendRects: ReadonlyArray<{
        rect: PlotRect;
    }>;
    /**
     * Schedule a repaint. `relayout: true` when the gesture changed the
     * plot geometry (sidebar width) and a full GL pass is required;
     * `false` for chrome-only changes (scroll, floating move/resize).
     */
    repaint(relayout: boolean): void;
    /** Post a persisted config delta (pointerup, changed fields only). */
    postDelta(fields: Partial<PluginConfig>): void;
    setCursor(cursor: string): void;
    /** Dismiss any active plot hover (cursor entered the legend). */
    dispatchLeave(): void;
}
/**
 * Single owner of legend interaction state: last-painted geometry,
 * scroll offset, hover cursor, and the drag state machine. One
 * instance per chart (`AbstractChart._legend`); the worker renderer
 * consults {@link handleEvent} FIRST for every forwarded interaction
 * event, so legend gestures structurally preempt plot zoom / pan /
 * tooltip routing rather than racing them.
 *
 * The scroll offset is transient (never persisted); geometry fields
 * (`legend_size_mode`, `legend_width_px`, `legend_height_px`,
 * `legend_x`, `legend_y`) round-trip through `plugin_config`.
 */
export declare class LegendController {
    private _painted;
    private _scroll;
    private _drag;
    private _suppressClick;
    private _hoverInside;
    private _lastCursor;
    /**
     * Clamp and return the scroll offset for this frame. Painters call
     * this before drawing the entry window so the offset is always
     * valid against the CURRENT content/viewport pair (content can
     * shrink between frames — data updates, panel resizes).
     */
    clampScroll(viewHeight: number, contentHeight: number): number;
    /** Record this frame's painted geometry. */
    setPainted(p: PaintedLegend): void;
    /**
     * Record that no legend was painted this frame (mode `"none"`, or
     * no legend content). Kills every hit zone until the next paint.
     */
    clearPainted(): void;
    /**
     * Resolve the floating panel's outer box from config. Offsets are
     * normalized to the free span and measured from the
     * `legend_anchor` corner, so every `legend_x`/`legend_y` in [0, 1]
     * yields a fully on-canvas box at any canvas size.
     *
     * `fit` drives `legend_size_mode: "auto"` (see {@link LegendAutoFit});
     * omitting it in auto mode falls back to the fixed-mode defaults,
     * so a call site that cannot measure still paints a sane panel. The
     * canvas clamps apply to BOTH modes — an auto panel never grows
     * past half the canvas width or its full height, it scrolls
     * instead.
     */
    floatingBox(cfg: PluginConfig, cssWidth: number, cssHeight: number, fit?: LegendAutoFit): PlotRect;
    /**
     * Called by `setPluginConfig` BEFORE the incoming config replaces
     * the current one. A restore whose legend fields EQUAL the current
     * values is the persistence echo of a completed drag — a no-op
     * here, so scroll and any in-flight gesture survive. Different
     * values (the user typed in the settings form, or a restore raced
     * in) win unconditionally: any in-flight drag is cancelled.
     */
    reconcileConfig(prev: PluginConfig, next: PluginConfig): void;
    cancelGesture(): void;
    /**
     * Route one forwarded interaction event. Returns `true` when the
     * event was consumed (the caller must not forward it to zoom /
     * tooltip routing).
     */
    handleEvent(event: InteractionEvent, ctx: LegendEventCtx): boolean;
    /** Classify a canvas-CSS-px point against the last painted legend. */
    hitTest(mx: number, my: number): LegendHitZone;
    private _scrollable;
    private _inScrollbar;
    private _onWheel;
    private _onPointerDown;
    private _onPointerMove;
    private _onPointerUp;
    private _onDblClick;
    private _onClick;
    private _applyDrag;
    /**
     * First write of a resize gesture on an auto-sized floating panel:
     * switch it to `"fixed"`. Without this the gesture would be inert —
     * the next paint recomputes the content size and discards it.
     *
     * BOTH dimensions are seeded from the box on screen, not just the
     * dragged one: the saved `legend_width_px` / `legend_height_px` are
     * whatever the panel had before it went auto, so adopting them
     * wholesale would jump the edge the user is NOT dragging.
     */
    private _freezeAutoSize;
    /** Bottom-edge resize: new height with the top edge held fixed. */
    private _applySouthResize;
    private _writeAnchoredPos;
    private _setScroll;
    private static _cursorFor;
    private _setCursor;
}
