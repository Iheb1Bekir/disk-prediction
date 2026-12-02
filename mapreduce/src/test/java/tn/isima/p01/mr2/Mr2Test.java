package tn.isima.p01.mr2;

import static org.junit.jupiter.api.Assertions.assertArrayEquals;
import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertNull;
import static org.junit.jupiter.api.Assertions.assertThrows;
import static org.junit.jupiter.api.Assertions.assertTrue;

import java.nio.charset.StandardCharsets;
import java.nio.file.Files;
import java.nio.file.Path;
import java.util.ArrayList;
import java.util.Arrays;
import java.util.HashMap;
import java.util.List;
import java.util.Map;
import java.util.Random;
import java.util.TreeMap;

import org.apache.hadoop.util.ToolRunner;
import org.junit.jupiter.api.Test;
import org.junit.jupiter.api.io.TempDir;

import tn.isima.p01.TestUtil;
import tn.isima.p01.common.Dates;
import tn.isima.p01.common.ObservationWritable;
import tn.isima.p01.mr2.LabelCalculator.Status;

/** MR2: windows and gaps, leakage (T05), censoring (T06), chronology with shuffled input (T04). */
class Mr2Test {
    private static final int H = 7;

    private static int d(int dayOfJanuary) {
        return Dates.parse(String.format("2025-01-%02d", dayOfJanuary));
    }

    private static ObservationWritable o(int dayOfJanuary, Long v) {
        ObservationWritable x = new ObservationWritable(1);
        x.setEpochDay(d(dayOfJanuary));
        if (v == null) {
            x.setMissing(0);
        } else {
            x.set(0, v);
        }
        return x;
    }

    @Test
    void windowFeaturesHandleMissingDatesAndValues() {
        // days 1,2,3,4,6 (5 is a missing date), value of day 3 is NULL
        List<ObservationWritable> h = Arrays.asList(o(1, 1L), o(2, 2L), o(3, null), o(4, 4L), o(6, 6L));
        Number[] f = FeatureCalculator.compute(h, 1);
        assertEquals(5L, f[0], "history_days");
        assertEquals(5L, f[1], "obs_count_7d over [t-6, t]");
        assertEquals(2L, f[2], "days_since_prev_obs sees the gap");
        assertEquals(6L, f[3], "last");
        assertEquals(0L, f[4], "missing flag at t");
        assertEquals(13.0 / 4, f[5].doubleValue(), 1e-9, "mean7 over non-null values only");
        assertNull(f[6], "diff7 needs a value <= t-7: unknown -> NULL, not 0");
        Number[] f3 = FeatureCalculator.compute(h.subList(0, 3), 1);
        assertEquals(2L, f3[3], "last known value carried forward");
        assertEquals(1L, f3[4]);
        List<ObservationWritable> h2 = Arrays.asList(o(1, 1L), o(2, 2L), o(9, 9L));
        assertEquals(7L, FeatureCalculator.compute(h2, 1)[6], "diff7 = last(t) - last(<= t-7)");
        assertEquals(1L, FeatureCalculator.compute(h2, 1)[1], "window [3, 9] contains only day 9");
        assertThrows(IllegalStateException.class, () -> FeatureCalculator.compute(Arrays.asList(o(2, 1L), o(1, 1L)), 1));
    }

    @Test
    void t05HistoryContainingADateAfterTIsRefused() {
        // contract of the leakage barrier: the reducer passes series.subList(0, i + 1); any list whose last element
        // is not the latest date (i.e. containing information after t) is rejected instead of silently used
        assertThrows(IllegalStateException.class,
                () -> FeatureCalculator.compute(Arrays.asList(o(1, 1L), o(9, 9L), o(5, 5L)), 1));
        Random r = new Random(7);
        List<ObservationWritable> series = new ArrayList<ObservationWritable>();
        for (int day = 1; day <= 31; day++) {
            if (r.nextInt(4) != 0) {
                series.add(o(day, r.nextInt(5) == 0 ? null : Long.valueOf(r.nextInt(50))));
            }
        }
        for (int i = 0; i < series.size(); i++) {   // every prefix ends exactly at its own t
            Number[] f = FeatureCalculator.compute(series.subList(0, i + 1), 1);
            assertEquals((long) (series.get(i).getEpochDay() - series.get(0).getEpochDay()), f[0]);
        }
    }

    @Test
    void t06LabelsCensoringAndBoundaries() {
        int end = d(20);
        assertEquals(Status.POSITIVE, LabelCalculator.label(d(5), d(12), d(12), end, H), "failure exactly at t+7");
        assertEquals(Status.NEGATIVE, LabelCalculator.label(d(4), d(12), d(12), end, H), "failure at t+8, follow-up to t+7");
        assertEquals(Status.EXCLUDED_FAILURE_DAY, LabelCalculator.label(d(12), d(12), d(12), end, H));
        assertEquals(Status.EXCLUDED_AFTER_FAILURE, LabelCalculator.label(d(13), d(12), d(14), end, H));
        assertEquals(Status.NEGATIVE, LabelCalculator.label(d(13), LabelCalculator.NO_FAILURE, end, end, H), "t+7 == end");
        assertEquals(Status.CENSORED_END_OF_PERIOD, LabelCalculator.label(d(14), LabelCalculator.NO_FAILURE, end, end, H));
        assertEquals(Status.CENSORED_END_OF_PERIOD, LabelCalculator.label(d(16), d(18), d(18), end, H),
                "last 7 days of the interval are censored even when a failure is visible");
        assertEquals(Status.CENSORED_NO_FOLLOW_UP, LabelCalculator.label(d(3), LabelCalculator.NO_FAILURE, d(9), end, H),
                "disappearance without failure=1 is neither a failure nor a negative");
        assertNull(Status.CENSORED_NO_FOLLOW_UP.label());
        assertNull(Status.CENSORED_END_OF_PERIOD.label());
    }

    // ---------------------------------------------------------------- job-level tests (LocalJobRunner)

    /** P fails on 01-12 (01-05 missing, smart_187 NULL on 01-03), N healthy 01-01..01-20, Q disappears after 01-09, R fails on 01-17. */
    private static Map<String, List<String>> fixture(boolean modifiedFutureOfP) {
        Map<String, List<String>> files = new HashMap<String, List<String>>();
        List<String> a = new ArrayList<String>();
        List<String> b = new ArrayList<String>();
        int[] pA = {12, 3, 9, 1, 7};
        int[] pB = {2, 10, 4, 6, 11, 8};
        for (int[] part : new int[][] {pA, pB}) {
            for (int day : part) {
                long s5 = day;
                if (modifiedFutureOfP && day == 10) {
                    s5 = 999;
                }
                if (modifiedFutureOfP && day == 11) {
                    continue;
                }
                int failure = day == 12 && !modifiedFutureOfP ? 1 : 0;
                String line = TestUtil.cleaned("P", String.format("2025-01-%02d", day), s5, day == 3 ? null : 0L, 0L, failure);
                (part == pA ? a : b).add(line);
            }
        }
        for (int day = 20; day >= 1; day--) {
            a.add(TestUtil.cleaned("N", String.format("2025-01-%02d", day), 0L, 0L, 0L, 0));
        }
        for (int day = 1; day <= 9; day++) {
            b.add(TestUtil.cleaned("Q", String.format("2025-01-%02d", day), 0L, 0L, 0L, 0));
        }
        for (int day = 17; day >= 10; day--) {
            a.add(TestUtil.cleaned("R", String.format("2025-01-%02d", day), 3L, 0L, 0L, day == 17 ? 1 : 0));
        }
        files.put("part-a", a);
        files.put("part-b", b);
        return files;
    }

    private static Map<String, String[]> runMr2(Path tmp, String name, boolean modified) throws Exception {
        Path in = tmp.resolve(name + "-in");
        Files.createDirectories(in);
        for (Map.Entry<String, List<String>> e : fixture(modified).entrySet()) {
            Files.write(in.resolve(e.getKey()), e.getValue(), StandardCharsets.UTF_8);
        }
        String out = tmp.resolve(name + "-out").toString();
        String[] args = {"--input", in.toString(), "--output", out, "--attributes", String.join(",", TestUtil.ATTRS),
            "--period-end", "2025-01-20", "--horizon", "7", "--reducers", "2", "--run-id", name};
        assertEquals(0, ToolRunner.run(TestUtil.localConf(), new Mr2Driver(), args));
        Map<String, String[]> rows = new TreeMap<String, String[]>();
        for (List<String> part : TestUtil.readPartsPerFile(out + "/features")) {
            String prevSerial = "";
            String prevDate = "";
            for (String l : part) {
                String[] f = l.split(",", -1);
                if (f[0].equals(prevSerial)) {
                    assertTrue(f[1].compareTo(prevDate) > 0, "T04: rows of a disk in chronological order");
                }
                prevSerial = f[0];
                prevDate = f[1];
                rows.put(f[0] + "@" + f[1], f);
            }
        }
        return rows;
    }

    @Test
    void t04t05t06Mr2JobOnShuffledInput(@TempDir Path tmp) throws Exception {
        Map<String, String[]> rows = runMr2(tmp, "orig", false);
        // header: serial,date,model,history_days,obs_count_7d,days_since_prev, s5{last,missing,mean7,diff7},
        //         s187{...}, s197{...}, label, label_status  -> label at 18, status at 19
        Map<String, Integer> status = new TreeMap<String, Integer>();
        for (String[] f : rows.values()) {
            status.merge(f[19], 1, Integer::sum);
            if (f[19].startsWith("CENSORED")) {
                assertEquals("", f[18], "T06: censored rows are never labelled 0");
            }
        }
        Map<String, Integer> want = new TreeMap<String, Integer>();
        want.put("POSITIVE", 10);
        want.put("NEGATIVE", 19);
        want.put("CENSORED_END_OF_PERIOD", 10);
        want.put("CENSORED_NO_FOLLOW_UP", 7);
        assertEquals(want, status);
        assertTrue(!rows.containsKey("P@2025-01-12") && !rows.containsKey("R@2025-01-17"), "failure day excluded");

        String[] p6 = rows.get("P@2025-01-06");   // T04: computed in date order although input was shuffled
        assertArrayEquals(new String[] {"5", "5", "2", "6", "0", "3.2000", ""}, Arrays.copyOfRange(p6, 3, 10));
        assertEquals("1", p6[18]);
        String[] p9 = rows.get("P@2025-01-09");
        assertArrayEquals(new String[] {"8", "6", "1", "9", "0", "6.1667", "7"}, Arrays.copyOfRange(p9, 3, 10));
        String[] p3 = rows.get("P@2025-01-03");
        assertEquals("0", p3[10], "smart_187 last known value carried forward");
        assertEquals("1", p3[11], "smart_187 missing at t");
        assertEquals("0", rows.get("P@2025-01-04")[18]);
        assertEquals("CENSORED_NO_FOLLOW_UP", rows.get("Q@2025-01-03")[19]);

        // T05: change the future of P after 2025-01-09 (value, deleted day, no failure) -> features <= 01-09 identical
        Map<String, String[]> mod = runMr2(tmp, "mod", true);
        boolean labelChanged = false;
        for (int day = 1; day <= 9; day++) {
            String k = String.format("P@2025-01-%02d", day);
            if (!rows.containsKey(k)) {
                continue;
            }
            assertArrayEquals(Arrays.copyOfRange(rows.get(k), 0, 18), Arrays.copyOfRange(mod.get(k), 0, 18), k);
            labelChanged |= !rows.get(k)[19].equals(mod.get(k)[19]);
        }
        assertTrue(labelChanged, "only the label may depend on the future");
        List<String> quality = TestUtil.readParts(tmp.resolve("orig-out").resolve("quality").toString());
        assertEquals(4, quality.size());
        assertTrue(quality.stream().anyMatch(q -> q.startsWith("Q,") && q.contains(",DISAPPEARED,")));
        assertTrue(Files.exists(tmp.resolve("orig-out").resolve("_SUMMARY.json")));
    }
}
