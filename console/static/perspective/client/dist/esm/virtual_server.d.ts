import type * as perspective from "../../dist/wasm/perspective-js.js";
import type { ServerInitOptions } from "../../dist/ts-rs/ServerInitOptions.d.ts";
/**
 * VirtualServer API for implementing custom data sources in JavaScript/WASM.
 *
 * The VirtualServer pattern allows you to create custom data sources that
 * integrate with Perspective's protocol. This is useful for:
 * - Connecting to external databases (DuckDB, PostgreSQL, etc.)
 * - Streaming data from APIs or message queues
 * - Implementing custom aggregation or transformation logic
 * - Creating data adapters without copying data into Perspective tables
 *
 * The `VirtualServerHandler` interface and `Features` struct are declared
 * in Rust alongside the bridge that invokes them (`perspective-js`'s
 * `virtual_server.rs` and `perspective-client`'s `features.rs`
 * respectively) and re-exported here. `ServerFeatures` is a legacy alias
 * for `Features`.
 *
 * @module virtual_server
 */
export type { VirtualServerHandler, VirtualHostedTable, } from "../../dist/wasm/perspective-js.js";
export type { Features, Features as ServerFeatures, } from "../../dist/ts-rs/Features.d.ts";
export declare function createMessageHandler(mod: typeof perspective, handler: perspective.VirtualServerHandler, options?: ServerInitOptions): MessagePort;
