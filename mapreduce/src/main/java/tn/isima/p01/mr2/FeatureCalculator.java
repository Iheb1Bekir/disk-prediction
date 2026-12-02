package tn.isima.p01.mr2;

import java.util.List;
import java.util.Locale;

import tn.isima.p01.common.ObservationWritable;

/**
 * Temporal features of one disk at date t. The method only receives the history PREFIX (observations dated
 * <= t, ascending, last element = observation at t), so it cannot read any observation after t: a mean that
 * covered days after t would use measurements that do not exist yet when the prediction is made at t.
 *
 * <p>Per attribute a: a_last (last non-null value <= t, carried forward), a_missing (1 if a is null at t),
 * a_mean7 (mean of non-null values dated in [t-6, t]), a_diff7 (a_last(t) - last non-null value <= t-7).
 * Coverage: history_days (t - first observation), obs_count_7d (observed days in [t-6, t]),
 * days_since_prev_obs (t - previous observed day). Calendar windows: missing dates shrink obs_count_7d instead
 * of silently reaching further into the past.
 */
public final class FeatureCalculator {
    public static final int WINDOW_DAYS = 7;
    public static final int COVERAGE_FEATURES = 3;
    public static final int PER_ATTRIBUTE = 4;

    private FeatureCalculator() { }

    public static String[] featureNames(String[] attrs) {
        String[] n = new String[COVERAGE_FEATURES + PER_ATTRIBUTE * attrs.length];
        n[0] = "history_days";
        n[1] = "obs_count_7d";
        n[2] = "days_since_prev_obs";
        for (int a = 0; a < attrs.length; a++) {
            int b = COVERAGE_FEATURES + PER_ATTRIBUTE * a;
            n[b] = attrs[a] + "_last";
            n[b + 1] = attrs[a] + "_missing";
            n[b + 2] = attrs[a] + "_mean7";
            n[b + 3] = attrs[a] + "_diff7";
        }
        return n;
    }

    /** @return feature values (Long or Double), null = not computable from the past (never replaced by 0). */
    public static Number[] compute(List<ObservationWritable> history, int nAttrs) {
        int n = history.size();
        if (n == 0) {
            throw new IllegalArgumentException("empty history");
        }
        ObservationWritable cur = history.get(n - 1);
        int t = cur.getEpochDay();
        for (int j = 1; j < n; j++) {
            if (history.get(j).getEpochDay() <= history.get(j - 1).getEpochDay() || history.get(j).getEpochDay() > t) {
                throw new IllegalStateException("history is not a strictly increasing prefix ending at t");
            }
        }
        Number[] f = new Number[COVERAGE_FEATURES + PER_ATTRIBUTE * nAttrs];
        f[0] = (long) (t - history.get(0).getEpochDay());
        long inWindow = 0;
        for (int j = n - 1; j >= 0 && history.get(j).getEpochDay() > t - WINDOW_DAYS; j--) {
            inWindow++;
        }
        f[1] = inWindow;
        f[2] = n >= 2 ? Long.valueOf(t - history.get(n - 2).getEpochDay()) : null;
        for (int a = 0; a < nAttrs; a++) {
            int b = COVERAGE_FEATURES + PER_ATTRIBUTE * a;
            Long last = lastAtOrBefore(history, a, t);
            f[b] = last;
            f[b + 1] = cur.isPresent(a) ? 0L : 1L;
            double sum = 0;
            int k = 0;
            for (int j = n - 1; j >= 0 && history.get(j).getEpochDay() > t - WINDOW_DAYS; j--) {
                if (history.get(j).isPresent(a)) {
                    sum += history.get(j).get(a);
                    k++;
                }
            }
            f[b + 2] = k > 0 ? Double.valueOf(sum / k) : null;
            Long past = lastAtOrBefore(history, a, t - WINDOW_DAYS);
            f[b + 3] = last != null && past != null ? Long.valueOf(last - past) : null;
        }
        return f;
    }

    static Long lastAtOrBefore(List<ObservationWritable> history, int a, int day) {
        for (int j = history.size() - 1; j >= 0; j--) {
            ObservationWritable o = history.get(j);
            if (o.getEpochDay() <= day && o.isPresent(a)) {
                return o.get(a);
            }
        }
        return null;
    }

    public static String format(Number v) {
        if (v == null) {
            return "";
        }
        if (v instanceof Double) {
            return String.format(Locale.ROOT, "%.4f", v.doubleValue());
        }
        return v.toString();
    }
}
