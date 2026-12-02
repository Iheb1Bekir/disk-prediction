package tn.isima.p01;

import java.io.File;
import java.io.IOException;
import java.nio.charset.StandardCharsets;
import java.nio.file.Files;
import java.util.ArrayList;
import java.util.Arrays;
import java.util.List;

import org.apache.hadoop.conf.Configuration;

import tn.isima.p01.common.CleanedRecord;
import tn.isima.p01.common.Dates;
import tn.isima.p01.common.ObservationWritable;

/** Helpers for LocalJobRunner job tests (real Hadoop map/shuffle/sort/reduce on the local file system). */
public final class TestUtil {
    public static final String[] ATTRS = {"smart_5_raw", "smart_187_raw", "smart_197_raw"};

    private TestUtil() { }

    public static Configuration localConf() {
        Configuration c = new Configuration();
        c.set("mapreduce.framework.name", "local");
        c.set("fs.defaultFS", "file:///");
        c.setInt("mapreduce.local.reduce.tasks.maximum", 2);
        return c;
    }

    /** Lines of every part-* file of a directory, one list per file (file name order). */
    public static List<List<String>> readPartsPerFile(String dir) throws IOException {
        File[] files = new File(dir).listFiles((d, n) -> n.startsWith("part-"));
        List<List<String>> out = new ArrayList<List<String>>();
        if (files == null) {
            return out;
        }
        Arrays.sort(files);
        for (File f : files) {
            out.add(Files.readAllLines(f.toPath(), StandardCharsets.UTF_8));
        }
        return out;
    }

    public static List<String> readParts(String dir) throws IOException {
        List<String> all = new ArrayList<String>();
        for (List<String> l : readPartsPerFile(dir)) {
            all.addAll(l);
        }
        return all;
    }

    /** One MR1-cleaned line for attributes (smart_5_raw, smart_187_raw, smart_197_raw); null = missing. */
    public static String cleaned(String serial, String date, Long s5, Long s187, Long s197, int failure) {
        ObservationWritable o = new ObservationWritable(ATTRS.length);
        o.setEpochDay(Dates.parse(date));
        o.setModel("ST4000DM000");
        o.setCapacity(4000787030016L);
        o.setFailure(failure);
        Long[] v = {s5, s187, s197};
        for (int a = 0; a < v.length; a++) {
            if (v[a] == null) {
                o.setMissing(a);
            } else {
                o.set(a, v[a]);
            }
        }
        o.setSourceFile(date + ".csv");
        o.setSourceOffset(100);
        return CleanedRecord.format(serial, o, ATTRS);
    }
}
