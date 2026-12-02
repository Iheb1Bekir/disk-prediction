package tn.isima.p01.mr2;

import java.io.IOException;
import java.util.ArrayList;
import java.util.List;

import org.apache.hadoop.io.NullWritable;
import org.apache.hadoop.io.Text;
import org.apache.hadoop.mapreduce.Reducer;
import org.apache.hadoop.mapreduce.lib.output.MultipleOutputs;

import tn.isima.p01.common.Dates;
import tn.isima.p01.common.DiskDayKey;
import tn.isima.p01.common.ObservationWritable;

/**
 * MR2 reducer: one call per disk with its observations in date order (secondary sort). For each observed date
 * t it computes features from the prefix [first..t] only and the label from (t, t+H] only, then writes
 * features/ (one row per eligible disk/date; label empty when censored) and quality/ (per-disk audit).
 * Memory per disk: one quarter of daily observations (<= ~90 small objects).
 */
public class Mr2Reducer extends Reducer<DiskDayKey, ObservationWritable, NullWritable, Text> {
    static final String G_LABEL = "MR2 label status";

    private MultipleOutputs<NullWritable, Text> mos;
    private int nAttrs;
    private int periodEnd;
    private int horizon;
    private final Text out = new Text();

    @Override
    protected void setup(Context ctx) {
        nAttrs = ctx.getConfiguration().getStrings(Mr2Driver.CONF_ATTRIBUTES).length;
        periodEnd = Dates.parse(ctx.getConfiguration().get(Mr2Driver.CONF_END));
        horizon = ctx.getConfiguration().getInt(Mr2Driver.CONF_HORIZON, 7);
        mos = new MultipleOutputs<NullWritable, Text>(ctx);
    }

    @Override
    protected void reduce(DiskDayKey key, Iterable<ObservationWritable> values, Context ctx)
            throws IOException, InterruptedException {
        String serial = key.getSerial().toString();
        List<ObservationWritable> series = new ArrayList<ObservationWritable>();
        int prev = Integer.MIN_VALUE;
        for (ObservationWritable v : values) {
            int day = key.getEpochDay();
            if (day < prev) {
                ctx.getCounter(Mr2Counter.ORDER_VIOLATIONS).increment(1);
                return;   // driver fails the run: features would be wrong
            }
            if (day == prev) {
                ctx.getCounter(Mr2Counter.DUPLICATE_DATES).increment(1);
                continue;
            }
            series.add(v.copy());
            prev = day;
        }
        int failureDay = LabelCalculator.NO_FAILURE;
        for (ObservationWritable o : series) {
            if (o.getFailure() == 1) {
                failureDay = o.getEpochDay();
                break;
            }
        }
        int lastDay = series.get(series.size() - 1).getEpochDay();
        int[] counts = new int[LabelCalculator.Status.values().length];
        for (int i = 0; i < series.size(); i++) {
            ObservationWritable cur = series.get(i);
            LabelCalculator.Status st = LabelCalculator.label(cur.getEpochDay(), failureDay, lastDay, periodEnd, horizon);
            counts[st.ordinal()]++;
            ctx.getCounter(G_LABEL, st.name()).increment(1);
            if (st.isExcluded()) {
                continue;
            }
            Number[] f = FeatureCalculator.compute(series.subList(0, i + 1), nAttrs);  // past and present only
            StringBuilder sb = new StringBuilder(64 + 10 * f.length);
            sb.append(serial).append(',').append(Dates.format(cur.getEpochDay())).append(',').append(cur.getModel());
            for (Number v : f) {
                sb.append(',').append(FeatureCalculator.format(v));
            }
            Integer y = st.label();
            sb.append(',').append(y == null ? "" : y.toString()).append(',').append(st.name());
            out.set(sb.toString());
            mos.write(Mr2Driver.OUT_FEATURES, NullWritable.get(), out, "features/part");
            ctx.getCounter(Mr2Counter.FEATURE_ROWS).increment(1);
            if (y != null) {
                ctx.getCounter(Mr2Counter.LABELED_ROWS).increment(1);
            }
        }
        String status = failureDay != LabelCalculator.NO_FAILURE ? "FAILED" : lastDay >= periodEnd ? "ACTIVE_AT_END" : "DISAPPEARED";
        ctx.getCounter(Mr2Counter.DISKS).increment(1);
        ctx.getCounter("FAILED".equals(status) ? Mr2Counter.DISKS_FAILED
                : "DISAPPEARED".equals(status) ? Mr2Counter.DISKS_DISAPPEARED : Mr2Counter.DISKS_ACTIVE_AT_END).increment(1);
        StringBuilder q = new StringBuilder();
        q.append(serial).append(',').append(series.get(series.size() - 1).getModel()).append(',').append(series.size())
                .append(',').append(Dates.format(series.get(0).getEpochDay())).append(',').append(Dates.format(lastDay))
                .append(',').append(failureDay != LabelCalculator.NO_FAILURE ? Dates.format(failureDay) : "")
                .append(',').append(status)
                .append(',').append(counts[LabelCalculator.Status.POSITIVE.ordinal()])
                .append(',').append(counts[LabelCalculator.Status.NEGATIVE.ordinal()])
                .append(',').append(counts[LabelCalculator.Status.CENSORED_END_OF_PERIOD.ordinal()])
                .append(',').append(counts[LabelCalculator.Status.CENSORED_NO_FOLLOW_UP.ordinal()])
                .append(',').append(counts[LabelCalculator.Status.EXCLUDED_FAILURE_DAY.ordinal()]
                        + counts[LabelCalculator.Status.EXCLUDED_AFTER_FAILURE.ordinal()]);
        out.set(q.toString());
        mos.write(Mr2Driver.OUT_QUALITY, NullWritable.get(), out, "quality/part");
    }

    @Override
    protected void cleanup(Context ctx) throws IOException, InterruptedException {
        mos.close();
    }
}
