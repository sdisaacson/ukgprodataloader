import type { TreemapChart } from "./treemap.ts";
import type { ClickTarget } from "../../event-detail.ts";
export declare function handleTreemapHover(chart: TreemapChart, mx: number, my: number): void;
/**
 * The click target for the treemap node at `(mx, my)`, or `null` over the
 * breadcrumbs or empty space.
 */
export declare function treemapClickTargetAt(chart: TreemapChart, mx: number, my: number): ClickTarget | null;
export declare function handleTreemapClick(chart: TreemapChart, mx: number, my: number): void;
export declare function handleTreemapDblClick(chart: TreemapChart, mx: number, my: number): void;
export declare function showTreemapPinnedTooltip(chart: TreemapChart, nodeId: number): void;
export declare function dismissTreemapPinnedTooltip(chart: TreemapChart): void;
export { buildTreeTooltipLines as buildTreemapTooltipLines } from "../common/tree-interact.ts";
