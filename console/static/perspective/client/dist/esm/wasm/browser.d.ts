import type * as psp from "../../../dist/wasm/perspective-js.d.ts";
import type { ClientInitOptions } from "../../../dist/ts-rs/ClientInitOptions.d.ts";
import type { ServerInitOptions } from "../../../dist/ts-rs/ServerInitOptions.d.ts";
/** Options for `worker()`: the `Client`'s, plus the Web Worker server's identity. */
export interface WorkerInitOptions extends ClientInitOptions {
    /** The Web Worker server's name and metadata; a `SharedWorker` keeps its first. */
    server?: ServerInitOptions;
}
/**
 * Create a new client connected exclusively to a new Web Worker instance of
 * the Perspective engine.
 * @param module
 * @returns
 */
export declare function worker(module: Promise<typeof psp>, server_wasm: Promise<WebAssembly.Module> | undefined, perspective_wasm_worker: Promise<SharedWorker | Worker | MessagePort>, options?: WorkerInitOptions): Promise<psp.Client>;
/**
 * Create a new client connected via WebSocket to a server implemnting the
 * Perspective Protocol.
 * @param module
 * @param url
 * @returns
 */
export declare function websocket(module: Promise<typeof psp>, url: string | URL, options?: ClientInitOptions): Promise<psp.Client>;
declare const _default: {
    websocket: typeof websocket;
    worker: typeof worker;
};
export default _default;
