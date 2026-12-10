import type { MainModule } from "@perspective-dev/server/dist/wasm/perspective-server.js";
import type { EmscriptenServer } from "./emscripten_api.ts";
export type ApiResponse = {
    client_id: number;
    data: Uint8Array;
};
export interface PerspectiveServerOptions {
    on_poll_request?: (x: PerspectiveServer) => Promise<void>;
    /** This server's display name, reported to every connecting `Client`. */
    name?: string;
    /** This server's markdown `description`, reported likewise. */
    metadata?: {
        description?: string;
    };
}
/**
 * A server-wide FIFO async mutex.
 */
declare class AsyncLock {
    private tail;
    run<T>(fn: () => Promise<T> | T): Promise<T>;
}
export declare class PerspectivePollThread {
    private poll_handle?;
    private server;
    constructor(server: PerspectiveServer);
    private set_poll_handle;
    on_poll_request(): Promise<void>;
}
/** `"wasm64"` or `"wasm32"`, whichever build of the engine `module` is. */
export declare function wasm_arch(module: MainModule): string;
export declare class PerspectiveServer {
    clients: Map<number, (buffer: Uint8Array) => Promise<void>>;
    server: EmscriptenServer;
    module: MainModule;
    on_poll_request?: (x: PerspectiveServer) => Promise<void>;
    lock: AsyncLock;
    constructor(module: MainModule, options?: PerspectiveServerOptions);
    /**
     * Helper function to create server emitter/receiver pairs
     */
    make_session(callback: (buffer: Uint8Array) => Promise<void>): PerspectiveSession;
    poll(): Promise<void>;
    delete(): void;
}
export declare class PerspectiveSession {
    private mod;
    private server;
    private client_id;
    private client_map;
    private lock;
    private on_poll_request?;
    constructor(mod: MainModule, server: EmscriptenServer, client_id: number, client_map: Map<number, (buffer: Uint8Array) => Promise<void>>, lock: AsyncLock, on_poll_request?: (() => Promise<void>) | undefined);
    handle_request(view: Uint8Array): Promise<void>;
    private poll;
    close(): void;
}
export {};
