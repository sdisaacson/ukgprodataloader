/**
 * One shader program in the build's static manifest. The `name` is the
 * cache key consumed by `ShaderRegistry.getOrCreate(name, ...)` —
 * call sites must pass the same name (and the same vert/frag source)
 * for the cache to hit. The single source of truth for both fields is
 * this file; glyph code re-imports from here so the manifest and the
 * call sites can never drift.
 */
export interface ShaderSpec {
    name: string;
    vert: string;
    frag: string;
}
/**
 * Every WebGL program the build ships, keyed by cache name. Used by
 * `ShaderRegistry.precompile(SHADER_MANIFEST)` to compile + link all
 * programs eagerly during renderer construction so the first-frame
 * path doesn't pay the compile cost inline.
 *
 * Names mirror the existing `getOrCreate` keys at each call site —
 * the lazy path stays valid; precompile just primes the cache early.
 */
export declare const SHADER_MANIFEST: readonly ShaderSpec[];
