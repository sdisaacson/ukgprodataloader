import type { SunburstChart } from "./sunburst.ts";
import type { ClickTarget } from "../../event-detail.ts";
export type { BreadcrumbRegion as SunburstBreadcrumbRegion } from "../common/tree-chrome.ts";
export declare function handleSunburstHover(chart: SunburstChart, mx: number, my: number): void;
/**
 * The click target for the sunburst arc at `(mx, my)`, or `null` over the
 * breadcrumbs, the center circle or empty space.
 */
export declare function sunburstClickTargetAt(chart: SunburstChart, mx: number, my: number): ClickTarget | null;
export declare function handleSunburstClick(chart: SunburstChart, mx: number, my: number): void;
export declare function showSunburstPinnedTooltip(chart: SunburstChart, nodeId: number): void;
export declare function dismissSunburstPinnedTooltip(chart: SunburstChart): void;
export { buildTreeTooltipLines as buildSunburstTooltipLines } from "../common/tree-interact.ts";
