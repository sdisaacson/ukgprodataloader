import type { ControlMsg } from "../transport/protocol.ts";
import type { WorkerRenderer } from "./renderer.worker.ts";
/**
 * Stateless control-message dispatcher for the `WorkerRenderer` the caller supplies.
 */
export declare function dispatch(r: WorkerRenderer, msg: ControlMsg): void;
