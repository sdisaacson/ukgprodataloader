import type { ChartHit } from "../event-detail.ts";
import type { CssBounds, HostSink } from "./tooltip-controller.ts";
import { type TooltipContent, type TooltipStyle } from "./tooltip-grid.ts";
/**
 * Host-side `HostSink` that materializes pinned tooltips as a `<div>`
 * next to the GL canvas, and applies cursor changes to the canvas's
 * own `style.cursor`. Host-only — depends on `document` /
 * `getComputedStyle`.
 */
export declare class DomHostSink implements HostSink {
    private _glCanvas;
    private _parent;
    private _div;
    private _hit;
    /** `plugin_config.tooltip_commands`: whether pins carry command buttons. */
    commandsEnabled: boolean;
    constructor(glCanvas: HTMLCanvasElement, parent: HTMLElement);
    /** The plugin element hosting the canvas, which identifies its panel. */
    private _plugin;
    private _viewer;
    /**
     * The app's commands for the pinned mark, or `undefined` when the
     * `"chart-tooltip"` scope is off or the host is too old to ask.
     */
    private _queryCommands;
    private _renderCommands;
    /** Re-query and swap the pinned tooltip's buttons, with no redraw. */
    refreshCommands(): void;
    pin(grid: TooltipContent, pos: {
        px: number;
        py: number;
    }, bounds: CssBounds, style?: TooltipStyle, hit?: ChartHit): void;
    dismiss(): void;
    setCursor(cursor: string): void;
}
