import type { RegularTableElement } from "regular-table";
import type { ColumnsConfig, DatagridModel, DatagridPluginElement } from "../types.ts";
type LiveOverrides = Record<number, number | undefined>;
/**
 * Reconcile `regular-table`'s override entries for columns `[x0, x1)` with
 * the path-keyed truth and return the live map.
 */
export declare function reconcile_column_widths(model: DatagridModel, regular_table: RegularTableElement, x0: number, x1: number): LiveOverrides;
/**
 * The `columns_config` delta echoed to the host after a gesture: each of
 * `paths` with its full config and current override.
 */
export declare function width_config_delta(elem: DatagridPluginElement, paths: Iterable<string>): ColumnsConfig;
export {};
