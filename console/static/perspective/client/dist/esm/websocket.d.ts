import type * as perspective_client from "../../dist/wasm/perspective-js.js";
import type { ClientInitOptions } from "../../dist/ts-rs/ClientInitOptions.d.ts";
export declare function websocket(WebSocket: typeof window.WebSocket, Client: typeof perspective_client.Client, url: string | URL, options?: {
    maxPayload: number;
}, client_options?: ClientInitOptions): Promise<perspective_client.Client>;
