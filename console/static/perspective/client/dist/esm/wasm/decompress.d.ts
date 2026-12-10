export declare function extract(input: any): Promise<Uint8Array<ArrayBuffer>>;
export declare function load_wasm_stage_0(wasm: ArrayBuffer | Response | WebAssembly.Module | (() => Promise<ArrayBuffer>)): Promise<Uint8Array>;
