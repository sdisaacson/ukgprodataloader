/**
 * An implementation of a Perspective Virtual Server for ClickHouse.
 *
 * This import is optional, and so must be imported manually from
 * `@perspective-dev/client/virtual_servers/clickhouse`, it is not exported from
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
import type * as clickhouse from "@clickhouse/client-web";
/**
 * Hosts every table and view of every database the connection can read,
 * except ClickHouse's own catalog - by bare name in the connection's current
 * database, otherwise as `database.table`. The views this handler creates
 * (named by the client's random view ids) are tracked and never hosted.
 */
export declare class ClickhouseHandler implements perspective.VirtualServerHandler {
    private db;
    private sqlBuilder;
    private ownEntities;
    constructor(db: clickhouse.ClickHouseClient, mod?: typeof perspective);
    getFeatures(): perspective.Features;
    getHostedTables(): Promise<string[]>;
    tableSchema(tableId: string, config?: ViewConfig): Promise<Record<string, perspective.ColumnType>>;
    /** The table and column `COMMENT`s of each of `names` which has any. */
    tableMetadata(names: string[]): Promise<Record<string, perspective.TableMetadata>>;
    viewColumnSize(viewId: string, config: ViewConfig): Promise<number>;
    tableSize(tableId: string): Promise<number>;
    tableMakeView(tableId: string, viewId: string, config: ViewConfigUpdate): Promise<void>;
    tableDescribe(tableId: string, config: ViewConfig): Promise<TableDescription>;
    /** The planned result columns of one `DESCRIBE` query. */
    private describeQuery;
    /** Plans each expression on its own to name the ones at fault. */
    private attributeExpressionErrors;
    viewDelete(viewId: string): Promise<void>;
    viewGetData(viewId: string, config: ViewConfig, schema: Record<string, ColumnType>, viewport: ViewWindow, dataSlice: perspective.VirtualDataSlice): Promise<void>;
}
