export type * from "./public_types.ts";
import type * as psp from "../../dist/wasm/perspective-js.d.ts";
export type * from "./virtual_server.ts";
import * as psp_virtual from "./virtual_server.ts";
import * as api from "./wasm/browser.ts";
import type { ClientInitOptions } from "../../dist/ts-rs/ClientInitOptions.d.ts";
import type { ServerInitOptions } from "../../dist/ts-rs/ServerInitOptions.d.ts";
import { host_supports_memory64 } from "./wasm/features.ts";
import type { MigrateKind, MigrateResult, Validator } from "./wasm/migrate.ts";
import { init } from "./wasm/registry.ts";
export { host_supports_memory64 } from "./wasm/features.ts";
export { init } from "./wasm/registry.ts";
export type { WorkerInitOptions } from "./wasm/browser.ts";
export type { InitOptions, WasmBinary, WasmRegistration, WasmSource, } from "./wasm/registry.ts";
export type { MigrateKind, MigrateNotice, MigrateResult, Validator, } from "./wasm/migrate.ts";
export { GenericSQLVirtualServerModel, VirtualDataSlice, VirtualServer, } from "../../dist/wasm/perspective-js.js";
/**
 * A single Perspective engine binary, in any form `init_server` accepts.
 * Thunk sources are only invoked if selected — register both bitnesses as
 * `() => fetch(...)` and only the winning binary is ever downloaded.
 */
export type ServerWasmSource = Uint8Array | ArrayBuffer | Response | WebAssembly.Module | Promise<ArrayBuffer | Response | WebAssembly.Module> | (() => Promise<ArrayBuffer | Response | WebAssembly.Module>);
/**
 * Engine binaries by bitness, and the `perspective-migrate` binary behind
 * `migrate()`. Registering `wasm64` is the opt-in for the Memory64 engine
 * (4GB heap ceiling raised to 16GB, at some engine performance cost) — it is
 * selected whenever the host supports Memory64.
 */
export interface ServerWasmRegistration {
    wasm32?: ServerWasmSource;
    wasm64?: ServerWasmSource;
    migrate?: ServerWasmSource;
}
export interface InitServerOptions {
    disable_stage_0?: boolean;
}
export declare function createMessageHandler(handler: psp_virtual.VirtualServerHandler, options?: ServerInitOptions): Promise<MessagePort>;
/**
 * Register the Perspective engine ("server") WebAssembly binary that backs
 * `worker()`; a wrapper over `init()`'s `server` / `server32` / `server64` /
 * `migrate` roles.
 *
 * The single-argument form registers one binary of either bitness (`server`).
 * The object form registers a wasm32 and/or wasm64 (Memory64) binary
 * (`server32` / `server64`); the wasm64 binary is preferred whenever the host
 * supports Memory64, raising the engine's heap ceiling from 4GB to 16GB (at
 * some engine performance cost — register only `wasm32` to opt out). Sources
 * registered as thunks are only invoked if selected, so the losing binary is
 * never downloaded; if the selected wasm64 source fails to load and a wasm32
 * source is also registered, selection falls back to wasm32 with a console
 * warning. Either form replaces any engine binaries registered earlier.
 *
 * Selection and download are deferred to the first `worker()` call. The
 * `migrate` binary is likewise only downloaded by the first `migrate()` call.
 *
 * # Examples
 *
 * ```javascript
 * perspective.init_server(
 *     fetch("perspective-server.wasm"),
 * );
 *
 * perspective.init_server({
 *     wasm32: () => fetch("perspective-server.wasm"),
 *     wasm64: () => fetch("perspective-server.memory64.wasm"),
 *     migrate: () => fetch("perspective-migrate.wasm"),
 * });
 * ```
 */
export declare function init_server(wasm: ServerWasmSource | ServerWasmRegistration, options?: boolean | InitServerOptions): void;
/**
 * Load the `migrate` binary registered with `init()` and return synchronous
 * `migrate()` and `validate()` over it; the page shares one instance.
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
 * to the current schema, using the `migrate` binary registered with `init()`.
 *
 * # Arguments
 *
 * - `kind` - `"view"` for a `ViewConfig`, `"viewer"` for a
 *   `<perspective-viewer>` `save()` token, `"panel"` for one workspace
 *   panel, or `"workspace"` for a `saveWorkspace()` token.
 * - `config` - The config to upgrade.
 * - `from_version` - The release which wrote `config`, used only when it has
 *   no `version` field.
 *
 * # Examples
 *
 * ```javascript
 * const { value, notices } = await perspective.migrate("viewer", token);
 * await viewer.restore(value);
 * ```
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
export type PerspectiveWasm = ArrayBuffer | Response | typeof psp | Promise<ArrayBuffer | Response | Object>;
/**
 * Register the `perspective-js` client WebAssembly binary, or an
 * already-initialized `perspective-js` module; a wrapper over `init()`'s
 * `client` role.
 */
export declare function init_client(wasm: PerspectiveWasm, disable_stage_0?: boolean): void;
/**
 * Create a `Client` which sends requests through `send_request`; feed its
 * responses to `client.handle_response()`.
 *
 * # Examples
 *
 * ```javascript
 * const client = await perspective.make_client(async (bytes) => {
 *     socket.send(bytes);
 * });
 *
 * socket.onmessage = (event) => client.handle_response(event.data);
 * ```
 */
export declare function make_client(send_request: (buffer: Uint8Array) => Promise<void>, close?: Function, options?: ClientInitOptions): Promise<psp.Client>;
/**
 * Returns the compiled `WebAssembly.Module` for the perspective-js client
 * runtime. The module is structured-cloneable, so it can be sent via
 * `postMessage` to a Worker which can instantiate its own `Client` without
 * re-fetching or re-compiling the wasm binary.
 *
 * Resolves the `client` (or `viewer`) binary registered with `init()`,
 * compiling it on first use.
 *
 * # Examples
 *
 * ```javascript
 * const mod = await perspective.getCompiledClientWasm();
 * worker.postMessage({ kind: "init", clientWasm: mod }, [port]);
 * ```
 */
export declare function getCompiledClientWasm(): Promise<WebAssembly.Module>;
export declare function websocket(url: string | URL, options?: ClientInitOptions): Promise<psp.Client>;
export declare function worker(worker?: Promise<SharedWorker | Worker | MessagePort>, options?: api.WorkerInitOptions): Promise<psp.Client>;
declare const _default: {
    init: typeof init;
    websocket: typeof websocket;
    worker: typeof worker;
    init_client: typeof init_client;
    init_server: typeof init_server;
    make_client: typeof make_client;
    create_validator: typeof create_validator;
    migrate: typeof migrate;
    validate: typeof validate;
    host_supports_memory64: typeof host_supports_memory64;
    createMessageHandler: typeof createMessageHandler;
    getCompiledClientWasm: typeof getCompiledClientWasm;
    GenericSQLVirtualServerModel: typeof psp.GenericSQLVirtualServerModel;
    VirtualDataSlice: typeof psp.VirtualDataSlice;
    VirtualServer: typeof psp.VirtualServer;
};
export default _default;
