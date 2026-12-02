package tn.isima.p01.mr1;

import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertTrue;

import java.io.File;
import java.nio.charset.StandardCharsets;
import java.nio.file.Files;
import java.nio.file.Path;
import java.nio.file.Paths;
import java.util.ArrayList;
import java.util.Arrays;
import java.util.Collections;
import java.util.List;
import java.util.Map;
import java.util.TreeMap;

import org.apache.hadoop.util.ToolRunner;
import org.junit.jupiter.api.Test;
import org.junit.jupiter.api.io.TempDir;

import tn.isima.p01.TestUtil;
import tn.isima.p01.common.Dates;
import tn.isima.p01.common.ObservationWritable;

/** MR1: duplicate rule (T02), full job on the reference fixture with hand-computed profiles (T01, T03). */
class Mr1Test {

    private static ObservationWritable obs(String file, long offset, Long... values) {
        ObservationWritable o = new ObservationWritable(values.length);
        o.setEpochDay(Dates.parse("2025-01-02"));
        o.setModel("M");
        o.setSourceFile(file);
        o.setSourceOffset(offset);
        for (int i = 0; i < values.length; i++) {
            if (values[i] == null) {
                o.setMissing(i);
            } else {
                o.set(i, values[i]);
            }
        }
        return o;
    }

    @Test
    void t02DuplicateRuleIsPublicAndOrderIndependent() {
        ObservationWritable incomplete = obs("2025-01-02.csv", 50, 16L, 1L, null);
        ObservationWritable complete = obs("2025-01-02.csv", 900, 16L, 1L, 4L);
        ObservationWritable tieLater = obs("2025-01-02.csv", 950, 16L, 2L, 5L);
        tieLater.setFailure(1);
        for (List<ObservationWritable> g : Arrays.asList(Arrays.asList(incomplete, complete, tieLater),
                Arrays.asList(tieLater, complete, incomplete), Arrays.asList(complete, incomplete, tieLater))) {
            ObservationWritable kept = DuplicateResolver.resolve(new ArrayList<ObservationWritable>(g));
            assertEquals(900, kept.getSourceOffset(), "fewest missing, then earliest (file, offset)");
            assertEquals(Long.valueOf(4), kept.getOrNull(2));
            assertEquals(1, kept.getFailure(), "a failure reported by any duplicate is preserved");
            assertEquals(3, kept.getDupCount());
            assertTrue(DuplicateResolver.hasConflict(g));
        }
        assertTrue(!DuplicateResolver.hasConflict(Arrays.asList(complete, complete.copy())), "exact duplicates");
    }

    @Test
    void mr1JobMatchesHandComputedReference(@TempDir Path tmp) throws Exception {
        String in = new File(getClass().getResource("/mr1/raw").toURI()).getAbsolutePath();
        String out = tmp.resolve("mr1").toString();
        String[] args = {"--input", in, "--output", out, "--attributes", String.join(",", TestUtil.ATTRS),
            "--models", "ST4000DM000", "--period-start", "2025-01-01", "--period-end", "2025-01-05",
            "--reducers", "2", "--run-id", "test"};
        assertEquals(0, ToolRunner.run(TestUtil.localConf(), new Mr1Driver(), args));

        // T03: profiles of 6 disks equal the hand-computed reference
        List<String> expected = new ArrayList<String>();
        for (String l : Files.readAllLines(Paths.get(getClass().getResource("/mr1/expected_profiles.csv").toURI()),
                StandardCharsets.UTF_8)) {
            if (!l.startsWith("#") && !l.trim().isEmpty()) {
                expected.add(l);
            }
        }
        List<String> profiles = TestUtil.readParts(out + "/profiles");
        Collections.sort(profiles);
        assertEquals(expected, profiles);

        // cleaned records: 17 valid - 1 duplicate = 16, sorted by date inside each disk (secondary sort)
        List<String> cleaned = TestUtil.readParts(out + "/cleaned");
        assertEquals(16, cleaned.size());
        for (List<String> part : TestUtil.readPartsPerFile(out + "/cleaned")) {
            for (int i = 1; i < part.size(); i++) {
                String[] a = part.get(i - 1).split(",", -1);
                String[] b = part.get(i).split(",", -1);
                if (a[0].equals(b[0])) {
                    assertTrue(a[1].compareTo(b[1]) < 0, "dates ascending within a disk: " + a[1] + " " + b[1]);
                }
            }
        }
        // T01: column absent from 2025-01-04.csv -> empty (NULL) field, never "0"
        String[] a0104 = find(cleaned, "DISK_A,2025-01-04,").split(",", -1);
        assertEquals("", a0104[6]);
        assertEquals("1", a0104[8], "missing_attr_count");
        // T02 at job level: the complete duplicate is kept, dup_count = 2
        String[] b0102 = find(cleaned, "DISK_B,2025-01-02,").split(",", -1);
        assertEquals("4", b0102[7]);
        assertEquals("2", b0102[9]);

        // rejected records keep reason + source link
        Map<String, Integer> reasons = new TreeMap<String, Integer>();
        for (String r : TestUtil.readParts(out + "/rejected")) {
            String[] f = r.split("\t", -1);
            assertEquals(5, f.length);
            assertTrue(f[1].endsWith(".csv") && Long.parseLong(f[2]) > 0, "link to the source line: " + r);
            reasons.merge(f[0], 1, Integer::sum);
        }
        Map<String, Integer> want = new TreeMap<String, Integer>();
        want.put("DATE_FILE_MISMATCH", 1);
        want.put("DUPLICATE_SERIAL_DATE", 1);
        want.put("INVALID_DATE", 2);
        want.put("INVALID_FAILURE", 1);
        want.put("INVALID_NUMBER", 1);
        want.put("MALFORMED_FIELD_COUNT", 1);
        want.put("MISSING_SERIAL", 1);
        want.put("OUT_OF_PERIOD", 1);
        assertEquals(want, reasons);
        assertTrue(Files.exists(Paths.get(out, "_COUNTERS.json")));
        assertTrue(new String(Files.readAllBytes(Paths.get(out, "cleaned", "_HEADER.csv")), StandardCharsets.UTF_8)
                .startsWith("serial_number,obs_date,model"));

        // results are never overwritten silently
        assertEquals(2, ToolRunner.run(TestUtil.localConf(), new Mr1Driver(), args));
    }

    private static String find(List<String> lines, String prefix) {
        for (String l : lines) {
            if (l.startsWith(prefix)) {
                return l;
            }
        }
        throw new AssertionError("no line starting with " + prefix);
    }
}
