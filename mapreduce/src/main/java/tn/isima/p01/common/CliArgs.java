package tn.isima.p01.common;

import java.util.Arrays;
import java.util.HashSet;
import java.util.LinkedHashMap;
import java.util.Map;
import java.util.Set;

/** Minimal "--name value" / "--flag" parser for the job drivers (generic -D options are handled by ToolRunner). */
public final class CliArgs {
    /** Attributes frozen in config/selection.json (PDF 6.2 candidates + smart_188 command timeouts). */
    public static final String DEFAULT_ATTRIBUTES =
            "smart_5_raw,smart_9_raw,smart_187_raw,smart_188_raw,smart_194_raw,smart_197_raw,smart_198_raw";

    private final Map<String, String> values = new LinkedHashMap<String, String>();
    private final Set<String> flags = new HashSet<String>();

    public static CliArgs parse(String[] args, String[] options, String[] knownFlags) {
        Set<String> opts = new HashSet<String>(Arrays.asList(options));
        Set<String> fl = new HashSet<String>(Arrays.asList(knownFlags));
        CliArgs c = new CliArgs();
        for (int i = 0; i < args.length; i++) {
            String a = args[i];
            if (!a.startsWith("--")) {
                throw new IllegalArgumentException("unexpected argument '" + a + "'");
            }
            String name = a.substring(2);
            if (fl.contains(name)) {
                c.flags.add(name);
            } else if (opts.contains(name)) {
                if (i + 1 >= args.length) {
                    throw new IllegalArgumentException("missing value for --" + name);
                }
                c.values.put(name, args[++i]);
            } else {
                throw new IllegalArgumentException("unknown option --" + name);
            }
        }
        return c;
    }

    public String require(String name) {
        String v = values.get(name);
        if (v == null || v.isEmpty()) {
            throw new IllegalArgumentException("missing required option --" + name);
        }
        return v;
    }

    public String get(String name, String def) {
        String v = values.get(name);
        return v == null ? def : v;
    }

    public int getInt(String name, int def) {
        String v = values.get(name);
        return v == null ? def : Integer.parseInt(v);
    }

    public boolean has(String flag) {
        return flags.contains(flag);
    }

    public Map<String, String> asMap() {
        return values;
    }

    /** Comma-separated attribute list, validated (non-empty, unique, at most 63). */
    public static String[] attributes(String csv) {
        String[] a = csv.split(",");
        Set<String> seen = new HashSet<String>();
        for (int i = 0; i < a.length; i++) {
            a[i] = a[i].trim();
            if (a[i].isEmpty() || !seen.add(a[i])) {
                throw new IllegalArgumentException("invalid attribute list: " + csv);
            }
        }
        if (a.length > ObservationWritable.MAX_ATTRIBUTES) {
            throw new IllegalArgumentException("too many attributes: " + a.length);
        }
        return a;
    }
}
