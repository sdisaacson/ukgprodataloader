export type * from "./public_types.ts";
export type * from "./virtual_server.ts";
import http from "node:http";
import * as perspective_client from "../../dist/wasm/perspective-js.js";
import type { ClientInitOptions } from "../../dist/ts-rs/ClientInitOptions.d.ts";
import type { JoinOptions } from "../../dist/ts-rs/JoinOptions.d.ts";
import type { ServerInitOptions } from "../../dist/ts-rs/ServerInitOptions.d.ts";
import type { TableInitOptions } from "../../dist/ts-rs/TableInitOptions.d.ts";
import { host_supports_memory64 } from "./wasm/features.ts";
import * as engine from "./wasm/engine.ts";
import type { MigrateKind, MigrateResult, Validator } from "./wasm/migrate.ts";
export { host_supports_memory64 } from "./wasm/features.ts";
export type { InitOptions, WasmBinary, WasmRegistration, WasmSource, } from "./wasm/registry.ts";
export type { MigrateKind, MigrateNotice, MigrateResult, Validator, } from "./wasm/migrate.ts";
import * as virtual_server from "./virtual_server.ts";
export { GenericSQLVirtualServerModel, VirtualDataSlice, VirtualServer, } from "../../dist/wasm/perspective-js.js";
/**
 * Load the `perspective-migrate` binary and return synchronous `migrate()`
 * and `validate()` over it; the process shares one instance.
 *
 * # Examples
 *
 * ```javascript
 * const validator = await perspective.create_validator();
 * for (const token of tokens) {
 *     validator.validate("viewer", token, { strict: true });
 * }
 * ```
 */
export declare function create_validator(): Promise<Validator>;
/**
 * Upgrade a persisted config written by any Perspective release since 2.0.0
 * to the current schema.
 *
 * # Arguments
 *
 * - `kind` - `"view"` for a `ViewConfig`, `"viewer"` for a
 *   `<perspective-viewer>` `save()` token, `"panel"` for one workspace
 *   panel, or `"workspace"` for a `saveWorkspace()` token.
 * - `config` - The config to upgrade.
 * - `from_version` - The release which wrote `config`, used only when it has
 *   no `version` field.
 */
export declare function migrate<T = Record<string, unknown>>(kind: MigrateKind, config: unknown, from_version?: string): Promise<MigrateResult<T>>;
/**
 * Check that a config is valid for this release without migrating it,
 * rejecting with the offending JSON pointer and reason otherwise.
 *
 * # Arguments
 *
 * - `kind` - `"view"`, `"viewer"`, `"panel"` or `"workspace"`.
 * - `config` - The config to check.
 * - `options.strict` - Require the complete `save()` form rather than the
 *   field-wise `restore()` update form.
 */
export declare function validate(kind: MigrateKind, config: unknown, options?: {
    strict?: boolean;
}): Promise<void>;
export declare class PerspectiveServer extends engine.PerspectiveServer {
    constructor(options?: engine.PerspectiveServerOptions);
}
export declare const make_session: (send_response: (buffer: Uint8Array) => Promise<void>) => Promise<engine.PerspectiveSession>;
export declare function make_client(send_request: (buffer: Uint8Array) => Promise<void>, close?: Function, options?: ClientInitOptions): perspective_client.Client;
/**
 * Host a Perspective server that hosts data, code files, etc.
 * Strip version numbers from the URL so we can handle CDN-like requests
 * of the form @[^~]major.minor.patch when testing local versions of
 * Perspective against Voila.
 */
export declare function cwd_static_file_handler(request: http.IncomingMessage, response: http.ServerResponse<http.IncomingMessage>, assets?: string[], { debug }?: {
    debug?: boolean | undefined;
}): Promise<void>;
/**
 * A simple Node `http`-based WebSocket adapter that exposes a
 * `PerspectiveServer` over the wire.
 *
 * @remarks
 *
 * **Security.** `WebSocketServer` is a reference integration with no
 * authentication, authorization, origin enforcement, or rate limiting, and
 * is not safe to expose to untrusted networks — see
 * [`SECURITY.md`](https://github.com/perspective-dev/perspective/blob/master/SECURITY.md)
 * for the full threat model.
 */
export declare class WebSocketServer {
    _server: http.Server | any;
    private _wss;
    constructor({ port, assets, server }?: {
        port?: number | undefined;
        assets?: string[] | undefined;
        server?: undefined;
    });
    close(): Promise<void>;
}
export declare function get_hosted_table_names(): Promise<string[]>;
export declare function get_hosted_table_metadata(): Promise<Record<string, import("./public_types.ts").TableMetadata>>;
export declare function on_hosted_tables_update(cb: () => void, options?: {
    metadata?: boolean;
}): Promise<number>;
export declare function remove_hosted_tables_update(id: number): Promise<void>;
export declare function system_info(): Promise<import("./public_types.ts").SystemInfo>;
export declare function on_error(callback: Function): Promise<number>;
/**
 * Create a read-only table from a JOIN of two source tables.
 * @param left - The left source table (a Table instance or a table name string).
 * @param right - The right source table (a Table instance or a table name string).
 * @param on
 * @param options - Optional join configuration: { join_type?: "inner"|"left"|"outer", name?: string }
 * @returns
 */
export declare function join(left: perspective_client.Table | string, right: perspective_client.Table | string, on: string, options?: JoinOptions): Promise<perspective_client.Table>;
/**
 * Create a table from the global Perspective instance.
 * @param init_data
 * @param options
 * @returns
 */
export declare function table(init_data: string | ArrayBuffer | Record<string, any> | Record<string, unknown>[], options?: TableInitOptions): Promise<perspective_client.Table>;
/**
 * Create a new client connected via WebSocket to a server implemnting the
 * Perspective Protocol.
 * @param module
 * @param url
 * @returns
 */
export declare function websocket(url: string, options?: ClientInitOptions): Promise<perspective_client.Client>;
export declare function worker(worker: Promise<MessagePort>, options?: ClientInitOptions): Promise<perspective_client.Client>;
export declare function createMessageHandler(handler: virtual_server.VirtualServerHandler, options?: ServerInitOptions): MessagePort;
/**
 * The initialized WASM module. Use this when you need to pass the module
 * to components that require it, such as `DuckDBHandler`.
 */
export { perspective_client as wasmModule };
declare const _default: {
    table: typeof table;
    join: typeof join;
    websocket: typeof websocket;
    worker: typeof worker;
    create_validator: typeof create_validator;
    migrate: typeof migrate;
    validate: typeof validate;
    host_supports_memory64: typeof host_supports_memory64;
    get_hosted_table_names: typeof get_hosted_table_names;
    get_hosted_table_metadata: typeof get_hosted_table_metadata;
    on_hosted_tables_update: typeof on_hosted_tables_update;
    remove_hosted_tables_update: typeof remove_hosted_tables_update;
    on_error: typeof on_error;
    system_info: typeof system_info;
    WebSocketServer: typeof WebSocketServer;
    GenericSQLVirtualServerModel: typeof perspective_client.GenericSQLVirtualServerModel;
    VirtualDataSlice: typeof perspective_client.VirtualDataSlice;
    VirtualServer: typeof perspective_client.VirtualServer;
};
export default _default;
