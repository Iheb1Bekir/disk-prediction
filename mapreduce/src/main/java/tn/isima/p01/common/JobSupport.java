package tn.isima.p01.common;

import java.io.IOException;
import java.io.OutputStream;
import java.nio.charset.StandardCharsets;
import java.util.Map;

import org.apache.hadoop.conf.Configuration;
import org.apache.hadoop.fs.FileSystem;
import org.apache.hadoop.fs.Path;
import org.apache.hadoop.mapreduce.Counter;
import org.apache.hadoop.mapreduce.CounterGroup;
import org.apache.hadoop.mapreduce.Job;

/** Driver helpers: protected output directories, counter export, small HDFS text files. */
public final class JobSupport {
    /** Exit code when the output already exists and --overwrite was not given. */
    public static final int EXIT_OUTPUT_EXISTS = 2;
    /** Exit code when a data-contract check failed after the job (e.g. ordering violation). */
    public static final int EXIT_CHECK_FAILED = 3;

    private JobSupport() { }

    /**
     * Results are never overwritten silently: an existing output makes the driver stop with
     * {@link #EXIT_OUTPUT_EXISTS} unless the explicit --overwrite flag is given (then it is logged and deleted).
     */
    public static boolean prepareOutput(Configuration conf, Path out, boolean overwrite) throws IOException {
        FileSystem fs = out.getFileSystem(conf);
        if (!fs.exists(out)) {
            return true;
        }
        if (!overwrite) {
            System.err.println("ERROR: output " + out + " already exists. Use a new run id or pass --overwrite explicitly.");
            return false;
        }
        System.err.println("WARN: --overwrite given, deleting existing output " + out);
        return fs.delete(out, true);
    }

    public static void writeText(Configuration conf, Path p, String content) throws IOException {
        FileSystem fs = p.getFileSystem(conf);
        try (OutputStream os = fs.create(p, true)) {
            os.write(content.getBytes(StandardCharsets.UTF_8));
        }
    }

    public static String readFirstLine(Configuration conf, Path p) throws IOException {
        FileSystem fs = p.getFileSystem(conf);
        if (!fs.exists(p)) {
            return null;
        }
        try (java.io.BufferedReader r = new java.io.BufferedReader(
                new java.io.InputStreamReader(fs.open(p), StandardCharsets.UTF_8))) {
            return r.readLine();
        }
    }

    public static long counter(Job job, Enum<?> e) throws IOException {
        return job.getCounters().findCounter(e).getValue();
    }

    public static long counter(Job job, String group, String name) throws IOException {
        Counter c = job.getCounters().getGroup(group).findCounter(name, false);
        return c == null ? 0L : c.getValue();
    }

    /** All job counters (framework + application) plus run metadata as a JSON document. */
    public static String countersJson(Job job, Map<String, String> meta) throws IOException {
        StringBuilder sb = new StringBuilder("{\n  \"meta\": {");
        boolean first = true;
        for (Map.Entry<String, String> e : meta.entrySet()) {
            sb.append(first ? "" : ",").append("\n    ").append(q(e.getKey())).append(": ").append(q(e.getValue()));
            first = false;
        }
        sb.append("\n  },\n  \"counters\": {");
        boolean firstGroup = true;
        for (CounterGroup g : job.getCounters()) {
            sb.append(firstGroup ? "" : ",").append("\n    ").append(q(g.getDisplayName())).append(": {");
            boolean fc = true;
            for (Counter c : g) {
                sb.append(fc ? "" : ", ").append(q(c.getDisplayName())).append(": ").append(c.getValue());
                fc = false;
            }
            sb.append('}');
            firstGroup = false;
        }
        return sb.append("\n  }\n}\n").toString();
    }

    public static String q(String s) {
        StringBuilder sb = new StringBuilder("\"");
        for (char ch : String.valueOf(s).toCharArray()) {
            if (ch == '"' || ch == '\\') {
                sb.append('\\').append(ch);
            } else if (ch < 0x20) {
                sb.append(String.format("\\u%04x", (int) ch));
            } else {
                sb.append(ch);
            }
        }
        return sb.append('"').toString();
    }
}
