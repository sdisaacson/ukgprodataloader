/**
 * The page-wide WebAssembly registry shared by Perspective's packages, an
 * internal contract between them rather than a public API.
 *
 * @module
 */
import type * as psp from "../../../dist/wasm/perspective-js.d.ts";
import type { Validator } from "./migrate.ts";
export type { MigrateKind, MigrateNotice, MigrateResult, Validator, } from "./migrate.ts";
export { resolve_package_wasm_url } from "./cdn.ts";
/**
 * A WebAssembly binary in a form `init()` accepts.
 */
export type WasmBinary = Uint8Array | ArrayBuffer | Response | WebAssembly.Module;
/**
 * A WebAssembly binary, a promise of one, or a thunk which is only invoked
 * when the binary is first needed.
 */
export type WasmSource = WasmBinary | Promise<WasmBinary> | (() => Promise<WasmBinary>);
/**
 * The WebAssembly binaries to register with `init()`, by role.
 */
export interface WasmRegistration {
    client?: WasmSource;
    viewer?: WasmSource;
    server?: WasmSource;
    server32?: WasmSource;
    server64?: WasmSource;
    migrate?: WasmSource;
}
/**
 * Options for `init()`, applied to the sources registered by that call.
 */
export interface InitOptions {
    disable_stage_0?: boolean;
}
/**
 * The initialized wasm-bindgen module backing every `Client` on the page.
 */
export interface ClientRuntime {
    glue: typeof psp;
    module?: WebAssembly.Module;
}
/**
 * Instantiates a package's wasm-bindgen module from its extracted binary.
 */
export type RuntimeProvider = (wasm: ArrayBuffer | WebAssembly.Module) => Promise<ClientRuntime>;
type RegisterMode = "user" | "default" | "replace_server";
/**
 * Registers sources with the page-wide registry under the given mode.
 */
export declare function register(wasm: WasmRegistration, options?: InitOptions, mode?: RegisterMode): void;
/**
 * Register Perspective's WebAssembly binaries for this page, shared by every
 * copy of `@perspective-dev/client` and `@perspective-dev/viewer`, throwing if
 * a Perspective release of another `major.minor` has loaded on this page, and
 * warning once per other patch release of this one.
 *
 * Re-registering a key whose runtime already exists (e.g. a second module
 * evaluation of the same bundle, as anywidget does per widget model) keeps
 * the existing runtime and resolves rather than throwing; `init_server()`'s
 * replacement mode still throws for a consumed key.
 *
 * # Arguments
 *
 * - `wasm` - Binaries by role: `client` (`perspective-js.wasm`), `viewer`
 *   (`perspective-viewer.wasm`, which also backs every `Client`), `server`
 *   (one engine build) or `server32` / `server64` (selected by Memory64
 *   support), and `migrate` (`perspective-migrate.wasm`).
 * - `options` - `disable_stage_0` skips decompression for these sources.
 *
 * # Examples
 *
 * ```javascript
 * await perspective.init({
 *     server32: () => fetch(SERVER_WASM),
 *     server64: () => fetch(SERVER_MEMORY64_WASM),
 *     viewer: fetch(VIEWER_WASM),
 * });
 * ```
 */
export declare function init(wasm: WasmRegistration, options?: InitOptions): Promise<void>;
/**
 * Registers sources only for roles the page has not registered yet.
 */
export declare function register_default(wasm: WasmRegistration): void;
/**
 * Installs the `client` role's runtime provider if none is installed.
 */
export declare function provide_client_runtime(provider: RuntimeProvider): void;
/**
 * Installs the `viewer` role's runtime provider if none is installed.
 */
export declare function provide_viewer_runtime(provider: RuntimeProvider): void;
/**
 * Backs every `Client` with an already-initialized wasm-bindgen module.
 */
export declare function provide_client_glue(glue: typeof psp): void;
/**
 * Resolves the runtime backing every `Client`, instantiating it on first use.
 */
export declare function resolve_client(): Promise<ClientRuntime>;
/**
 * The runtime backing every `Client`, if it has finished initializing.
 */
export declare function client_runtime(): ClientRuntime | undefined;
/**
 * Resolves once `<perspective-viewer>` is defined.
 */
export declare function resolve_viewer(): Promise<void>;
/**
 * Resolves the selected engine binary, a fresh copy per call.
 */
export declare function resolve_server(): Promise<ArrayBuffer | WebAssembly.Module>;
/**
 * Resolves the extracted `perspective-migrate` binary.
 */
export declare function resolve_migrate(): Promise<ArrayBuffer | WebAssembly.Module>;
/**
 * The page's one `Validator`, instantiated from the registered `migrate`
 * binary on the first call.
 */
export declare function shared_validator(): Promise<Validator>;
