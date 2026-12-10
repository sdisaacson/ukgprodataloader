/**
 * An implementation of a Perspective Virtual Server for DuckDB.
 *
 * This import is optional, and so must be imported manually from
 * `@perspective-dev/client/virtual_servers/duckdb`, it is not exported from
 * the package root `@perspective-dev/client`
 *
 * @module
 */
import type * as perspective from "@perspective-dev/client";
import type { ColumnType } from "../../../dist/ts-rs/ColumnType.d.ts";
import type { ViewConfig } from "../../../dist/ts-rs/ViewConfig.d.ts";
import type { TableDescription } from "@perspective-dev/client";
import type { ViewConfigUpdate } from "../../../dist/ts-rs/ViewConfigUpdate.d.ts";
import type { ViewWindow } from "../../../dist/ts-rs/ViewWindow.d.ts";
import type { Scalar } from "../../../dist/ts-rs/Scalar.d.ts";
import type * as duckdb from "@duckdb/duckdb-wasm";
/**
 * An implementation of Perspective's Virtual Server for `@duckdb/duckdb-wasm`.
 */
export declare class DuckDBHandler implements perspective.VirtualServerHandler {
    serverInitOptions: {
        name: string;
    };
    private db;
    private sqlBuilder;
    constructor(db: duckdb.AsyncDuckDBConnection, mod?: typeof perspective);
    getFeatures(): perspective.Features;
    /**
     * Every table and view of every attached database, named by its
     * relation path - `catalog.table` in a `main` schema, otherwise
     * `catalog.schema.table`.
     */
    getHostedTables(): Promise<string[]>;
    /** The hosted table id of a relation, as `getHostedTables` names it. */
    private entityId;
    tableSchema(tableId: string, config?: ViewConfig): Promise<Record<string, perspective.ColumnType>>;
    /**
     * The `COMMENT ON TABLE`, `COMMENT ON VIEW` and `COMMENT ON COLUMN` of
     * each of `names` which has any.
     */
    tableMetadata(names: string[]): Promise<Record<string, perspective.TableMetadata>>;
    viewColumnSize(viewId: string, config: ViewConfig): Promise<number>;
    viewSize(viewId: string): Promise<number>;
    viewExpand(viewId: string, config: ViewConfig, rowIndex: number): Promise<number>;
    viewCollapse(viewId: string, config: ViewConfig, rowIndex: number): Promise<number>;
    viewSetDepth(viewId: string, config: ViewConfig, depth: number): Promise<void>;
    /** The single integer a `COUNT(*)` query or an `UPDATE` returns. */
    private runCount;
    tableSize(tableId: string): Promise<number>;
    tableMakeView(tableId: string, viewId: string, config: ViewConfigUpdate): Promise<void>;
    tableDescribe(tableId: string, config: ViewConfig): Promise<TableDescription>;
    /** The planned result columns of one `DESCRIBE` query. */
    private describeQuery;
    /** Plans each expression on its own to name the ones at fault. */
    private attributeExpressionErrors;
    viewMakeTable(viewId: string, tableId: string, config: ViewConfig, schema?: Record<string, ColumnType>): Promise<void>;
    viewDelete(viewId: string): Promise<void>;
    viewGetMinMax(viewId: string, columnName: string, config: ViewConfig): Promise<{
        min: Scalar;
        max: Scalar;
    }>;
    viewGetData(viewId: string, config: ViewConfig, schema: Record<string, ColumnType>, viewport: ViewWindow, dataSlice: perspective.VirtualDataSlice): Promise<void>;
}
