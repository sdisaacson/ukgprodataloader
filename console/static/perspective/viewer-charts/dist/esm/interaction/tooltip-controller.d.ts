import type { Canvas2D } from "../charts/canvas-types.ts";
import type { PlotLayout } from "../layout/plot-layout.ts";
import type { Theme } from "../theme/theme.ts";
import type { ChartHit } from "../event-detail.ts";
import { type TooltipContent, type TooltipStyle } from "./tooltip-grid.ts";
export interface CssBounds {
    cssWidth: number;
    cssHeight: number;
}
export interface TooltipCallbacks {
    /**
     * RAF-throttled mouse position in CSS pixels, relative to the GL
     * canvas.
     */
    onHover(mx: number, my: number): void;
    /**
     * Fires on mouseleave; skipped while a pinned tooltip is active.
     */
    onLeave(): void;
    /**
     * Fires on click with mouse position.
     */
    onClickPre?(mx: number, my: number): boolean;
    /**
     * Fires when a click should pin the current hover target.
     */
    onPin?(mx: number, my: number): void;
    /**
     * Fires on dblclick (treemap drill-up gesture).
     */
    onDblClick?(mx: number, my: number): void;
    /**
     * Fires when an active pin is dismissed by a click.
     */
    onUnpin?(): void;
}
export interface RenderTooltipOptions {
    crosshair?: boolean;
    highlightRadius?: number;
    maxColumnPx?: number;
    opacity?: number;
}
/**
 * Side-channel from the chart back to the host's DOM.
 */
export interface HostSink {
    pin(grid: TooltipContent, pos: {
        px: number;
        py: number;
    }, bounds: CssBounds, style?: TooltipStyle, hit?: ChartHit): void;
    dismiss(): void;
    setCursor(cursor: string): void;
    emitUserClick?(detail: UserClickPayload): void;
    emitUserSelect?(payload: UserSelectPayload): void;
}
export interface UserClickPayload {
    row: Record<string, unknown>;
    column_names: string[];
    config: {
        filter?: unknown[];
    };
}
export interface UserSelectPayload {
    selected: boolean;
    row: Record<string, unknown>;
    column_names: string[];
    insertConfig: {
        filter?: unknown[];
    };
}
/**
 * Owns the hover/click/dblclick state machine and the pinned-tooltip
 * lifecycle.
 */
export declare class TooltipController {
    private _callbacks;
    private _hoverRAFId;
    private _hoverTimeoutId;
    private _host;
    private _pinned;
    /** The chart's mark resolver, run at the click that starts a pin. */
    hitAt: ((mx: number, my: number) => ChartHit | null) | null;
    /** The hit of the last pin-starting click, which its pin consumes. */
    private _pendingHit;
    /** The last hovered canvas point, cleared when the pointer leaves. */
    private _lastPointer;
    get isPinned(): boolean;
    /**
     * Replace the active host sink.
     */
    setHost(sink: HostSink): void;
    /**
     * Forward a cursor change to the host.
     */
    setCursor(cursor: string): void;
    /**
     * Install the chart's tooltip callbacks.
     */
    attach(callbacks: TooltipCallbacks): void;
    detach(): void;
    /**
     * Schedule an `onHover` callback for the given canvas-relative
     * coords.
     */
    dispatchHover(mx: number, my: number): void;
    dispatchLeave(): void;
    /**
     * Re-run the hover callback at the last pointer position, so a chart
     * whose build just replaced its hover state recovers it before the
     * frame that follows, without a `mousemove`.
     */
    rehover(): void;
    dispatchClick(mx: number, my: number): void;
    dispatchDblClick(mx: number, my: number): void;
    /**
     * Pin a tooltip (or replace an active one).
     */
    pin(grid: TooltipContent, pos: {
        px: number;
        py: number;
    }, bounds: CssBounds, style?: TooltipStyle, hit?: ChartHit | undefined): void;
    dismiss(): void;
}
/**
 * Paint a canvas tooltip (crosshair, highlight ring, box + text) onto
 * `canvas`.
 */
export declare function renderCanvasTooltip(canvas: Canvas2D | null, pos: {
    px: number;
    py: number;
}, grid: TooltipContent, layout: PlotLayout, theme: Theme, dpr: number, options?: RenderTooltipOptions): void;
