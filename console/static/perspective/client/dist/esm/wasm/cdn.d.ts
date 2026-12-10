/**
 * Resolve the URL of a WASM binary shipped in the `wasm_package` Perspective
 * package, relative to the URL of the `bundle_package` CDN bundle which loads
 * it.
 */
export declare function resolve_package_wasm_url(bundle_url: string, bundle_package: string, wasm_package: string, filename: string): string;
/**
 * Resolve the URL of one of `@perspective-dev/server`'s engine WASM binaries
 * relative to the URL of the `@perspective-dev/client` CDN bundle which loads
 * it.
 */
export declare function resolve_server_wasm_url(client_url: string, filename?: string): string;
