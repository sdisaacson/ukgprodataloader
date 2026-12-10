/* tslint:disable */
/* eslint-disable */

/**
 * A table hosted by a `VirtualServerHandler`, as returned by
 * `getHostedTables()`. A plain `string` is shorthand for `{ name }`.
 */
export interface VirtualHostedTable {
    name: string;
    index?: string | string[];
    limit?: number;
}

/** One expression's compile error, as reported by `tableDescribe`. */
export interface ExpressionError {
    error_message: string;
    line: number;
    column: number;
}

/** The verdict of `VirtualServerHandler.tableDescribe`. */
export type TableDescription =
| {
    expression_schema: Record<string, ColumnType>;
    view_schema: Record<string, ColumnType>;
}
| {
    expression_schema?: Record<string, ColumnType>;
    expression_errors: Record<string, ExpressionError>;
}
| { config_error: string };

/**
 * Handler interface that you implement to provide custom data sources.
 *
 * All methods will be called by the `VirtualServer` when handling protocol
 * messages from Perspective clients. Methods can return values directly or
 * return Promises for asynchronous operations (e.g., database queries).
 * Optional methods fall back to defaults documented per-method.
 */
export interface VirtualServerHandler {
    /**
     * The `name` and `metadata` of a `VirtualServer` over this handler, for
     * each field its own options omit.
     */
    serverInitOptions?: ServerInitOptions;

    getHostedTables():
    | (string | VirtualHostedTable)[]
    | Promise<(string | VirtualHostedTable)[]>;
    tableSchema(
    tableId: string,
    ): Record<string, ColumnType> | Promise<Record<string, ColumnType>>;
    tableSize(tableId: string): number | Promise<number>;
    tableMakeView(
    tableId: string,
    viewId: string,
    config: ViewConfigUpdate,
    ): void | Promise<void>;
    viewDelete(viewId: string): void | Promise<void>;
    viewGetData(
    viewId: string,
    config: ViewConfig,
    schema: Record<string, ColumnType>,
    viewport: ViewWindow,
    dataSlice: VirtualDataSlice,
    ): void | Promise<void>;

    /** Defaults to `tableSchema(viewId)`. */
    viewSchema?(
    viewId: string,
    config: ViewConfig,
    ): Record<string, ColumnType> | Promise<Record<string, ColumnType>>;

    /** Defaults to `tableSize(viewId)`. */
    viewSize?(viewId: string): number | Promise<number>;

    /** Defaults to the length of `tableSchema(tableId)`. */
    tableColumnsSize?(tableId: string): number | Promise<number>;

    /**
     * The metadata of each of `names` which has any, by name; called only when
     * a client asks for metadata. Defaults to no metadata.
     */
    tableMetadata?(
    names: string[],
    ): Record<string, TableMetadata> | Promise<Record<string, TableMetadata>>;

    /** Defaults to the length of `viewSchema(viewId, config)`. */
    viewColumnSize?(
    viewId: string,
    config: ViewConfig,
    ): number | Promise<number>;

    /**
     * Validate a complete view config against a table and report the schema
     * a view built from it would have, without creating one.
     */
    tableDescribe(
    tableId: string,
    config: ViewConfig,
    ): TableDescription | Promise<TableDescription>;

    viewGetMinMax?(
    viewId: string,
    columnName: string,
    config: ViewConfig,
    ): { min: Scalar; max: Scalar } | Promise<{ min: Scalar; max: Scalar }>;

    /**
     * Expand the row at `rowIndex` of a `"rollup"` mode `group_by` view to
     * show its children, each collapsed, returning the number of rows shown.
     * Required when `getFeatures()` declares `expand_collapse`.
     */
    viewExpand?(
    viewId: string,
    config: ViewConfig,
    rowIndex: number,
    ): number | Promise<number>;

    /**
     * Collapse the row at `rowIndex` of a `"rollup"` mode `group_by` view,
     * discarding its descendants' expansion, returning the number of rows
     * hidden. Required when `getFeatures()` declares `expand_collapse`.
     */
    viewCollapse?(
    viewId: string,
    config: ViewConfig,
    rowIndex: number,
    ): number | Promise<number>;

    /**
     * Expand every row of a `"rollup"` mode `group_by` view whose path is no
     * longer than `depth` and collapse the rest. Required when
     * `getFeatures()` declares `expand_collapse`.
     */
    viewSetDepth?(
    viewId: string,
    config: ViewConfig,
    depth: number,
    ): void | Promise<void>;

    /** Defaults to no optional features. */
    getFeatures?(): Features | Promise<Features>;

    /** Defaults to port `0`. */
    tableMakePort?(): number | Promise<number>;

    makeTable?(
    tableId: string,
    data: string | Uint8Array,
    ): void | Promise<void>;
    viewMakeTable?(
    viewId: string,
    tableId: string,
    config: ViewConfig,
    schema?: Record<string, ColumnType>,
    ): void | Promise<void>;
}



import type {
    ClientMetadata,
    ColumnType,
    ColumnWindow,
    DeleteOptions,
    Features,
    JoinOptions,
    OnRemoveData,
    OnUpdateData,
    OnUpdateOptions,
    Scalar,
    ServerInitOptions,
    ServerMetadata,
    SystemInfo,
    TableInitOptions,
    TableMetadata,
    TypedArrayWindow,
    UpdateOptions,
    ViewConfig,
    ViewConfigUpdate,
    ViewWindow,
} from "@perspective-dev/client";

export type * from "../ts-rs/ViewerConfig.d.ts";
export type * from "../ts-rs/ViewerConfigUpdate.d.ts";
export type * from "../ts-rs/ViewerConfigInitial.d.ts";
export type * from "../ts-rs/PluginStaticConfig.d.ts";
export type * from "../ts-rs/WorkspaceConfig.d.ts";
export type * from "../ts-rs/TableRef.d.ts";
export type * from "../ts-rs/DerivedTableConfig.d.ts";
export type * from "../ts-rs/WorkspaceConfigUpdate.d.ts";
export type * from "../ts-rs/ExportMethod.d.ts";
export type * from "../ts-rs/PanelOptions.d.ts";
export type * from "../ts-rs/RestoreOptions.d.ts";
export type * from "../ts-rs/RestoreWorkspaceOptions.d.ts";
export type * from "../ts-rs/AddPanelOptions.d.ts";
export type * from "../ts-rs/SaveWorkspaceOptions.d.ts";
export type * from "../ts-rs/ClientOptions.d.ts";
export type * from "../ts-rs/ExportOptions.d.ts";
export type * from "../ts-rs/GetTableOptions.d.ts";
export type * from "../ts-rs/GetClientOptions.d.ts";
export type * from "../ts-rs/GetViewOptions.d.ts";
export type * from "../ts-rs/GetViewMode.d.ts";
export type * from "../ts-rs/CustomNumberFormatConfig.d.ts";
export type * from "../ts-rs/NumberFormatStyle.d.ts";
export type * from "../ts-rs/Notation.d.ts";
export type * from "../ts-rs/DatetimeFormat.d.ts";
export type * from "../ts-rs/ConfigDefaultsOptions.d.ts";
export type * from "../ts-rs/ColumnConfigDefaultsOptions.d.ts";
export type * from "../ts-rs/CommandSchema.d.ts";
export type * from "../ts-rs/CommandSpec.d.ts";
export type * from "../ts-rs/CommandLocation.d.ts";
export type * from "../ts-rs/CommandSchemaOptions.d.ts";
export type * from "../ts-rs/PerspectiveHit.d.ts";
export type * from "../ts-rs/PerspectiveHitRef.d.ts";

export type ExportData =
| string
| ArrayBuffer
| Blob
| Record<string, unknown[]>
| ViewerConfig;

import type {CustomNumberFormatConfig} from "../ts-rs/CustomNumberFormatConfig.d.ts";
import type {NumberFormatStyle} from "../ts-rs/NumberFormatStyle.d.ts";
import type {Notation} from "../ts-rs/Notation.d.ts";
import type {DatetimeFormat} from "../ts-rs/DatetimeFormat.d.ts";
import type {GetTableOptions} from "../ts-rs/GetTableOptions.d.ts";
import type {PanelOptions} from "../ts-rs/PanelOptions.d.ts";
import type {RestoreOptions} from "../ts-rs/RestoreOptions.d.ts";
import type {RestoreWorkspaceOptions} from "../ts-rs/RestoreWorkspaceOptions.d.ts";
import type {AddPanelOptions} from "../ts-rs/AddPanelOptions.d.ts";
import type {SaveWorkspaceOptions} from "../ts-rs/SaveWorkspaceOptions.d.ts";
import type {ConfigDefaultsOptions} from "../ts-rs/ConfigDefaultsOptions.d.ts";
import type {ColumnConfigDefaultsOptions} from "../ts-rs/ColumnConfigDefaultsOptions.d.ts";
import type {ExportOptions} from "../ts-rs/ExportOptions.d.ts";
import type {GetClientOptions} from "../ts-rs/GetClientOptions.d.ts";
import type {GetViewOptions} from "../ts-rs/GetViewOptions.d.ts";
import type {ClientOptions} from "../ts-rs/ClientOptions.d.ts";
import type {ViewerConfig} from "../ts-rs/ViewerConfig.d.ts";
import type {ViewerConfigUpdate} from "../ts-rs/ViewerConfigUpdate.d.ts";
import type {ViewerConfigInitial} from "../ts-rs/ViewerConfigInitial.d.ts";
import type {WorkspaceConfig} from "../ts-rs/WorkspaceConfig.d.ts";
import type {WorkspaceConfigUpdate} from "../ts-rs/WorkspaceConfigUpdate.d.ts";
import type {CommandSchema} from "../ts-rs/CommandSchema.d.ts";
import type {CommandSpec} from "../ts-rs/CommandSpec.d.ts";
import type {CommandLocation} from "../ts-rs/CommandLocation.d.ts";
import type {CommandSchemaOptions} from "../ts-rs/CommandSchemaOptions.d.ts";
import type {PerspectiveHit} from "../ts-rs/PerspectiveHit.d.ts";
import type {PerspectiveHitRef} from "../ts-rs/PerspectiveHitRef.d.ts";

/** A column of formatted values: one string and the UTF-16 end offset of each value in it. */
export interface FormattedColumn {
    text: string;
    ends: Uint32Array;
}

/**
 * A numeric column's `number_format`, as the Style tab writes it: the ts-rs
 * `CustomNumberFormatConfig` with its flattened `style` and `notation`
 * families, which ts-rs cannot flatten and exports separately.
 */
export type NumberFormatConfig = CustomNumberFormatConfig &
Partial<NumberFormatStyle> &
Partial<Notation>;

/** A datetime column's `date_format`, a subset of `Intl.DateTimeFormatOptions`. */
export type DateFormatConfig = DatetimeFormat;

/** The `date_format` options that apply individually rather than as one group. */
export type DateFormatModifiers = Pick<DateFormatConfig, "timeZone" | "hour12">;

/**
 * A formatter for the values of a column of `column_type`, or `undefined` for
 * a type whose values are not formatted, given the column's `number_format`
 * or `date_format` and the calling plugin's default for the same key.
 *
 * @example
 * ```javascript
 * const formatter = viewer.plugin_utils.formatter("float", { style: "percent" });
 * console.log(formatter.format(0.25));
 * ```
 */
export function formatter(
column_type: ColumnType,
format?: NumberFormatConfig | DateFormatConfig,
defaults?: NumberFormatConfig | DateFormatConfig,
): Formatter | undefined;

/**
 * Whether the `date_format` `format` sets any of the keys that apply as one
 * group (a preset or any date or time part), rather than only `timeZone` or
 * `hour12`.
 */
export function has_date_format_shape(format?: DateFormatConfig): boolean;

/**
 * The keys of the `date_format` `format` that apply individually, `timeZone`
 * and `hour12`, or `undefined` when it sets neither.
 */
export function date_format_modifiers(
format?: DateFormatConfig,
): DateFormatModifiers | undefined;

/** A color's red, green and blue channels, each in `[0, 255]`. */
export type RGB = [number, number, number];

/** One stop of a color scale: a color at `offset` in `[0, 1]`. */
export interface GradientStopRgb {
    rgb: RGB;
    offset: number;
}

/** A surface a command schema is evaluated for. */
export type PerspectiveCommandLocation = CommandLocation;

/**
 * A window of a plugin's viewport, in the shape of the parsed
 * `to_columns_string({ id: true })` result and the `column_paths()` area.
 */
export interface PerspectiveViewFrame {
    /** The view row index of `data`'s first entry. */
    start_row: number;

    /** The view column index of `paths[0]`. */
    start_col: number;

    /** The `data` key of each column from `start_col`. */
    paths: string[];

    /** One level per `split_by` plus the column name, each over `paths`. */
    column_paths: Scalar[][];

    /** Columns keyed by path, with `__ROW_PATH__` and `__ID__` when present. */
    data: Record<string, unknown[]>;
}

/** What a plugin rendered at a viewport point, before the viewer resolves it. */
export interface PerspectiveHitTest {
    frame: PerspectiveViewFrame;
    ref: PerspectiveHitRef;
}

/** One `queryCommands()` result: the context the schema saw and what it returned. */
export interface PerspectiveCommands {
    context: PerspectiveCommandContext;
    commands: CommandSpec[];
}

/** What a command schema is evaluated against. */
export interface PerspectiveCommandContext {
    location: PerspectiveCommandLocation;

    /** The targeted panel, absent only at zero panels. */
    panel?: string;

    /** The name of the panel's `Table`. */
    table?: string;

    /** The name of the panel's plugin. */
    plugin?: string;

    /** The panel's view config, as `getViewConfig()` reports it. */
    view_config?: ViewConfig;

    /** Viewport coordinates of the pointer that initiated the command, for the context menu. */
    point?: { x: number; y: number };

    /** What the plugin rendered at the location, absent over tabs and chrome. */
    hit?: PerspectiveHit;
}

/** A synchronous, effect-free function declaring the commands for a context. */
export type PerspectiveCommandSchema = (
context: PerspectiveCommandContext,
) => CommandSchema;

/** The `detail` of a `perspective-command` event. */
export interface PerspectiveCommandEventDetail {
    key: string;
    context: PerspectiveCommandContext;
}



/**
 * An instance of a [`Client`] is a connection to a single
 * `perspective_server::Server`, whether locally in-memory or remote over some
 * transport like a WebSocket.
 *
 * The browser and node.js libraries both support the `websocket(url)`
 * constructor, which connects to a remote `perspective_server::Server`
 * instance over a WebSocket transport.
 *
 * In the browser, the `worker()` constructor creates a new Web Worker
 * `perspective_server::Server` and returns a [`Client`] connected to it.
 *
 * In node.js, a pre-instantied [`Client`] connected synhronously to a global
 * singleton `perspective_server::Server` is the default module export.
 *
 * # JavaScript Examples
 *
 * Create a Web Worker `perspective_server::Server` in the browser and return a
 * [`Client`] instance connected for it:
 *
 * ```javascript
 * import perspective from "@perspective-dev/client";
 * const client = await perspective.worker();
 * ```
 *
 * Create a WebSocket connection to a remote `perspective_server::Server`:
 *
 * ```javascript
 * import perspective from "@perspective-dev/client";
 * const client = await perspective.websocket("ws://locahost:8080/ws");
 * ```
 *
 * Access the synchronous client in node.js:
 *
 * ```javascript
 * import { default as client } from "@perspective-dev/client";
 * ```
 */
export class Client {
    free(): void;
    [Symbol.dispose](): void;
    __getClassname(): string;
    /**
     * Unsafely gets a [`View`] by raw ID, useful for JavaScript multi-threaded
     * (via Web Worker) context where a standard `View` cannot otherwise be
     * shared because its wrapper is not serializable.
     *
     * # Safety
     *
     * This method is unsafe because the lifetime of a [`View`] is bound to
     * the [`Client`] which created it.
     *
     * The caller must guarantee that `entity_id` corresponds to a live
     * [`crate::View`] on the connected server (obtained from another
     * [`Client`]'s [`crate::View::get_name`] and forwarded across the
     * serialization boundary).
     *
     * # JavaScript Examples
     *
     * ```javascript
     * const view = client.__unsafe_open_view(name_from_main_thread);
     * const cols = await view.to_columns();
     * ```
     */
    __unsafe_open_view(entity_id: string): View;
    /**
     * Retrieves the metadata of each hosted [`Table`] which has any, by name,
     * from this [`Client`]'s cache of its last listing when there is one.
     *
     * # JavaScript Examples
     *
     * ```javascript
     * const metadata = await client.get_hosted_table_metadata();
     * console.log(metadata["superstore"]?.description);
     * ```
     */
    get_hosted_table_metadata(): Promise<Record<string, TableMetadata>>;
    /**
     * Retrieves the names of all tables that this client has access to.
     *
     * `name` is a string identifier unique to the [`Table`] (per [`Client`]),
     * which can be used in conjunction with [`Client::open_table`] to get
     * a [`Table`] instance without the use of [`Client::table`]
     * constructor directly (e.g., one created by another [`Client`]).
     *
     * # JavaScript Examples
     *
     * ```javascript
     * const tables = await client.get_hosted_table_names();
     * ```
     */
    get_hosted_table_names(): Promise<string[]>;
    /**
     * The metadata this [`Client`] was created with.
     */
    get_metadata(): ClientMetadata;
    /**
     * The name of this [`Client`], unique among this page's live
     * [`Client`]s.
     */
    get_name(): string;
    /**
     * The metadata of the server this [`Client`] is connected to, from its
     * handshake.
     */
    get_server_metadata(): Promise<ServerMetadata>;
    /**
     * The display name of the server this [`Client`] is connected to, from
     * its handshake.
     */
    get_server_name(): Promise<string>;
    handle_error(error: string, reconnect?: Function | null): Promise<void>;
    handle_response(value: any): Promise<void>;
    /**
     * Creates a new read-only [`Table`] by performing an INNER JOIN on two
     * source tables. The resulting table is reactive: when either source
     * table is updated, the join is automatically recomputed.
     *
     * # Arguments
     *
     * - `left` - The left source table (a [`Table`] instance or a table name
     *   string).
     * - `right` - The right source table (a [`Table`] instance or a table name
     *   string).
     * - `on` - The column name to join on. Must exist in both tables with the
     *   same type.
     * - `options` - Optional join configuration: `{ join_type?: "inner" |
     *   "left" | "outer", name?: string }`.
     *
     * # JavaScript Examples
     *
     * ```javascript
     * const joined = await client.join(orders_table, products_table, "Product ID", { join_type: "left" });
     * const joined = await client.join("orders", "products", "Product ID", { join_type: "left" });
     * ```
     */
    join(left: any, right: any, on: string, options?: JoinOptions | null): Promise<Table>;
    constructor(send_request: Function, close?: Function | null, options?: any | null);
    new_proxy_session(on_response: Function): ProxySession;
    on_error(callback: Function): Promise<number>;
    /**
     * Register a callback which is invoked whenever [`Client::table`] (on this
     * [`Client`]) or [`Table::delete`] (on a [`Table`] belinging to this
     * [`Client`]) are called.
     *
     * # Arguments
     *
     * - `on_update_js` - The callback.
     * - `options` - `{ metadata: true }` makes each notification also refresh
     *   this [`Client`]'s cache of hosted [`Table`] metadata.
     */
    on_hosted_tables_update(on_update_js: Function, options?: any | null): Promise<number>;
    /**
     * Opens a [`Table`] that is hosted on the `perspective_server::Server`
     * that is connected to this [`Client`].
     *
     * The `name` property of [`TableInitOptions`] is used to identify each
     * [`Table`]. [`Table`] `name`s can be looked up for each [`Client`]
     * via [`Client::get_hosted_table_names`].
     *
     * # JavaScript Examples
     *
     * Get a virtual [`Table`] named "table_one" from this [`Client`]
     *
     * ```javascript
     * const tables = await client.open_table("table_one");
     * ```
     */
    open_table(entity_id: string): Promise<Table>;
    /**
     * Remove a callback previously registered via
     * `Client::on_hosted_tables_update`.
     */
    remove_hosted_tables_update(update_id: number): Promise<void>;
    /**
     * Provides the [`SystemInfo`] struct, implementation-specific metadata
     * about the [`perspective_server::Server`] runtime such as Memory and
     * CPU usage.
     *
     * For WebAssembly servers, this method includes the WebAssembly heap size.
     *
     * # JavaScript Examples
     *
     * ```javascript
     * const info = await client.system_info();
     * ```
     */
    system_info(): Promise<SystemInfo>;
    /**
     * Creates a new [`Table`] from either a _schema_ or _data_.
     *
     * The [`Client::table`] factory function can be initialized with either a
     * _schema_ (see [`Table::schema`]), or data in one of these formats:
     *
     * - Apache Arrow
     * - CSV
     * - JSON row-oriented
     * - JSON column-oriented
     * - NDJSON
     *
     * When instantiated with _data_, the schema is inferred from this data.
     * While this is convenient, inferrence is sometimes imperfect e.g.
     * when the input is empty, null or ambiguous. For these cases,
     * [`Client::table`] can first be instantiated with a explicit schema.
     *
     * When instantiated with a _schema_, the resulting [`Table`] is empty but
     * with known column names and column types. When subsqeuently
     * populated with [`Table::update`], these columns will be _coerced_ to
     * the schema's type. This behavior can be useful when
     * [`Client::table`]'s column type inferences doesn't work.
     *
     * The resulting [`Table`] is _virtual_, and invoking its methods
     * dispatches events to the `perspective_server::Server` this
     * [`Client`] connects to, where the data is stored and all calculation
     * occurs.
     *
     * # Arguments
     *
     * - `arg` - Either _schema_ or initialization _data_.
     * - `options` - Optional configuration which provides one of:
     *     - `limit` - The max number of rows the resulting [`Table`] can
     *       store.
     *     - `index` - The column name, or an array of column names, to use as
     *       an _index_. If this `Table` is being instantiated by _data_, these
     *       column names must be present in the data. An array keys rows by
     *       the combination of the columns' values.
     *     - `name` - The name of the table. This will be generated if it is
     *       not provided.
     *     - `format` - The explicit format of the input data, can be one of
     *       `"json"`, `"columns"`, `"csv"` or `"arrow"`. This overrides
     *       language-specific type dispatch behavior, which allows stringified
     *       and byte array alternative inputs.
     *
     * # JavaScript Examples
     *
     * Load a CSV from a `string`:
     *
     * ```javascript
     * const table = await client.table("x,y\n1,2\n3,4");
     * ```
     *
     * Load an Arrow from an `ArrayBuffer`:
     *
     * ```javascript
     * import * as fs from "node:fs/promises";
     * const table2 = await client.table(await fs.readFile("superstore.arrow"));
     * ```
     *
     * Load a CSV from a `UInt8Array` (the default for this type is Arrow)
     * using a format override:
     *
     * ```javascript
     * const enc = new TextEncoder();
     * const table = await client.table(enc.encode("x,y\n1,2\n3,4"), {
     *     format: "csv",
     * });
     * ```
     *
     * Create a table with an `index`:
     *
     * ```javascript
     * const table = await client.table(data, { index: "Row ID" });
     * ```
     *
     * Create a table with a composite `index`:
     *
     * ```javascript
     * const table = await client.table(data, { index: ["name", "sector"] });
     * ```
     */
    table(value: string | ArrayBuffer | Record<string, unknown[]> | Record<string, unknown>[] | Record<string, ColumnType>, options?: TableInitOptions | null): Promise<Table>;
    /**
     * Terminates this [`Client`], cleaning up any [`crate::View`] handles the
     * [`Client`] has open as well as its callbacks, and freeing its name for
     * a new [`Client`].
     */
    terminate(): any;
}

/**
 * A handle to a formatter for one column type and format, from
 * [`formatter`].
 */
export class Formatter {
    private constructor();
    free(): void;
    [Symbol.dispose](): void;
    /**
     * The text of `value`.
     *
     * # JavaScript Examples
     *
     * ```javascript
     * const formatter = viewer.plugin_utils.formatter("float");
     * console.log(formatter.format(1234.5));
     * ```
     */
    format(value: number): string;
    /**
     * The text of every one of `values`, concatenated, with the end offset
     * of each.
     *
     * # JavaScript Examples
     *
     * ```javascript
     * const { text, ends } = formatter.format_column(new Float64Array([1, 2.5]));
     * console.log(text.substring(0, ends[0]), text.substring(ends[0], ends[1]));
     * ```
     */
    format_column(values: Float64Array): FormattedColumn;
    /**
     * The text of every one of `values`, one string per value.
     *
     * # JavaScript Examples
     *
     * ```javascript
     * const [a, b] = formatter.format_strings(new Float64Array([1, 2.5]));
     * ```
     */
    format_strings(values: Float64Array): string[];
}

/**
 * JavaScript-facing DuckDB SQL query builder.
 *
 * This struct wraps the Rust `DuckDBSqlBuilder` and exposes it to JavaScript
 * via wasm_bindgen.
 */
export class GenericSQLVirtualServerModel {
    free(): void;
    [Symbol.dispose](): void;
    /**
     * Returns the SQL query that plans ONE expression against a table - for
     * attributing a failed `expressionsDescribe` to the expressions at fault.
     */
    expressionDescribe(table_id: string, expression: string): string;
    /**
     * Returns the SQL query that plans every expression of `config` at once
     * against a table, one result column per expression alias, or `undefined`
     * when the config has no expressions.
     */
    expressionsDescribe(table_id: string, config: any): string;
    /**
     * Returns the SQL query to list all hosted tables.
     */
    getHostedTables(): string;
    /**
     * Creates a new `JsDuckDBSqlBuilder` instance.
     */
    constructor(args?: any | null);
    /**
     * Returns the SQL relation reference for an entity id.
     */
    quoteEntity(entity_id: string): string;
    /**
     * Returns the SQL query that plans the view `config` would build and
     * reports its result columns without materializing it (`split_by` folded
     * into `group_by`, no `PIVOT`), or `undefined` when the config selects no
     * columns.
     */
    tableDescribe(table_id: string, config: any, schema: any, unordered?: boolean | null): string;
    /**
     * Returns the SQL query to create a view from a table with the given
     * configuration.
     */
    tableMakeView(table_id: string, view_id: string, config: any, schema: any, unordered?: boolean | null): string;
    /**
     * Returns the entity id of the hosted table at relation path `parts`,
     * each part quoted only when it is not a bare identifier.
     */
    tablePath(parts: string[]): string;
    /**
     * Returns the SQL query to describe a table's schema.
     */
    tableSchema(table_id: string): string;
    /**
     * Returns the SQL query to get the row count of a table.
     */
    tableSize(table_id: string): string;
    /**
     * Returns the `UPDATE` collapsing the `row_index`-th visible row, whose
     * affected-row count is the number of rows hidden.
     */
    viewCollapse(view_id: string, config: any, row_index: number): string;
    /**
     * Returns the SQL query to get the column count of a view.
     */
    viewColumnSize(view_id: string): string;
    /**
     * Returns the SQL query to delete a view.
     */
    viewDelete(view_id: string): string;
    /**
     * Returns the `UPDATE` expanding the `row_index`-th visible row, whose
     * affected-row count is the number of rows shown.
     */
    viewExpand(view_id: string, config: any, row_index: number): string;
    /**
     * Returns the SQL query to fetch data from a view with the given viewport.
     */
    viewGetData(view_id: string, config: any, viewport: any, schema: any): string;
    /**
     * Returns the SQL query to get the min and max values of a column.
     */
    viewGetMinMax(view_id: string, column_name: string, config: any): string;
    /**
     * Returns the SQL query to create a table from a view.
     */
    viewMakeTable(view_id: string, table_id: string, config: any, view_schema: any, schema: any): string;
    /**
     * Returns the SQL query to describe a view's schema.
     */
    viewSchema(view_id: string): string;
    /**
     * Returns the `UPDATE` expanding exactly the rows whose path is no longer
     * than `depth`.
     */
    viewSetDepth(view_id: string, config: any, depth: number): string;
    /**
     * Returns the SQL query to get the row count of a view.
     */
    viewSize(view_id: string): string;
}

/**
 * The `<perspective-viewer-plugin>` element.
 *
 * The default perspective plugin which is registered and activated
 * automcatically when a `<perspective-viewer>` is loaded without plugins.
 * While you will not typically instantiate this class directly, it is simple
 * enough to function as a good "default" plugin implementation which can be
 * extended to create custom plugins.
 *
 * # Example
 * ```javascript
 * class MyPlugin extends customElements.get("perspective-viewer-plugin") {
 *    // Custom plugin overrides
 * }
 * ```
 */
export class PerspectiveDebugPluginElement {
    free(): void;
    [Symbol.dispose](): void;
    clear(): Promise<void>;
    connectedCallback(): void;
    delete(): Promise<void>;
    /**
     * # Notes
     *
     * When you pass a `wasm_bindgen` wrapped type _into_ Rust, it acts like a
     * move. Ergo, if you replace the `&` in the `view` argument, the JS copy
     * of the `View` will be invalid
     */
    draw(view: View): Promise<void>;
    constructor(elem: HTMLElement);
    resize(): Promise<void>;
    restore(_config?: any | null): void;
    restyle(): void;
    save(): any;
    /**
     * Delegates to `draw()` VIRTUALLY — through the JS element's `draw`
     * property, never `self.draw(view)` (Rust static dispatch).
     */
    update(view: View): Promise<void>;
    readonly config_column_names: any;
    readonly min_config_columns: any;
    readonly name: string;
    readonly select_mode: string;
}

/**
 * The `<perspective-viewer>` custom element.
 *
 * # JavaScript Examples
 *
 * Create a new `<perspective-viewer>`:
 *
 * ```javascript
 * const viewer = document.createElement("perspective-viewer");
 * window.body.appendChild(viewer);
 * ```
 *
 * Complete example including loading and restoring the [`Table`]:
 *
 * ```javascript
 * import perspective from "@perspective-dev/viewer";
 * import perspective from "@perspective-dev/client";
 *
 * const viewer = document.createElement("perspective-viewer");
 * const worker = await perspective.worker();
 *
 * await worker.table("x\n1", {name: "table_one"});
 * await viewer.load(worker);
 * await viewer.restore({table: "table_one"});
 * ```
 */
export class PerspectiveViewerElement {
    free(): void;
    [Symbol.dispose](): void;
    /**
     * Create a new JavaScript Heap reference for this model instance.
     */
    __get_model(): PerspectiveViewerElement;
    /**
     * Add a new, independent panel to this viewer's layout, rendering the
     * supplied [`ViewerConfigInitial`] into it. Unlike [`Self::restore`]'s
     * update-shaped argument, a new panel has no prior state, so `table`
     * is REQUIRED — a table-less call rejects before the layout is
     * touched. The panel uses the default [`perspective_client::Client`]
     * (the first passed to [`Self::load`]) to resolve its `table`. Returns
     * the generated panel id.
     *
     * The element-level `settings` field does not exist on the argument
     * type (it is shared across the element, not per-panel).
     *
     * # Arguments
     *
     * - `config` - The new panel's initial config, whose `table` is required.
     * - `options.wait_for_table` - when `true`, a `table` no loaded client
     *   hosts yet creates the panel empty and pending until the table is
     *   created, instead of the default rejection.
     */
    addPanel(config: ViewerConfigInitial, options?: AddPanelOptions | null): Promise<string>;
    /**
     * Configure the embedded LLM agent (see `prompt()`), replacing any prior
     * configuration and conversation.
     *
     * Throws on an invalid `config`. Otherwise the agent is configured
     * immediately, and the returned `Promise` resolves once `config.docs`
     * (if any) has loaded, rejecting if it fails to.
     *
     * The agent core is provider-agnostic: one OpenAI-chat-completions
     * protocol over primitive connection fields. Exactly one of
     * `config.url` or `config.engine` is required; the `providers` presets
     * exported by this package are plain spreadable collections of these
     * fields (`{...providers.anthropic, apiKey}`).
     *
     * - `config.url` - a full chat-completions endpoint URL (any
     *   OpenAI-compatible service: Anthropic/Gemini compatibility endpoints,
     *   LM Studio, Ollama, OpenRouter, a proxy...).
     * - `config.engine` - an in-page engine object with an OpenAI-compatible
     *   `chat.completions.create(request)` method (e.g. WebLLM's `MLCEngine`);
     *   mutually exclusive with `url`.
     * - `config.headers` - extra request headers, sent verbatim.
     * - `config.apiKey` - sugar for the `Authorization: Bearer` header.
     * - `config.model` - model id sent with each request; local servers and
     *   engines generally answer with whatever model is loaded.
     * - `config.name` - cosmetic label for the chat badge (presets set this).
     * - `config.systemPrompt` - extra system-prompt context appended to the
     *   agent's built-in instructions.
     * - `config.maxTurns` - max model turns (tool-call rounds + the final
     *   answer) per `prompt()` call. Defaults to 16.
     * - `config.docs` - the agent metadata bundle, which supplies the
     *   `search_docs` corpus and the rich tool parameter schemas: the packaged
     *   `dist/docs/perspective-docs.json` asset as a parsed object (`import
     *   docs from "…json" with { type: "json" }`), a `fetch()` `Response`, an
     *   `ArrayBuffer`, a JSON string, or a `Promise` of any of those — and/or
     *   an inline array of `{title?, text}` entries for host data definitions.
     *   Omitted, `search_docs` searches an empty corpus and the parameter
     *   schemas degrade to permissive objects.
     * - `config.systemRole` - where the preamble (plus `systemPrompt`) is
     *   placed: `"system"` (default) or `"user"`. Some engines refuse a system
     *   message alongside `tools` because they substitute their own — WebLLM's
     *   Hermes function calling throws `CustomSystemPromptError` on ANY system
     *   message — and those need `"user"`, which folds the same text into the
     *   opening user turn.
     * - `config.entitlements` - access grants limiting which tools the agent
     *   is offered (and may call): any of `"read_view"`, `"configure_view"`,
     *   `"manage_layout"`, `"read_docs"`, `"execute_code"`, `"read_data"`.
     *   Omitted, all but `"execute_code"` and `"read_data"` are granted;
     *   `["read_view", "read_docs"]` yields a read-only agent. Users may
     *   switch granted entitlements off from the chat panel, never on.
     *
     * # JavaScript Examples
     *
     * ```javascript
     * import { providers } from "@perspective-dev/viewer";
     *
     * viewer.agentConfig({
     *     ...providers.anthropic,
     *     apiKey: "sk-ant-...",
     *     docs: fetch(
     *         "node_modules/@perspective-dev/viewer/dist/docs/perspective-docs.json",
     *     ),
     * });
     * ```
     */
    agentConfig(config: any): Promise<void>;
    /**
     * Run one conversational turn of the embedded LLM agent (configured via
     * `agentConfig()`), resolving with the agent's final text response after
     * any tool calls have been applied to this element. Turns share a
     * conversation history (and the chat sidebar's transcript) until
     * `agentReset()`; a call made while a turn is already running rejects.
     * Tool activity is emitted as `perspective-agent-tool` CustomEvents on
     * this element. A failed turn rejects with an `Error` whose `retry()`
     * method retries it, returning a `Promise` that settles like this one.
     *
     * # JavaScript Examples
     *
     * ```javascript
     * await viewer.agentPrompt("Show me sales by region as a bar chart");
     * ```
     */
    agentPrompt(prompt: string): Promise<any>;
    /**
     * Clear the agent's conversation (history and chat transcript), keeping
     * its configuration. Cancels any in-flight turn.
     */
    agentReset(): Promise<any>;
    connectedCallback(): void;
    /**
     * Copy this viewer's `View` or `Table` data to the system clipboard from
     * within a user gesture, rejecting if nothing could be written.
     *
     * # Arguments
     *
     * - `method` - The `ExportMethod` (serialized as a `String`) to use to
     *   render the data to the Clipboard.
     *
     * # JavaScript Examples
     *
     * ```javascript
     * myDownloadButton.addEventListener("click", async () => {
     *     await viewer.copy();
     * })
     * ```
     */
    copy(options?: ExportOptions | null): Promise<void>;
    /**
     * Delete all internal [`View`]s and all associated state, rendering this
     * `<perspective-viewer>` unusable and freeing all associated resources.
     * Does not delete any supplied [`Table`] (as this is constructed by the
     * callee).
     *
     * Calling _any_ method on a `<perspective-viewer>` after [`Self::delete`]
     * will throw.
     *
     * <div class="warning">
     *
     * Allowing a `<perspective-viewer>` to be garbage-collected
     * without calling [`PerspectiveViewerElement::delete`] will leak WASM
     * memory!
     *
     * </div>
     *
     * # JavaScript Examples
     *
     * ```javascript
     * await viewer.delete();
     * ```
     */
    delete(): Promise<void>;
    /**
     * Download this viewer's internal [`View`] data via a browser download
     * event.
     *
     * # Arguments
     *
     * - `method` - The `ExportMethod` to use to render the data to download.
     *
     * # JavaScript Examples
     *
     * ```javascript
     * myDownloadButton.addEventListener("click", async () => {
     *     await viewer.download();
     * })
     * ```
     */
    download(options?: ExportOptions | null): Promise<void>;
    /**
     * Remove a [`Client`] from this `<perspective-viewer>` and dispose every
     * panel bound to it (each panel's `View` is deleted and its `Table`
     * reference released).
     *
     * # Arguments
     *
     * - `options` - An optional `{client?: string}` dict naming the client to
     *   eject; the active panel's client when omitted.
     *
     * # JavaScript Examples
     *
     * ```javascript
     * await viewer.eject();
     * await viewer.eject({client: "remote"});
     * ```
     */
    eject(options?: ClientOptions | null): Promise<void>;
    /**
     * Exports this viewer's internal [`View`] as a JavaSript data, the
     * exact type of which depends on the `method` but defaults to `String`
     * in CSV format.
     *
     * This method is only really useful for the `"plugin"` method, which
     * will use the configured plugin's export (e.g. PNG for
     * `@perspective-dev/viewer-charts`). Otherwise, prefer to call the
     * equivalent method on the underlying [`View`] directly.
     *
     * # Arguments
     *
     * - `method` - The `ExportMethod` to use to render the data to download.
     *
     * # JavaScript Examples
     *
     * ```javascript
     * const data = await viewer.export("plugin");
     * ```
     */
    export(options?: ExportOptions | null): Promise<ExportData>;
    /**
     * Flush any pending modifications to this `<perspective-viewer>`.  Since
     * `<perspective-viewer>`'s API is almost entirely `async`, it may take
     * some milliseconds before any user-initiated changes to the [`View`]
     * affects the rendered element.  If you want to make sure all pending
     * actions have been rendered, call and await [`Self::flush`].
     *
     * [`Self::flush`] will resolve immediately if there is no [`Table`] set.
     *
     * # JavaScript Examples
     *
     * In this example, [`Self::restore`] is called without `await`, but the
     * eventual render which results from this call can still be awaited by
     * immediately awaiting [`Self::flush`] instead.
     *
     * ```javascript
     * viewer.restore(config);
     * await viewer.flush();
     * ```
     */
    flush(): Promise<void>;
    /**
     * The id of the active panel — the one the settings panel and status-bar
     * toolbar target — or `null` when the element has zero panels.
     */
    getActivePanel(): any;
    /**
     * Get an `Array` of all of the plugin custom elements registered for this
     * element. This may not include plugins which called
     * [`registerPlugin`] after the host has rendered for the first time.
     */
    getAllPlugins(): Array<any>;
    /**
     * Get the underlying [`Client`] for this viewer (as passed to, or
     * associated with the [`Table`] passed to,
     * [`PerspectiveViewerElement::load`]).
     *
     * # Arguments
     *
     * - `wait_for_client` - whether to wait for
     *   [`PerspectiveViewerElement::load`] to be called, or fail immediately
     *   if [`PerspectiveViewerElement::load`] has not yet been called.
     *
     * # JavaScript Examples
     *
     * ```javascript
     * const client = await viewer.getClient();
     * ```
     */
    getClient(options?: GetClientOptions | null): Promise<Client>;
    /**
     * Get this viewer's edit port for the named panel's [`Table`] (see
     * [`Table::update`] for details on ports), or the active panel when
     * `panel` is omitted.
     */
    getEditPort(options?: PanelOptions | null): number;
    /**
     * Get the ids of all panels in this viewer's layout, in insertion order.
     */
    getPanelNames(): Array<any>;
    /**
     * Gets a plugin Custom Element with the `name` field, or get the active
     * plugin if no `name` is provided.
     *
     * # Arguments
     *
     * - `name` - The `name` property of a perspective plugin Custom Element,
     *   or `None` for the active plugin's Custom Element.
     */
    getPlugin(name?: string | null): any;
    /**
     * Get render statistics. Some fields of the returned stats object are
     * relative to the last time [`PerspectiveViewerElement::getRenderStats`]
     * was called, ergo calling this method resets these fields.
     *
     * # JavaScript Examples
     *
     * ```javascript
     * const {virtual_fps, actual_fps} = await viewer.getRenderStats();
     * ```
     */
    getRenderStats(options?: PanelOptions | null): any;
    /**
     * Return a [`perspective_js::JsViewWindow`] for the currently selected
     * region of the named panel, or the active panel when `panel` is omitted.
     */
    getSelection(options?: PanelOptions | null): ViewWindow | undefined;
    /**
     * Get the underlying [`Table`] for this viewer (as passed to
     * [`PerspectiveViewerElement::load`] or as the `table` field to
     * [`PerspectiveViewerElement::restore`]).
     *
     * # Arguments
     *
     * - `wait_for_table` - whether to wait for
     *   [`PerspectiveViewerElement::load`] to be called, or fail immediately
     *   if [`PerspectiveViewerElement::load`] has not yet been called.
     *
     * # JavaScript Examples
     *
     * ```javascript
     * const table = await viewer.getTable();
     * ```
     */
    getTable(options?: GetTableOptions | null): Promise<Table>;
    getThemes(): Promise<string[]>;
    /**
     * Get a [`View`] for a panel of this viewer, as currently configured by
     * the user.
     *
     * # Arguments
     *
     * - `mode` - which [`View`] to return:
     *   - `"live"` (default) - the panel's own [`View`], which the viewer
     *     replaces on every config change and deletes when auto-paused or
     *     [`PerspectiveViewerElement::delete`]d, so calls on it may fail with
     *     "View already deleted", it must never be deleted by the caller, and
     *     it rejects with `No View for panel "<name>"` while none is bound
     *     (auto-paused or not yet rendered).
     *   - `"clone"` - a new [`View`] built from the panel's effective config
     *     (global filter included), independent of the render lifecycle, which
     *     the caller owns and must [`View::delete`].
     *   - `"auto"` - `"live"` when the panel has a bound [`View`], else
     *     `"clone"`.
     * - `panel` - the target panel, or the active panel when omitted.
     *
     * Plugins which rely on the live [`View`] for their
     * [`HTMLPerspectiveViewerPluginElement::draw`] implementations should
     * treat "View already deleted" as a _cancellation_ by silently aborting.
     *
     * # JavaScript Examples
     *
     * ```javascript
     * const view = await viewer.getView();
     * ```
     *
     * Export every panel without borrowing the viewer's own [`View`]:
     *
     * ```javascript
     * for (const panel of viewer.getPanelNames()) {
     *     const view = await viewer.getView({ panel, mode: "clone" });
     *     const arrow = await view.to_arrow();
     *     await view.delete();
     * }
     * ```
     */
    getView(options?: GetViewOptions | null): Promise<View>;
    /**
     * Get a copy of the [`ViewConfig`] for the current [`View`]. This is
     * non-blocking as it does not need to access the plugin (unlike
     * [`PerspectiveViewerElement::save`]), and also makes no API calls to the
     * server (unlike [`PerspectiveViewerElement::getView`] followed by
     * [`View::get_config`])
     */
    getViewConfig(options?: PanelOptions | null): Promise<ViewConfig>;
    /**
     * Redraw each panel's plugin from its current `View` without re-creating
     * the view, such as after a command changed state its buttons read; calls
     * within one task run as one.
     *
     * # Arguments
     *
     * - `options.panel` - Limits the redraw to one panel.
     *
     * # JavaScript Examples
     *
     * ```javascript
     * viewer.addEventListener("perspective-command", (e) => {
     *     flagged.add(e.detail.context.hit.id);
     *     viewer.invalidate({ panel: e.detail.context.panel });
     * });
     * ```
     */
    invalidate(options?: PanelOptions | null): Promise<void>;
    /**
     * Dispatch `perspective-command` for the app command `key` picked against
     * `context`, as the context menu does.
     *
     * # JavaScript Examples
     *
     * ```javascript
     * viewer.invokeCommand("ticket", result.context);
     * ```
     */
    invokeCommand(key: string, context: PerspectiveCommandContext): void;
    /**
     * Loads a [`Client`], or optionally [`Table`], or optionally a Javascript
     * `Promise` which returns a [`Client`] or [`Table`], in this viewer.
     *
     * Loading a [`Client`] does not render, but subsequent calls to
     * [`PerspectiveViewerElement::restore`] will use this [`Client`] to look
     * up the proviced `table` name field for the provided
     * [`ViewerConfigUpdate`].
     *
     * Loading a [`Table`] is equivalent to subsequently calling
     * [`Self::restore`] with the `table` field set to [`Table::get_name`], and
     * will render the UI in its default state when [`Self::load`] resolves.
     * If you plan to call [`Self::restore`] anyway, prefer passing a
     * [`Client`] argument to [`Self::load`] as it will conserve one render.
     *
     * When [`PerspectiveViewerElement::load`] resolves, the first frame of the
     * UI + visualization is guaranteed to have been drawn. Awaiting the result
     * of this method in a `try`/`catch` block will capture any errors
     * thrown during the loading process, or from the [`Client`] `Promise`
     * itself.
     *
     * [`PerspectiveViewerElement::load`] may also be called with a [`Table`],
     * which is equivalent to:
     *
     * ```javascript
     * await viewer.load(await table.get_client());
     * await viewer.restore({name: await table.get_name()})
     * ```
     *
     * If you plan to call [`PerspectiveViewerElement::restore`] immediately
     * after [`PerspectiveViewerElement::load`] yourself, as is commonly
     * done when loading and configuring a new `<perspective-viewer>`, you
     * should use a [`Client`] as an argument and set the `table` field in the
     * restore call as
     *
     * A [`Table`] can be created using the
     * [`@perspective-dev/client`](https://www.npmjs.com/package/@perspective-dev/client)
     * library from NPM (see [`perspective_js`] documentation for details).
     *
     * # JavaScript Examples
     *
     * ```javascript
     * import perspective from "@perspective-dev/client";
     *
     * const worker = await perspective.worker();
     * viewer.load(worker);
     * ```
     *
     * ... or
     *
     * ```javascript
     * const table = await worker.table(data, {name: "superstore"});
     * viewer.load(table);
     * ```
     *
     * Complete example:
     *
     * ```javascript
     * const viewer = document.createElement("perspective-viewer");
     * const worker = await perspective.worker();
     *
     * await worker.table("x\n1", {name: "table_one"});
     * await viewer.load(worker);
     * await viewer.restore({table: "table_one", columns: ["x"]});
     * ```
     *
     * ... or, if you don't want to pass your own arguments to `restore`:
     *
     * ```javascript
     * const viewer = document.createElement("perspective-viewer");
     * const worker = await perspective.worker();
     *
     * const table = await worker.table("x\n1", {name: "table_one"});
     * await viewer.load(table);
     * ```
     */
    load(client: Client | Table | Promise<Client | Table>): Promise<void>;
    constructor(elem: HTMLElement);
    /**
     * Evaluate the app's command schema at `location` for each of `refs`,
     * resolved against `frame`, the viewport read of the panel plugin
     * `plugin`; `undefined` when `location` is outside the schema's scopes,
     * no schema is set, or `plugin` is not a live panel's (e.g. its panel is
     * closing while a draw is in flight).
     *
     * # Arguments
     *
     * - `plugin` - The calling plugin element, which identifies its panel.
     * - `location` - The surface being rendered.
     * - `frame` - The plugin's viewport read, as `to_columns_string({ id: true
     *   })` and `column_paths()` returned it.
     * - `refs` - One view row and/or column index per button.
     *
     * # JavaScript Examples
     *
     * ```javascript
     * const results = viewer.queryCommands(this, "datagrid-row", frame, [{ y: 12 }]);
     * ```
     */
    queryCommands(plugin: HTMLElement, location: PerspectiveCommandLocation, frame: PerspectiveViewFrame, refs: PerspectiveHitRef[]): PerspectiveCommands[] | undefined;
    /**
     * Remove the panel with id `name` from the layout, disposing its engines
     * (its `View` is deleted and its `Table` reference released). The last
     * remaining panel cannot be removed (resolves as a no-op). Resolves
     * after the panel's teardown run completes, carrying any teardown
     * error — previously fire-and-forget and silently dropped (invariant
     * I6). See also [`Self::addPanel`].
     */
    removePanel(name: string): Promise<void>;
    /**
     * Reset a panel's `ViewerConfig` to its data-relative default.
     *
     * Without a `panel`, this is ELEMENT-LEVEL: EVERY panel is reset and the
     * cross-filter overlay cleared (symmetric with
     * [`Self::saveWorkspace`] / [`Self::restoreWorkspace`]). With `{panel}`,
     * only that panel is reset — the other panels and the overlay are left
     * untouched.
     *
     * # Arguments
     *
     * - `reset_all` - If set, will clear expressions and column settings as
     *   well, and tear down the element's ENTIRE derived-table state: every
     *   panel bound to a derived `Table` is released to its root table, and
     *   every derivation (pending ones included) is deleted.
     * - `options` - An optional `{panel?: string}`; the panel to reset, or
     *   every panel when omitted.
     *
     * # JavaScript Examples
     *
     * ```javascript
     * await viewer.reset();                     // every panel
     * await viewer.reset(true, {panel: "p1"});  // just "p1", + expressions
     * ```
     */
    reset(reset_all?: boolean | null, options?: PanelOptions | null): Promise<void>;
    /**
     * If this element is in an _errored_ state, this method will clear it and
     * re-render. Calling this method is equivalent to clicking the error reset
     * button in the UI.
     */
    resetError(): Promise<void>;
    /**
     * Set the available theme names available in the status bar UI.
     *
     * Calling [`Self::resetThemes`] may cause the current theme to switch,
     * if e.g. the new theme set does not contain the current theme.
     *
     * # JavaScript Examples
     *
     * Restrict `<perspective-viewer>` theme options to _only_ default light
     * and dark themes, regardless of what is auto-detected from the page's
     * CSS:
     *
     * ```javascript
     * viewer.resetThemes(["Pro Light", "Pro Dark"])
     * ```
     */
    resetThemes(themes?: any[] | null): Promise<void>;
    /**
     * Recalculate the viewer's dimensions and redraw.
     *
     * Use this method to tell `<perspective-viewer>` its dimensions have
     * changed when auto-size mode has been disabled via [`Self::setAutoSize`].
     * [`Self::resize`] resolves when the resize-initiated redraw of this
     * element has completed.
     *
     * # Arguments
     *
     * - `options` - An optional object with the following fields:
     *   - `dimensions` - An optional object `{width, height}` providing
     *     explicit size hints (in pixels) for the plugin container. When
     *     provided, the plugin element will be temporarily sized to these
     *     dimensions during resize, then reset.
     *
     * # JavaScript Examples
     *
     * ```javascript
     * await viewer.resize()
     * await viewer.resize({dimensions: {width: 800, height: 600}})
     * ```
     */
    resize(options?: any | null): Promise<void>;
    /**
     * Restore a single panel from a full/partial
     * [`perspective_js::JsViewConfig`] (its user-configurable state, including
     * the `Table` name) — the active panel, or a specific panel via the
     * optional `{panel}` selector.
     *
     * If `panel` names no existing panel, a NEW panel is created with that id
     * and the config restored into it (an upsert). Creation REQUIRES a
     * `table` — the same rule [`Self::addPanel`] enforces in its argument
     * type — and a would-create call without one REJECTS before any state
     * (including `settings`) is applied: with no panel to target and no
     * `table`, the patch has no data arrival path. In particular, on an
     * element with zero panels every `restore` must carry a `table`.
     *
     * On an empty element with a pending [`Self::load`] whose payload is not
     * yet classified, the active-target form (no `panel`) instead claims and
     * restores into that load's reserved first panel — see [`Self::load`].
     *
     * This restores a SINGLE panel; a workspace config (with a `panels`
     * map) must be applied via [`Self::restoreWorkspace`] — its `panels` /
     * `layout` keys are rejected here, as is any key the config format does
     * not define; a rejected config stamped by another release names that
     * release in the error (upgrade those with `perspective-migrate`).
     *
     * One of the best ways to use [`Self::restore`] is by first configuring
     * a `<perspective-viewer>` as you wish, then using either the `Debug`
     * panel or "Copy" -> "config.json" from the toolbar menu to snapshot
     * the [`Self::restore`] argument as JSON.
     *
     * # Arguments
     *
     * - `update` - The config to restore to, as returned by [`Self::save`].
     * - `options.panel` - The panel to target, or the active panel when
     *   omitted.
     * - `options.suppress_errors` - when `true`, a config that was applied and
     *   then failed to render only rejects the returned `Promise`, without
     *   raising the panel's visible error state.
     * - `options.wait_for_table` - when `true`, a `table` no loaded client
     *   hosts yet leaves the panel empty and pending until the table is
     *   created, instead of the default error.
     *
     * # JavaScript Examples
     *
     * Loads a default plugin for the table named `"superstore"`:
     *
     * ```javascript
     * await viewer.restore({table: "superstore"});
     * ```
     *
     * Apply a `group_by` to the same `viewer` element, without
     * modifying/resetting other fields - you can omit the `table` field,
     * this has already been set once and is not modified:
     *
     * ```javascript
     * await viewer.restore({group_by: ["State"]});
     * ```
     */
    restore(update: ViewerConfigUpdate, options?: RestoreOptions | null): Promise<void>;
    /**
     * Apply a [`WorkspaceConfigUpdate`] to the element — the multi-panel
     * counterpart of [`Self::restore`] and like it a field-wise update, where
     * an absent field is unchanged, `null` resets and a value replaces.
     *
     * # Arguments
     *
     * - `update` - The workspace config update: a [`Self::saveWorkspace`]
     *   token replaces every panel (`panels` is the whole set), while a token
     *   without `panels` keeps them and `layout`, `active` and `masters` name
     *   them by their existing ids.
     * - `options.wait_for_table` - when `true`, a panel whose `table` no
     *   loaded client hosts yet is created empty and pending until the table
     *   is created, instead of the default error.
     *
     * # JavaScript Examples
     *
     * ```javascript
     * await viewer.restoreWorkspace(await otherViewer.saveWorkspace());
     * ```
     *
     * Cross-filter the current panels without re-creating them:
     *
     * ```javascript
     * await viewer.restoreWorkspace({ global_filters: [["Region", "==", "West"]] });
     * ```
     */
    restoreWorkspace(update: WorkspaceConfigUpdate, options?: RestoreWorkspaceOptions | null): Promise<void>;
    /**
     * Restyle all plugins from current document.
     *
     * <div class="warning">
     *
     * [`Self::restyleElement`] _must_ be called for many runtime changes to
     * CSS properties to be reflected in an already-rendered
     * `<perspective-viewer>`, including a `prefers-color-scheme` change
     * under a preference-aware theme such as `"Pro"`.
     *
     * </div>
     *
     * # JavaScript Examples
     *
     * ```javascript
     * viewer.style = "--psp--color: red";
     * await viewer.restyleElement();
     * ```
     */
    restyleElement(): Promise<void>;
    /**
     * Save a single panel's user-configurable state as a [`ViewerConfig`], one
     * which can be restored via [`Self::restore`] — the active panel, or a
     * specific panel via the optional `{panel}` selector.
     *
     * This saves a SINGLE panel; to snapshot the ENTIRE element (every panel +
     * layout + cross-filters) use [`Self::saveWorkspace`].
     *
     * # Arguments
     *
     * - `options` - An optional `{panel?: string}`; the panel to save, or the
     *   active panel when omitted.
     *
     * # JavaScript Examples
     *
     * Get the current `group_by` setting:
     *
     * ```javascript
     * const {group_by} = await viewer.save();
     * ```
     *
     * Reset workflow attached to an external button `myResetButton`:
     *
     * ```javascript
     * const token = await viewer.save();
     * myResetButton.addEventListener("click", async () => {
     *     await viewer.restore(token);
     * });
     * ```
     */
    save(options?: PanelOptions | null): Promise<ViewerConfig>;
    /**
     * Save the ENTIRE element to a [`WorkspaceConfig`]
     * (`{version, active?, layout, panels, palette?, ...}`) — the
     * multi-panel counterpart of [`Self::save`]. Unlike [`Self::save`]
     * (which emits a single `ViewerConfig` for one panel), this ALWAYS
     * emits the workspace format, restorable via
     * [`Self::restoreWorkspace`].
     *
     * # JavaScript Examples
     *
     * ```javascript
     * const token = await viewer.saveWorkspace();
     * await viewer.restoreWorkspace(token);
     * ```
     */
    saveWorkspace(options?: SaveWorkspaceOptions | null): Promise<WorkspaceConfig>;
    /**
     * Make the panel with id `name` the active panel, re-targeting the
     * settings panel and status-bar toolbar (and the root's
     * session/renderer subscriptions) to its engines. Resolves after the
     * activation-chrome redraws on both sides of the switch have completed
     * (invariant I6).
     */
    setActivePanel(name: string): Promise<void>;
    /**
     * Sets the auto-pause behavior of this component.
     *
     * When `true`, this `<perspective-viewer>` will skip rendering
     * whenever it cannot be seen — tracked via an `IntersectionObserver`
     * on itself (scrolled out of the viewport, `display: none`) combined
     * with the document's page visibility (backgrounded browser tab,
     * minimized window). Auto-pause is enabled by default.
     *
     * # Arguments
     *
     * - `autopause` Whether to enable `auto-pause` behavior or not.
     *
     * # JavaScript Examples
     *
     * Disable auto-size behavior:
     *
     * ```javascript
     * viewer.setAutoPause(false);
     * ```
     */
    setAutoPause(autopause: boolean): Promise<void>;
    /**
     * Sets the auto-size behavior of this component.
     *
     * When `true`, this `<perspective-viewer>` will register a
     * `ResizeObserver` on itself and call [`Self::resize`] whenever its own
     * dimensions change. However, when embedded in a larger application
     * context, you may want to call [`Self::resize`] manually to avoid
     * over-rendering; in this case auto-sizing can be disabled via this
     * method. Auto-size behavior is enabled by default.
     *
     * # Arguments
     *
     * - `autosize` - Whether to enable `auto-size` behavior or not.
     *
     * # JavaScript Examples
     *
     * Disable auto-size behavior:
     *
     * ```javascript
     * viewer.setAutoSize(false);
     * ```
     */
    setAutoSize(autosize: boolean): void;
    /**
     * Set the function that declares this viewer's custom commands, replacing
     * any previously set, and re-query every plugin's command buttons when it
     * or its scopes changed.
     *
     * # Arguments
     *
     * - `schema` - A synchronous function from a command context to a `{
     *   commands }` list, or `null` to remove the current one.
     * - `options.scopes` - The surfaces the schema is evaluated for,
     *   `["context-menu"]` when omitted.
     *
     * # JavaScript Examples
     *
     * ```javascript
     * await viewer.setCommandSchema(
     *     (ctx) => ({
     *         commands: [{ kind: "Command", key: "hello", label: "Hello" }],
     *     }),
     *     { scopes: ["context-menu", "datagrid-row"] },
     * );
     * ```
     */
    setCommandSchema(schema?: PerspectiveCommandSchema | null, options?: CommandSchemaOptions | null): Promise<void>;
    /**
     * Set the selection [`perspective_js::JsViewWindow`] for the named panel,
     * or the active panel when `panel` is omitted.
     */
    setSelection(window?: ViewWindow | null, options?: PanelOptions | null): void;
    /**
     * Determines the render throttling behavior. Can be an integer, for
     * millisecond window to throttle render event; or, if `None`, adaptive
     * throttling will be calculated from the measured render time of the
     * last 5 frames.
     *
     * # Arguments
     *
     * - `throttle` - The throttle rate in milliseconds (f64), or `None` for
     *   adaptive throttling.
     *
     * # JavaScript Examples
     *
     * Only draws at most 1 frame/sec:
     *
     * ```rust
     * viewer.setThrottle(1000);
     * ```
     */
    setThrottle(val?: number | null): void;
    /**
     * Open a menu of `commands` at viewport `point`, dispatching
     * `perspective-command` with `context` for a pick; resolves when the menu
     * closes.
     *
     * # JavaScript Examples
     *
     * ```javascript
     * await viewer.showCommandMenu(result.context, group.commands, { x: e.clientX, y: e.clientY });
     * ```
     */
    showCommandMenu(context: PerspectiveCommandContext, commands: CommandSpec[], point: { x: number; y: number }): Promise<void>;
    /**
     * Asynchronously opens the column settings for a specific column.
     * When finished, the `<perspective-viewer>` element will emit a
     * "perspective-toggle-column-settings" CustomEvent.
     * The event's details property has two fields: `{open: bool, column_name?:
     * string}`. The CustomEvent is also fired whenever the user toggles the
     * sidebar manually.
     */
    toggleColumnSettings(column_name: string, options?: PanelOptions | null): Promise<void>;
    /**
     * Toggle (or force) the config panel open/closed.
     *
     * # Arguments
     *
     * - `force` - Force the state of the panel open or closed, or `None` to
     *   toggle.
     *
     * # JavaScript Examples
     *
     * ```javascript
     * await viewer.toggleConfig();
     * ```
     */
    toggleConfig(force?: boolean | null): Promise<void>;
    /**
     * Toggle (or force) the workspace panel open/closed.
     *
     * # Arguments
     *
     * - `force` - Force the state of the panel open or closed, or `None` to
     *   toggle.
     *
     * # JavaScript Examples
     *
     * ```javascript
     * await viewer.toggleWorkspaceConfig();
     * ```
     */
    toggleWorkspaceConfig(force?: boolean | null): Promise<void>;
}

export class ProxySession {
    free(): void;
    [Symbol.dispose](): void;
    close(): Promise<void>;
    handle_request(value: any): Promise<void>;
    constructor(client: Client, on_response: Function);
}

export class Table {
    private constructor();
    free(): void;
    [Symbol.dispose](): void;
    __getClassname(): string;
    /**
     * Removes all the rows in the [`Table`], but preserves everything else
     * including the schema, index, and any callbacks or registered
     * [`View`] instances.
     *
     * Calling [`Table::clear`], like [`Table::update`] and [`Table::remove`],
     * will trigger an update event to any registered listeners via
     * [`View::on_update`].
     */
    clear(): Promise<void>;
    /**
     * Returns the column names of this [`Table`] in "natural" order (the
     * ordering implied by the input format).
     *
     *  # JavaScript Examples
     *
     *  ```javascript
     *  const columns = await table.columns();
     *  ```
     */
    columns(): Promise<any>;
    /**
     * Delete this [`Table`] and cleans up associated resources.
     *
     * [`Table`]s do not stop consuming resources or processing updates when
     * they are garbage collected in their host language - you must call
     * this method to reclaim these.
     *
     * # Arguments
     *
     * - `options` An options dictionary.
     *     - `lazy` Whether to delete this [`Table`] _lazily_. When false (the
     *       default), the delete will occur immediately, assuming it has no
     *       [`View`] instances registered to it (which must be deleted first,
     *       otherwise this method will throw an error). When true, the
     *       [`Table`] will only be marked for deltion once its [`View`]
     *       dependency count reaches 0.
     *
     * # JavaScript Examples
     *
     * ```javascript
     * const table = await client.table("x,y\n1,2\n3,4");
     *
     * // ...
     *
     * await table.delete({ lazy: true });
     * ```
     */
    delete(options?: DeleteOptions | null): Promise<void>;
    /**
     * Validate a complete view config against this table and report the
     * schema a [`View`] built from it would have, WITHOUT creating one.
     *
     * # JavaScript Examples
     *
     * ```javascript
     * const verdict = await table.describe({
     *     columns: ["Sales", "margin"],
     *     group_by: ["Region"],
     *     expressions: { margin: '"Profit" / "Sales"' },
     * });
     *
     * if ("view_schema" in verdict) {
     *     const view = await table.view(config);
     * }
     * ```
     */
    describe(config?: ViewConfigUpdate | null): Promise<any>;
    /**
     * Get a copy of the [`Client`] this [`Table`] came from.
     */
    get_client(): Promise<Client>;
    /**
     * Returns the features supported by the server hosting this [`Table`].
     */
    get_features(): Promise<Features>;
    /**
     * Returns the name of the index column for the table.
     *
     * # JavaScript Examples
     *
     * ```javascript
     * const table = await client.table("x,y\n1,2\n3,4", { index: "x" });
     * const index = await table.get_index(); // "x"
     * const table2 = await client.table(data, { index: ["x", "y"] });
     * const index2 = await table2.get_index(); // ["x", "y"]
     * ```
     */
    get_index(): Promise<string | string[] | undefined>;
    /**
     * Returns the user-specified row limit for this table.
     */
    get_limit(): Promise<number | undefined>;
    /**
     * Returns the user-specified name for this table, or the auto-generated
     * name if a name was not specified when the table was created.
     */
    get_name(): Promise<string>;
    /**
     * Create a unique channel ID on this [`Table`], which allows
     * `View::on_update` callback calls to be associated with the
     * `Table::update` which caused them.
     */
    make_port(): Promise<number>;
    /**
     * Returns the metadata this [`Table`] was created with (its
     * `TableInitOptions.metadata`), empty when it has none.
     *
     * # JavaScript Examples
     *
     * ```javascript
     * const metadata = await table.metadata();
     * console.log(metadata.description, metadata.columns?.["Sales"]?.description);
     * ```
     */
    metadata(): Promise<TableMetadata>;
    /**
     * Register a callback which is called exactly once, when this [`Table`] is
     * deleted with the [`Table::delete`] method.
     *
     * [`Table::on_delete`] resolves when the subscription message is sent, not
     * when the _delete_ event occurs.
     */
    on_delete(on_delete: Function): Promise<number>;
    /**
     * Removes rows from this [`Table`] with the `index` column values
     * supplied.
     *
     * # Arguments
     *
     * - `indices` - A list of `index` column values for rows that should be
     *   removed. For a composite `index`, each entry is an array of the index
     *   column values in key order.
     *
     * # JavaScript Examples
     *
     * ```javascript
     * await table.remove([1, 2, 3]);
     * await composite_table.remove([["AAPL", "Tech"], ["MSFT", "Tech"]]);
     * ```
     */
    remove(value: any, options?: UpdateOptions | null): Promise<void>;
    /**
     * Removes a listener with a given ID, as returned by a previous call to
     * [`Table::on_delete`].
     */
    remove_delete(callback_id: number): Promise<void>;
    /**
     * Replace all rows in this [`Table`] with the input data, coerced to this
     * [`Table`]'s existing [`perspective_client::Schema`], notifying any
     * derived [`View`] and [`View::on_update`] callbacks.
     *
     * Calling [`Table::replace`] is an easy way to replace _all_ the data in a
     * [`Table`] without losing any derived [`View`] instances or
     * [`View::on_update`] callbacks. [`Table::replace`] does _not_ infer
     * data types like [`Client::table`] does, rather it _coerces_ input
     * data to the `Schema` like [`Table::update`]. If you need a [`Table`]
     * with a different `Schema`, you must create a new one.
     *
     * # JavaScript Examples
     *
     * ```javascript
     * await table.replace("x,y\n1,2");
     * ```
     */
    replace(input: any, options?: UpdateOptions | null): Promise<void>;
    /**
     * Returns a table's [`Schema`], a mapping of column names to column types.
     *
     * The mapping of a [`Table`]'s column names to data types is referred to
     * as a [`Schema`]. Each column has a unique name and a data type, one
     * of:
     *
     * - `"boolean"` - A boolean type
     * - `"date"` - A timesonze-agnostic date type (month/day/year)
     * - `"datetime"` - A millisecond-precision datetime type in the UTC
     *   timezone
     * - `"float"` - A 64 bit float
     * - `"integer"` - A signed 32 bit integer (the integer type supported by
     *   JavaScript)
     * - `"string"` - A [`String`] data type (encoded internally as a
     *   _dictionary_)
     *
     * Note that all [`Table`] columns are _nullable_, regardless of the data
     * type.
     */
    schema(): Promise<Record<string, ColumnType>>;
    /**
     * Returns the number of rows in a [`Table`].
     */
    size(): Promise<number>;
    /**
     * Updates the rows of this table and any derived [`View`] instances.
     *
     * Calling [`Table::update`] will trigger the [`View::on_update`] callbacks
     * register to derived [`View`], and the call itself will not resolve until
     * _all_ derived [`View`]'s are notified.
     *
     * When updating a [`Table`] with an `index`, [`Table::update`] supports
     * partial updates, by omitting columns from the update data.
     *
     * # Arguments
     *
     * - `input` - The input data for this [`Table`]. The schema of a [`Table`]
     *   is immutable after creation, so this method cannot be called with a
     *   schema.
     * - `options` - Options for this update step - see [`UpdateOptions`].
     *
     * # JavaScript Examples
     *
     * ```javascript
     * await table.update("x,y\n1,2");
     * ```
     */
    update(input: string | ArrayBuffer | Record<string, unknown[]> | Record<string, unknown>[] | Record<string, ColumnType>, options?: UpdateOptions | null): Promise<void>;
    /**
     * Validates the given expressions.
     */
    validate_expressions(exprs: any): Promise<any>;
    /**
     * Create a new [`View`] from this table with a specified
     * [`ViewConfigUpdate`].
     *
     * See [`View`] struct.
     *
     * # JavaScript Examples
     *
     * ```javascript
     * const view = await table.view({
     *     columns: ["Sales"],
     *     aggregates: { Sales: "sum" },
     *     group_by: ["Region", "Country"],
     *     filter: [["Category", "in", ["Furniture", "Technology"]]],
     * });
     * ```
     */
    view(config?: ViewConfigUpdate | null): Promise<View>;
}

/**
 * The [`View`] struct is Perspective's query and serialization interface. It
 * represents a query on the `Table`'s dataset and is always created from an
 * existing `Table` instance via the [`Table::view`] method.
 *
 * [`View`]s are immutable with respect to the arguments provided to the
 * [`Table::view`] method; to change these parameters, you must create a new
 * [`View`] on the same [`Table`]. However, each [`View`] is _live_ with
 * respect to the [`Table`]'s data, and will (within a conflation window)
 * update with the latest state as its parent [`Table`] updates, including
 * incrementally recalculating all aggregates, pivots, filters, etc. [`View`]
 * query parameters are composable, in that each parameter works independently
 * _and_ in conjunction with each other, and there is no limit to the number of
 * pivots, filters, etc. which can be applied.
 */
export class View {
    private constructor();
    free(): void;
    [Symbol.dispose](): void;
    __get_model(): View;
    __unsafe_get_name(): string;
    /**
     * Collapses the `group_by` row at `row_index`.
     */
    collapse(row_index: number): Promise<number>;
    /**
     * Returns this [`View`]'s column header area for `window`, transposed as
     * `area[level][column]`.
     *
     * A column path shows the columns that a given cell belongs to after
     * pivots are applied. The area is rectangular with one level per
     * `split_by` plus one: a column's split values occupy the leading levels
     * and its name always occupies the last, so a subtotal or grand total
     * under `split_rollup_mode: "rollup"` reads `null` at the levels it does
     * not pivot on. Values keep their column's type - a `datetime` split value
     * is epoch milliseconds, not text - so formatting them is the caller's
     * choice.
     *
     * `window` slices the *column* axis; the number of levels does not depend
     * on it.
     */
    column_paths(window?: ColumnWindow | null): Promise<(string | number | boolean | null)[][]>;
    /**
     * Delete this [`View`] and clean up all resources associated with it.
     * [`View`] objects do not stop consuming resources or processing
     * updates when they are garbage collected - you must call this method
     * to reclaim these.
     */
    delete(): Promise<void>;
    /**
     * Returns this [`View`]'s _dimensions_, row and column count, as well as
     * those of the [`crate::Table`] from which it was derived.
     *
     * - `num_table_rows` - The number of rows in the underlying
     *   [`crate::Table`].
     * - `num_table_columns` - The number of columns in the underlying
     *   [`crate::Table`] (including the `index` column if this
     *   [`crate::Table`] was constructed with one).
     * - `num_view_rows` - The number of rows in this [`View`]. If this
     *   [`View`] has a `group_by` clause, `num_view_rows` will also include
     *   aggregated rows.
     * - `num_view_columns` - The number of columns in this [`View`]. If this
     *   [`View`] has a `split_by` clause, `num_view_columns` will include all
     *   _column paths_, e.g. the number of `columns` clause times the number
     *   of `split_by` groups.
     */
    dimensions(): Promise<any>;
    /**
     * Expand the `group_by` row at `row_index`.
     */
    expand(row_index: number): Promise<number>;
    /**
     * The expression schema of this [`View`], which contains only the
     * expressions created on this [`View`]. See [`View::schema`] for
     * details.
     */
    expression_schema(): Promise<any>;
    /**
     * A copy of the config object passed to the [`Table::view`] method which
     * created this [`View`].
     */
    get_config(): Promise<any>;
    /**
     * Calculates the [min, max] of the leaf nodes of a column `column_name`.
     *
     * # Returns
     *
     * A tuple of [min, max], whose types are column and aggregate dependent.
     */
    get_min_max(name: string): Promise<Array<any>>;
    /**
     * The number of aggregated columns in this [`View`]. This is affected by
     * the "split_by" configuration parameter supplied to this view's
     * contructor.
     *
     * # Returns
     *
     * The number of aggregated columns.
     */
    num_columns(): Promise<number>;
    /**
     * The number of aggregated rows in this [`View`]. This is affected by the
     * "group_by" configuration parameter supplied to this view's contructor.
     *
     * # Returns
     *
     * The number of aggregated rows.
     */
    num_rows(): Promise<number>;
    /**
     * Register a callback with this [`View`]. Whenever the [`View`] is
     * deleted, this callback will be invoked.
     */
    on_delete(on_delete: Function): Promise<number>;
    /**
     * Register a callback which is invoked whenever rows leave this
     * [`View`], with an object containing `port_id`, `indices` (their keys
     * as an Arrow of one column per key column named after it) and `cause`,
     * one of `"key"`, `"filter"` or `"group"`.
     *
     * For a [`View`] without `group_by` the keys are the `index` columns of
     * the [`Table`], which must have one: `"key"` when [`Table::remove`]
     * removed them ([`Table::replace`] reports the keys it does not
     * re-supply and [`Table::clear`] every key) and `"filter"` when
     * [`Table::update`] moved them outside the [`View`]'s `filter`. For a
     * [`View`] with `group_by` the keys are the `group_by` columns of each
     * group which no longer has any rows, `"group"`, `null` below the
     * group's depth. It fires once per cause per update step.
     *
     * # JavaScript Examples
     *
     * ```javascript
     * const id = await view.on_remove(({ indices, port_id, cause }) => {
     *     replica.remove(indices);
     * });
     * ```
     */
    on_remove(on_remove_js: (data: OnRemoveData) => void): Promise<number>;
    /**
     * Register a callback with this [`View`]. Whenever the view's underlying
     * table emits an update, this callback will be invoked with an object
     * containing `port_id`, indicating which port the update fired on, and
     * optionally `delta`, which is the new data that was updated for each
     * cell or each row (as an Arrow).
     *
     * # Arguments
     *
     * - `on_update` - A callback function invoked on update, which receives an
     *   object with two keys: `port_id`, indicating which port the update was
     *   triggered on, and `delta`, whose value is dependent on the mode
     *   parameter.
     * - `options` - If this is provided as `{mode: "row"}`, then `delta` is an
     *   Arrow of the updated rows. Otherwise `delta` will be `null`.
     *
     * # JavaScript Examples
     *
     * ```javascript
     * view.on_update((updated) => console.log(updated.port_id));
     * ```
     *
     * ```javascript
     * view.on_update((updated) => console.log(updated.delta), { mode: "row" });
     * ```
     */
    on_update(on_update_js: (data: OnUpdateData) => void, options?: OnUpdateOptions | null): Promise<number>;
    /**
     * Unregister a previously registered [`View::on_delete`] callback.
     */
    remove_delete(callback_id: number): Promise<void>;
    /**
     * Unregister a previously registered [`View::on_remove`] callback.
     *
     * # Arguments
     *
     * - `id` - A callback `id` as returned by a reciprocal call to
     *   [`View::on_remove`].
     */
    remove_remove(callback_id: number): Promise<void>;
    /**
     * Unregister a previously registered update callback with this [`View`].
     *
     * # Arguments
     *
     * - `id` - A callback `id` as returned by a recipricol call to
     *   [`View::on_update`].
     */
    remove_update(callback_id: number): Promise<void>;
    /**
     * The schema of this [`View`].
     *
     * The [`View`] schema differs from the `schema` returned by
     * [`Table::schema`]; it may have different column names due to
     * `expressions` or `columns` configs, or it maye have _different
     * column types_ due to the application og `group_by` and `aggregates`
     * config. You can think of [`Table::schema`] as the _input_ schema and
     * [`View::schema`] as the _output_ schema of a Perspective pipeline.
     */
    schema(): Promise<any>;
    /**
     * Set expansion `depth` of the `group_by` tree.
     */
    set_depth(depth: number): Promise<void>;
    /**
     * Serializes a [`View`] to the Apache Arrow data format.
     *
     * # Arguments
     *
     * - `window` - a [`ViewWindow`]; its `compression` key selects Arrow IPC
     *   body compression, `"lz4"` or `"zstd"` (uncompressed when omitted).
     *
     * # JavaScript Examples
     *
     * ```javascript
     * const arrow = await view.to_arrow({ compression: "zstd" });
     * ```
     */
    to_arrow(window?: ViewWindow | null): Promise<ArrayBuffer>;
    /**
     * Serializes this [`View`] to JavaScript objects in a column-oriented
     * format.
     */
    to_columns(window?: ViewWindow | null): Promise<object>;
    /**
     * Serializes this [`View`] to a string of JSON data. Useful if you want to
     * save additional round trip serialize/deserialize cycles.
     */
    to_columns_string(window?: ViewWindow | null): Promise<string>;
    /**
     * Serializes this [`View`] to CSV data in a standard format.
     */
    to_csv(window?: ViewWindow | null): Promise<string>;
    /**
     * Serializes this [`View`] to JavaScript objects in a row-oriented
     * format.
     */
    to_json(window?: ViewWindow | null): Promise<Array<any>>;
    /**
     * Render this `View` as a JSON string.
     */
    to_json_string(window?: ViewWindow | null): Promise<string>;
    /**
     * Renders this [`View`] as an [NDJSON](https://github.com/ndjson/ndjson-spec)
     * formatted [`String`].
     */
    to_ndjson(window?: ViewWindow | null): Promise<string>;
    /**
     * Fetches columns from the [`View`] in Arrow format, decodes them, and
     * passes typed array views to `callback`. All arrays are only valid for
     * the duration of the callback — if `callback` returns a `Promise`, it
     * is awaited before the backing Arrow buffer is released, so async
     * callbacks may use the views for the full duration of the awaited
     * work (e.g. across an `await requestAnimationFrame`-backed promise).
     *
     * # Arguments
     *
     * - `window` - Optional [`TypedArrayWindow`] controlling row/column
     *   windowing and output options (e.g., `float32` mode).
     * - `callback` - A JS function called with `(names: string[], values:
     *   TypedArray[], validities: (Uint8Array|null)[], dictionaries:
     *   (string[]|null)[]) => void | Promise<void>`.
     */
    with_typed_arrays(window: TypedArrayWindow | null | undefined, callback: Function): Promise<void>;
}

export class VirtualDataSlice {
    free(): void;
    [Symbol.dispose](): void;
    fromArrowIpc(ipc: Uint8Array): void;
    constructor(config: ViewConfigUpdate);
    setBooleanCol(name: string, index: number, val: any, group_by_index?: number | null): void;
    setCol(dtype: string, name: string, index: number, val: any, group_by_index?: number | null): void;
    setDatetimeCol(name: string, index: number, val: any, group_by_index?: number | null): void;
    setFloatCol(name: string, index: number, val: any, group_by_index?: number | null): void;
    setIntegerCol(name: string, index: number, val: any, group_by_index?: number | null): void;
    setStringCol(name: string, index: number, val: any, group_by_index?: number | null): void;
}

export class VirtualServer {
    free(): void;
    [Symbol.dispose](): void;
    handleRequest(bytes: Uint8Array): Promise<Uint8Array>;
    constructor(handler: VirtualServerHandler, options?: any | null);
}

/**
 * The viewer's canonical gradient value for `stops`, sorted with every
 * position explicit to 0.1%.
 *
 * # JavaScript Examples
 *
 * ```javascript
 * const css = viewer.plugin_utils.css_gradient([
 *     { color: "#000000", offset: 0 },
 *     { color: "#ffffff", offset: 1 },
 * ]);
 * ```
 */
export function css_gradient(stops: Array<{ color: string; offset: number }>): string;

/**
 * The viewer's canonical palette value for `colors`, with no positions.
 *
 * # JavaScript Examples
 *
 * ```javascript
 * const css = viewer.plugin_utils.css_palette(["#ff0000", "#00ff00"]);
 * ```
 */
export function css_palette(colors: string[]): string;

/**
 * The `columns_config` defaults set by [`setColumnConfigDefaults`], one entry
 * per slot.
 */
export function getColumnConfigDefaults(): Array<{ plugin?: string; type?: ColumnType; defaults: Record<string, unknown> }>;

/**
 * The `plugin_config` defaults set by [`setPluginConfigDefaults`], one entry
 * per slot.
 */
export function getPluginConfigDefaults(): Array<{ plugin?: string; defaults: Record<string, unknown> }>;

export function get_wasm_module(): WebAssembly.Module;

export function get_worker_url(): URL;

/**
 * Register this crate's Custom Elements in the browser's current session.
 *
 * This must occur before calling any public API methods on these Custom
 * Elements from JavaScript, as the methods themselves won't be defined yet.
 * By default, this crate does not register `PerspectiveViewerElement` (as to
 * preserve backwards-compatible synchronous API).
 */
export function init(module: WebAssembly.Module, url: URL, plugin_utils: unknown): void;

/**
 * The channels of a color literal of the viewer's config grammar (`#rgb`,
 * `#rgba`, `#rrggbb`, `#rrggbbaa`, `rgb()` or `rgba()`, alpha ignored), or
 * `undefined` for anything else.
 *
 * # JavaScript Examples
 *
 * ```javascript
 * const [r, g, b] = viewer.plugin_utils.parse_css_color("rgb(255, 0, 0)");
 * ```
 */
export function parse_css_color(src: string): RGB | undefined;

/**
 * The stops of a gradient value of the viewer's config grammar, a
 * `linear-gradient()` of at least two color literals with optional `%`
 * positions, sorted with every position resolved, or `undefined` for
 * anything else, including a `var()` reference.
 *
 * # JavaScript Examples
 *
 * ```javascript
 * const stops = viewer.plugin_utils.parse_css_gradient(
 *     "linear-gradient(to right, #000, #fff 80%)",
 * );
 * ```
 */
export function parse_css_gradient(src: string): GradientStopRgb[] | undefined;

/**
 * The colors of a palette value of the viewer's config grammar, a
 * `linear-gradient()` of color literals with no positions, or `undefined`
 * for anything else, including a `var()` reference.
 *
 * # JavaScript Examples
 *
 * ```javascript
 * const colors = viewer.plugin_utils.parse_css_palette(
 *     "linear-gradient(to right, #f00, #0f0)",
 * );
 * ```
 */
export function parse_css_palette(src: string): RGB[] | undefined;

/**
 * Register a plugin globally.
 */
export function registerPlugin(name: string): void;

/**
 * Merge `defaults` into the `columns_config` defaults every
 * `<perspective-viewer>` on the page applies, where a `null` value removes a
 * default and a `null` `defaults` clears the slot.
 *
 * # Arguments
 *
 * - `defaults` - Values keyed like one `columns_config` entry, or `null`.
 * - `options.plugin` - Limits the defaults to the named plugin.
 * - `options.type` - Limits the defaults to columns of this view type.
 *
 * # JavaScript Examples
 *
 * ```javascript
 * customElements
 *     .get("perspective-viewer")
 *     .setColumnConfigDefaults({date_format: {timeZone: "UTC"}}, {type: "datetime"});
 * ```
 */
export function setColumnConfigDefaults(defaults: Record<string, unknown> | null, options?: ColumnConfigDefaultsOptions | null): void;

/**
 * Merge `defaults` into the `plugin_config` defaults every
 * `<perspective-viewer>` on the page applies, where a `null` value removes a
 * default and a `null` `defaults` clears the slot.
 *
 * # Arguments
 *
 * - `defaults` - Values keyed like `plugin_config`, or `null`.
 * - `options.plugin` - Limits the defaults to the named plugin.
 *
 * # JavaScript Examples
 *
 * ```javascript
 * customElements.get("perspective-viewer").setPluginConfigDefaults({group_pad: 10});
 * ```
 */
export function setPluginConfigDefaults(defaults: Record<string, unknown> | null, options?: ConfigDefaultsOptions | null): void;

/**
 * The source column name of a `split_by` column path, its last `|`
 * separated segment.
 *
 * # JavaScript Examples
 *
 * ```javascript
 * console.log(viewer.plugin_utils.source_column("East|Sales"));
 * ```
 */
export function source_column(path: string): string;

export type InitInput = RequestInfo | URL | Response | BufferSource | WebAssembly.Module;

export interface InitOutput {
    readonly memory: WebAssembly.Memory;
    readonly __wbg_formatter_free: (a: number, b: number) => void;
    readonly __wbg_perspectivedebugpluginelement_free: (a: number, b: number) => void;
    readonly __wbg_perspectiveviewerelement_free: (a: number, b: number) => void;
    readonly css_gradient: (a: number, b: any) => void;
    readonly css_palette: (a: number, b: number, c: number) => void;
    readonly date_format_modifiers: (a: number, b: number) => void;
    readonly formatter: (a: number, b: number, c: number, d: number, e: number) => void;
    readonly formatter_format: (a: number, b: number, c: number) => void;
    readonly formatter_format_column: (a: number, b: number, c: number) => any;
    readonly formatter_format_strings: (a: number, b: number, c: number) => any;
    readonly getColumnConfigDefaults: (a: number) => void;
    readonly getPluginConfigDefaults: (a: number) => void;
    readonly get_wasm_module: (a: number) => void;
    readonly get_worker_url: (a: number) => void;
    readonly has_date_format_shape: (a: number, b: number) => void;
    readonly init: (a: any, b: any, c: any) => void;
    readonly parse_css_color: (a: number, b: number) => any;
    readonly parse_css_gradient: (a: number, b: number) => any;
    readonly parse_css_palette: (a: number, b: number) => any;
    readonly perspectivedebugpluginelement_clear: (a: number) => any;
    readonly perspectivedebugpluginelement_config_column_names: (a: number) => any;
    readonly perspectivedebugpluginelement_connectedCallback: (a: number) => void;
    readonly perspectivedebugpluginelement_draw: (a: number, b: number) => any;
    readonly perspectivedebugpluginelement_name: (a: number, b: number) => void;
    readonly perspectivedebugpluginelement_new: (a: any) => number;
    readonly perspectivedebugpluginelement_restore: (a: number, b: number, c: number) => void;
    readonly perspectivedebugpluginelement_save: (a: number, b: number) => void;
    readonly perspectivedebugpluginelement_select_mode: (a: number, b: number) => void;
    readonly perspectivedebugpluginelement_update: (a: number, b: number) => any;
    readonly perspectiveviewerelement___get_model: (a: number) => number;
    readonly perspectiveviewerelement_addPanel: (a: number, b: any, c: number) => any;
    readonly perspectiveviewerelement_agentConfig: (a: number, b: number, c: any) => void;
    readonly perspectiveviewerelement_agentPrompt: (a: number, b: number, c: number) => any;
    readonly perspectiveviewerelement_agentReset: (a: number) => any;
    readonly perspectiveviewerelement_connectedCallback: (a: number, b: number) => void;
    readonly perspectiveviewerelement_copy: (a: number, b: number) => any;
    readonly perspectiveviewerelement_delete: (a: number) => any;
    readonly perspectiveviewerelement_download: (a: number, b: number) => any;
    readonly perspectiveviewerelement_eject: (a: number, b: number) => any;
    readonly perspectiveviewerelement_export: (a: number, b: number) => any;
    readonly perspectiveviewerelement_flush: (a: number) => any;
    readonly perspectiveviewerelement_getActivePanel: (a: number) => any;
    readonly perspectiveviewerelement_getAllPlugins: (a: number) => any;
    readonly perspectiveviewerelement_getClient: (a: number, b: number) => any;
    readonly perspectiveviewerelement_getEditPort: (a: number, b: number, c: number) => void;
    readonly perspectiveviewerelement_getPanelNames: (a: number) => any;
    readonly perspectiveviewerelement_getPlugin: (a: number, b: number, c: number, d: number) => void;
    readonly perspectiveviewerelement_getRenderStats: (a: number, b: number, c: number) => void;
    readonly perspectiveviewerelement_getSelection: (a: number, b: number, c: number) => void;
    readonly perspectiveviewerelement_getTable: (a: number, b: number) => any;
    readonly perspectiveviewerelement_getThemes: (a: number) => any;
    readonly perspectiveviewerelement_getView: (a: number, b: number) => any;
    readonly perspectiveviewerelement_getViewConfig: (a: number, b: number) => any;
    readonly perspectiveviewerelement_invalidate: (a: number, b: number, c: number) => void;
    readonly perspectiveviewerelement_invokeCommand: (a: number, b: number, c: number, d: number, e: any) => void;
    readonly perspectiveviewerelement_load: (a: number, b: number, c: any) => void;
    readonly perspectiveviewerelement_new: (a: any) => number;
    readonly perspectiveviewerelement_queryCommands: (a: number, b: number, c: any, d: any, e: any, f: any) => void;
    readonly perspectiveviewerelement_removePanel: (a: number, b: number, c: number) => any;
    readonly perspectiveviewerelement_reset: (a: number, b: number, c: number) => any;
    readonly perspectiveviewerelement_resetError: (a: number) => any;
    readonly perspectiveviewerelement_resetThemes: (a: number, b: number, c: number) => any;
    readonly perspectiveviewerelement_resize: (a: number, b: number) => any;
    readonly perspectiveviewerelement_restore: (a: number, b: any, c: number) => any;
    readonly perspectiveviewerelement_restoreWorkspace: (a: number, b: any, c: number) => any;
    readonly perspectiveviewerelement_restyleElement: (a: number) => any;
    readonly perspectiveviewerelement_save: (a: number, b: number) => any;
    readonly perspectiveviewerelement_saveWorkspace: (a: number, b: number) => any;
    readonly perspectiveviewerelement_setActivePanel: (a: number, b: number, c: number) => any;
    readonly perspectiveviewerelement_setAutoPause: (a: number, b: number) => any;
    readonly perspectiveviewerelement_setAutoSize: (a: number, b: number) => void;
    readonly perspectiveviewerelement_setCommandSchema: (a: number, b: number, c: number, d: number) => void;
    readonly perspectiveviewerelement_setSelection: (a: number, b: number, c: number, d: number) => void;
    readonly perspectiveviewerelement_setThrottle: (a: number, b: number, c: number) => void;
    readonly perspectiveviewerelement_showCommandMenu: (a: number, b: any, c: any, d: any) => any;
    readonly perspectiveviewerelement_toggleColumnSettings: (a: number, b: number, c: number, d: number) => any;
    readonly perspectiveviewerelement_toggleConfig: (a: number, b: number) => any;
    readonly perspectiveviewerelement_toggleWorkspaceConfig: (a: number, b: number) => any;
    readonly plugin_utils: () => any;
    readonly registerPlugin: (a: number, b: number) => void;
    readonly setColumnConfigDefaults: (a: number, b: any, c: number) => void;
    readonly setPluginConfigDefaults: (a: number, b: any, c: number) => void;
    readonly source_column: (a: number, b: number, c: number) => void;
    readonly perspectivedebugpluginelement_delete: (a: number) => any;
    readonly perspectivedebugpluginelement_resize: (a: number) => any;
    readonly perspectivedebugpluginelement_min_config_columns: (a: number) => any;
    readonly perspectivedebugpluginelement_restyle: (a: number) => void;
    readonly __wbg_client_free: (a: number, b: number) => void;
    readonly __wbg_genericsqlvirtualservermodel_free: (a: number, b: number) => void;
    readonly __wbg_proxysession_free: (a: number, b: number) => void;
    readonly __wbg_table_free: (a: number, b: number) => void;
    readonly __wbg_view_free: (a: number, b: number) => void;
    readonly __wbg_virtualdataslice_free: (a: number, b: number) => void;
    readonly __wbg_virtualserver_free: (a: number, b: number) => void;
    readonly client___getClassname: (a: number, b: number) => void;
    readonly client___unsafe_open_view: (a: number, b: number, c: number) => number;
    readonly client_get_hosted_table_metadata: (a: number) => any;
    readonly client_get_hosted_table_names: (a: number) => any;
    readonly client_get_metadata: (a: number, b: number) => void;
    readonly client_get_name: (a: number, b: number) => void;
    readonly client_get_server_metadata: (a: number) => any;
    readonly client_get_server_name: (a: number) => any;
    readonly client_handle_error: (a: number, b: number, c: number, d: number) => any;
    readonly client_handle_response: (a: number, b: any) => any;
    readonly client_join: (a: number, b: any, c: any, d: number, e: number, f: number) => any;
    readonly client_new: (a: number, b: any, c: number, d: number) => void;
    readonly client_new_proxy_session: (a: number, b: any) => number;
    readonly client_on_error: (a: number, b: any) => any;
    readonly client_on_hosted_tables_update: (a: number, b: any, c: number) => any;
    readonly client_open_table: (a: number, b: number, c: number) => any;
    readonly client_remove_hosted_tables_update: (a: number, b: number) => any;
    readonly client_system_info: (a: number) => any;
    readonly client_table: (a: number, b: any, c: number) => any;
    readonly client_terminate: (a: number, b: number) => void;
    readonly genericsqlvirtualservermodel_expressionDescribe: (a: number, b: number, c: number, d: number, e: number, f: number) => void;
    readonly genericsqlvirtualservermodel_expressionsDescribe: (a: number, b: number, c: number, d: number, e: any) => void;
    readonly genericsqlvirtualservermodel_getHostedTables: (a: number, b: number) => void;
    readonly genericsqlvirtualservermodel_new: (a: number, b: number) => void;
    readonly genericsqlvirtualservermodel_quoteEntity: (a: number, b: number, c: number, d: number) => void;
    readonly genericsqlvirtualservermodel_tableDescribe: (a: number, b: number, c: number, d: number, e: any, f: any, g: number) => void;
    readonly genericsqlvirtualservermodel_tableMakeView: (a: number, b: number, c: number, d: number, e: number, f: number, g: any, h: any, i: number) => void;
    readonly genericsqlvirtualservermodel_tablePath: (a: number, b: number, c: number, d: number) => void;
    readonly genericsqlvirtualservermodel_tableSchema: (a: number, b: number, c: number, d: number) => void;
    readonly genericsqlvirtualservermodel_tableSize: (a: number, b: number, c: number, d: number) => void;
    readonly genericsqlvirtualservermodel_viewCollapse: (a: number, b: number, c: number, d: number, e: any, f: number) => void;
    readonly genericsqlvirtualservermodel_viewColumnSize: (a: number, b: number, c: number, d: number) => void;
    readonly genericsqlvirtualservermodel_viewDelete: (a: number, b: number, c: number, d: number) => void;
    readonly genericsqlvirtualservermodel_viewExpand: (a: number, b: number, c: number, d: number, e: any, f: number) => void;
    readonly genericsqlvirtualservermodel_viewGetData: (a: number, b: number, c: number, d: number, e: any, f: any, g: any) => void;
    readonly genericsqlvirtualservermodel_viewGetMinMax: (a: number, b: number, c: number, d: number, e: number, f: number, g: any) => void;
    readonly genericsqlvirtualservermodel_viewMakeTable: (a: number, b: number, c: number, d: number, e: number, f: number, g: any, h: any, i: any) => void;
    readonly genericsqlvirtualservermodel_viewSchema: (a: number, b: number, c: number, d: number) => void;
    readonly genericsqlvirtualservermodel_viewSetDepth: (a: number, b: number, c: number, d: number, e: any, f: number) => void;
    readonly genericsqlvirtualservermodel_viewSize: (a: number, b: number, c: number, d: number) => void;
    readonly proxysession_close: (a: number) => any;
    readonly proxysession_handle_request: (a: number, b: any) => any;
    readonly proxysession_new: (a: number, b: any) => number;
    readonly table___getClassname: (a: number, b: number) => void;
    readonly table_clear: (a: number) => any;
    readonly table_columns: (a: number) => any;
    readonly table_delete: (a: number, b: number) => any;
    readonly table_describe: (a: number, b: number) => any;
    readonly table_get_client: (a: number) => any;
    readonly table_get_features: (a: number) => any;
    readonly table_get_index: (a: number) => any;
    readonly table_get_limit: (a: number) => any;
    readonly table_get_name: (a: number) => any;
    readonly table_make_port: (a: number) => any;
    readonly table_metadata: (a: number) => any;
    readonly table_on_delete: (a: number, b: any) => any;
    readonly table_remove: (a: number, b: any, c: number) => any;
    readonly table_remove_delete: (a: number, b: number) => any;
    readonly table_replace: (a: number, b: any, c: number) => any;
    readonly table_schema: (a: number) => any;
    readonly table_size: (a: number) => any;
    readonly table_update: (a: number, b: any, c: number) => any;
    readonly table_validate_expressions: (a: number, b: any) => any;
    readonly table_view: (a: number, b: number) => any;
    readonly view___get_model: (a: number) => number;
    readonly view___unsafe_get_name: (a: number, b: number) => void;
    readonly view_collapse: (a: number, b: number) => any;
    readonly view_column_paths: (a: number, b: number) => any;
    readonly view_delete: (a: number) => any;
    readonly view_dimensions: (a: number) => any;
    readonly view_expand: (a: number, b: number) => any;
    readonly view_expression_schema: (a: number) => any;
    readonly view_get_config: (a: number) => any;
    readonly view_get_min_max: (a: number, b: number, c: number) => any;
    readonly view_num_columns: (a: number) => any;
    readonly view_num_rows: (a: number) => any;
    readonly view_on_delete: (a: number, b: any) => any;
    readonly view_on_remove: (a: number, b: any) => any;
    readonly view_on_update: (a: number, b: any, c: number) => any;
    readonly view_remove_delete: (a: number, b: number) => any;
    readonly view_remove_remove: (a: number, b: number) => any;
    readonly view_remove_update: (a: number, b: number) => any;
    readonly view_schema: (a: number) => any;
    readonly view_set_depth: (a: number, b: number) => any;
    readonly view_to_arrow: (a: number, b: number) => any;
    readonly view_to_columns: (a: number, b: number) => any;
    readonly view_to_columns_string: (a: number, b: number) => any;
    readonly view_to_csv: (a: number, b: number) => any;
    readonly view_to_json: (a: number, b: number) => any;
    readonly view_to_json_string: (a: number, b: number) => any;
    readonly view_to_ndjson: (a: number, b: number) => any;
    readonly view_with_typed_arrays: (a: number, b: number, c: any) => any;
    readonly virtualdataslice_fromArrowIpc: (a: number, b: number, c: any) => void;
    readonly virtualdataslice_new: (a: any) => number;
    readonly virtualdataslice_setBooleanCol: (a: number, b: number, c: number, d: number, e: number, f: any, g: number) => void;
    readonly virtualdataslice_setCol: (a: number, b: number, c: number, d: number, e: number, f: number, g: number, h: any, i: number) => void;
    readonly virtualdataslice_setDatetimeCol: (a: number, b: number, c: number, d: number, e: number, f: any, g: number) => void;
    readonly virtualdataslice_setFloatCol: (a: number, b: number, c: number, d: number, e: number, f: any, g: number) => void;
    readonly virtualdataslice_setIntegerCol: (a: number, b: number, c: number, d: number, e: number, f: any, g: number) => void;
    readonly virtualdataslice_setStringCol: (a: number, b: number, c: number, d: number, e: number, f: any, g: number) => void;
    readonly virtualserver_handleRequest: (a: number, b: number, c: number) => any;
    readonly virtualserver_new: (a: number, b: any, c: number) => void;
    readonly __wasm_bindgen_func_elem_22667: (a: number, b: number) => void;
    readonly __wasm_bindgen_func_elem_5739: (a: number, b: number) => void;
    readonly __wasm_bindgen_func_elem_23371: (a: number, b: number) => void;
    readonly __wasm_bindgen_func_elem_24685: (a: number, b: number) => void;
    readonly __wasm_bindgen_func_elem_29724: (a: number, b: number) => void;
    readonly __wasm_bindgen_func_elem_38582: (a: number, b: number, c: any, d: any) => void;
    readonly __wasm_bindgen_func_elem_22784: (a: number, b: number, c: any) => void;
    readonly __wasm_bindgen_func_elem_9792: (a: number, b: number, c: any) => void;
    readonly __wasm_bindgen_func_elem_9793: (a: number, b: number, c: any) => void;
    readonly __wasm_bindgen_func_elem_9794: (a: number, b: number, c: number) => void;
    readonly __wasm_bindgen_func_elem_23377: (a: number, b: number, c: any) => void;
    readonly __wasm_bindgen_func_elem_29741: (a: number, b: number, c: any) => void;
    readonly __wasm_bindgen_func_elem_25550: (a: number, b: number) => any;
    readonly __wasm_bindgen_func_elem_23376: (a: number, b: number) => void;
    readonly __wasm_bindgen_func_elem_25551: (a: number, b: number) => void;
    readonly __wbindgen_externrefs: WebAssembly.Table;
    readonly __wbindgen_export: (a: number, b: number) => number;
    readonly __wbindgen_export2: (a: number, b: number, c: number, d: number) => number;
    readonly __wbindgen_export3: (a: number) => void;
    readonly __wbindgen_export4: () => number;
    readonly __wbindgen_export5: (a: number, b: number) => void;
    readonly __wbindgen_export6: (a: number, b: number, c: number) => void;
    readonly __wbindgen_add_to_stack_pointer: (a: number) => number;
    readonly __wbindgen_export7: (a: number) => void;
    readonly __wbindgen_start: () => void;
}

export type SyncInitInput = BufferSource | WebAssembly.Module;

/**
 * Instantiates the given `module`, which can either be bytes or
 * a precompiled `WebAssembly.Module`.
 *
 * @param {{ module: SyncInitInput }} module - Passing `SyncInitInput` directly is deprecated.
 *
 * @returns {InitOutput}
 */
export function initSync(module: { module: SyncInitInput } | SyncInitInput): InitOutput;

/**
 * If `module_or_path` is {RequestInfo} or {URL}, makes a request and
 * for everything else, calls `WebAssembly.instantiate` directly.
 *
 * @param {{ module_or_path: InitInput | Promise<InitInput> }} module_or_path - Passing `InitInput` directly is deprecated.
 *
 * @returns {Promise<InitOutput>}
 */
export default function __wbg_init (module_or_path: { module_or_path: InitInput | Promise<InitInput> } | InitInput | Promise<InitInput>): Promise<InitOutput>;
