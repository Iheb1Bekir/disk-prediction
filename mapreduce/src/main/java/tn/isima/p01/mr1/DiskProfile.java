package tn.isima.p01.mr1;

import java.util.LinkedHashMap;
import java.util.Locale;
import java.util.Map;

import tn.isima.p01.common.Dates;
import tn.isima.p01.common.ObservationWritable;

/**
 * Longitudinal profile of one disk, accumulated from its de-duplicated observations in chronological order
 * (the order is guaranteed by the secondary sort and re-checked by the reducer).
 */
public final class DiskProfile {
    public static final String FAILED = "FAILED";
    public static final String ACTIVE_AT_END = "ACTIVE_AT_END";
    public static final String DISAPPEARED = "DISAPPEARED";

    private final String serial;
    private final String[] attrs;
    private final int periodEnd;
    private final Map<String, Integer> models = new LinkedHashMap<String, Integer>();
    private String lastModel = "";
    private int first = Integer.MIN_VALUE;
    private int last = Integer.MIN_VALUE;
    private int n;
    private int gapDays;
    private int maxGap;
    private int duplicatesDropped;
    private int failureDay = Integer.MIN_VALUE;
    private int obsAfterFailure;
    private final int[] present;
    private final long[] min;
    private final long[] max;
    private final double[] sum;

    public DiskProfile(String serial, String[] attrs, int periodEnd) {
        this.serial = serial;
        this.attrs = attrs;
        this.periodEnd = periodEnd;
        present = new int[attrs.length];
        min = new long[attrs.length];
        max = new long[attrs.length];
        sum = new double[attrs.length];
    }

    public void add(ObservationWritable o) {
        int day = o.getEpochDay();
        if (n > 0) {
            int gap = day - last - 1;
            if (gap > 0) {
                gapDays += gap;
                maxGap = Math.max(maxGap, gap);
            }
        } else {
            first = day;
        }
        if (failureDay != Integer.MIN_VALUE) {
            obsAfterFailure++;
        } else if (o.getFailure() == 1) {
            failureDay = day;
        }
        String m = o.getModel().toString();
        Integer c = models.get(m);
        models.put(m, c == null ? 1 : c + 1);
        lastModel = m;
        duplicatesDropped += o.getDupCount() - 1;
        for (int a = 0; a < attrs.length; a++) {
            if (!o.isPresent(a)) {
                continue;
            }
            long v = o.get(a);
            if (present[a] == 0 || v < min[a]) {
                min[a] = v;
            }
            if (present[a] == 0 || v > max[a]) {
                max[a] = v;
            }
            sum[a] += v;
            present[a]++;
        }
        last = day;
        n++;
    }

    public String endStatus() {
        if (failureDay != Integer.MIN_VALUE) {
            return FAILED;
        }
        return last >= periodEnd ? ACTIVE_AT_END : DISAPPEARED;
    }

    public int observations() {
        return n;
    }

    public boolean modelChanged() {
        return models.size() > 1;
    }

    public static String header(String[] attrs) {
        StringBuilder sb = new StringBuilder("serial_number,model,models_seen,first_date,last_date,n_obs,span_days,coverage,"
                + "gap_days,max_gap_days,duplicates_dropped,failure,failure_date,obs_after_failure,end_status");
        for (String a : attrs) {
            sb.append(',').append(a).append("_missing_rate,").append(a).append("_min,").append(a).append("_max,")
                    .append(a).append("_mean");
        }
        return sb.toString();
    }

    public String toCsv() {
        int span = last - first + 1;
        StringBuilder sb = new StringBuilder(160 + 40 * attrs.length);
        sb.append(serial).append(',').append(lastModel).append(',').append(models.size()).append(',')
                .append(Dates.format(first)).append(',').append(Dates.format(last)).append(',').append(n).append(',')
                .append(span).append(',').append(f4((double) n / span)).append(',').append(gapDays).append(',')
                .append(maxGap).append(',').append(duplicatesDropped).append(',')
                .append(failureDay != Integer.MIN_VALUE ? 1 : 0).append(',')
                .append(failureDay != Integer.MIN_VALUE ? Dates.format(failureDay) : "").append(',')
                .append(obsAfterFailure).append(',').append(endStatus());
        for (int a = 0; a < attrs.length; a++) {
            sb.append(',').append(f4(1.0 - (double) present[a] / n));
            if (present[a] > 0) {
                sb.append(',').append(min[a]).append(',').append(max[a]).append(',').append(f4(sum[a] / present[a]));
            } else {
                sb.append(",,,");   // no value observed: statistics are NULL, not 0
            }
        }
        return sb.toString();
    }

    static String f4(double v) {
        return String.format(Locale.ROOT, "%.4f", v);
    }
}
