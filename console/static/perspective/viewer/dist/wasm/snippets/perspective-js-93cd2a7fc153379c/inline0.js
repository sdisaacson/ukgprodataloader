
    export function split_strings(text, ends) {
        const out = new Array(ends.length);
        let start = 0;
        for (let i = 0; i < ends.length; i++) {
            out[i] = text.substring(start, ends[i]);
            start = ends[i];
        }

        return out;
    }
