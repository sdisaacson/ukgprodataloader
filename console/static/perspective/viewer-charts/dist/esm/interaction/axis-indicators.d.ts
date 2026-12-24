import type { Canvas2D } from "../charts/canvas-types.ts";
import type { PlotLayout } from "../layout/plot-layout.ts";
import type { Theme } from "../theme/theme.ts";
export type AxisSide = "bottom" | "left" | "right";
export interface AxisIndicator {
    side: AxisSide;
    px: number;
    py: number;
    text: string;
}
export declare function renderAxisHoverIndicators(canvas: Canvas2D | null, layout: PlotLayout, theme: Theme, dpr: number, indicators: AxisIndicator[], opacity?: number): void;
