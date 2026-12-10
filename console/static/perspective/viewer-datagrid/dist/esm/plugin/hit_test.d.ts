import type { PerspectiveHitTest } from "@perspective-dev/viewer";
import type { DatagridPluginElement } from "../types.ts";
/**
 * The cell or header rendered at a viewport point, as a one-cell frame built
 * from what the table holds for it.
 */
export declare function hit_test(this: DatagridPluginElement, x: number, y: number): Promise<PerspectiveHitTest | undefined>;
