import type { ColumnType } from "@perspective-dev/client";
import type { ColumnConfigSchema } from "@perspective-dev/viewer";
import type { ColumnRole, DatagridPluginElement } from "../types.ts";
interface ViewerConfigLike {
    group_by?: string[];
    split_by?: string[];
    group_rollup_mode?: string;
}
/**
 * Plugin schema for the Datagrid column-settings sidebar. Returns the
 * controls the viewer should render in the Style tab for a given column.
 */
export default function column_config_schema(this: DatagridPluginElement, type: ColumnType, _group: string | undefined, _column_name: string, current_value: Record<string, unknown> | null, viewer_config?: ViewerConfigLike, plugin_config?: Record<string, unknown> | null, role?: ColumnRole): ColumnConfigSchema;
export {};
