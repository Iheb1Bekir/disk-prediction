package tn.isima.p01.mr1;

import java.io.IOException;
import java.util.ArrayList;
import java.util.List;

import org.apache.hadoop.io.NullWritable;
import org.apache.hadoop.io.Text;
import org.apache.hadoop.mapreduce.Reducer;
import org.apache.hadoop.mapreduce.lib.output.MultipleOutputs;

import tn.isima.p01.common.CleanedRecord;
import tn.isima.p01.common.Dates;
import tn.isima.p01.common.DiskDayKey;
import tn.isima.p01.common.ObservationWritable;
import tn.isima.p01.common.RawRecordParser;

/**
 * MR1 reducer: one call per disk (grouping on serial), values arrive sorted by date (secondary sort).
 * Resolves same-day duplicates, writes cleaned daily records (cleaned/), the disk profile (profiles/)
 * and duplicate rejects (rejected/). Memory per disk is bounded by the number of records of one day.
 */
public class Mr1Reducer extends Reducer<DiskDayKey, ObservationWritable, NullWritable, Text> {
    static final String G_PARTITION = "MR1 records per reducer";

    private MultipleOutputs<NullWritable, Text> mos;
    private String[] attrs;
    private int periodEnd;
    private String partitionName;
    private final Text out = new Text();

    @Override
    protected void setup(Context ctx) {
        attrs = ctx.getConfiguration().getStrings(Mr1Driver.CONF_ATTRIBUTES);
        periodEnd = Dates.parse(ctx.getConfiguration().get(Mr1Driver.CONF_END));
        partitionName = String.format("reducer-%03d", ctx.getTaskAttemptID().getTaskID().getId());
        mos = new MultipleOutputs<NullWritable, Text>(ctx);
    }

    @Override
    protected void reduce(DiskDayKey key, Iterable<ObservationWritable> values, Context ctx)
            throws IOException, InterruptedException {
        String serial = key.getSerial().toString();
        DiskProfile profile = new DiskProfile(serial, attrs, periodEnd);
        List<ObservationWritable> sameDay = new ArrayList<ObservationWritable>();
        int currentDay = Integer.MIN_VALUE;
        long records = 0;
        for (ObservationWritable v : values) {
            int day = key.getEpochDay();          // key fields follow the current value (secondary sort)
            if (day < currentDay) {
                ctx.getCounter(Mr1Counter.ORDER_VIOLATIONS).increment(1);
            }
            if (day != currentDay && !sameDay.isEmpty()) {
                flush(serial, sameDay, profile, ctx);
                sameDay.clear();
            }
            currentDay = day;
            sameDay.add(v.copy());                // Hadoop reuses the value instance
            records++;
        }
        if (!sameDay.isEmpty()) {
            flush(serial, sameDay, profile, ctx);
        }
        out.set(profile.toCsv());
        mos.write(Mr1Driver.OUT_PROFILES, NullWritable.get(), out, "profiles/part");
        ctx.getCounter(Mr1Counter.DISKS).increment(1);
        String status = profile.endStatus();
        if (DiskProfile.FAILED.equals(status)) {
            ctx.getCounter(Mr1Counter.DISKS_FAILED).increment(1);
        } else if (DiskProfile.DISAPPEARED.equals(status)) {
            ctx.getCounter(Mr1Counter.DISKS_DISAPPEARED).increment(1);
        } else {
            ctx.getCounter(Mr1Counter.DISKS_ACTIVE_AT_END).increment(1);
        }
        if (profile.modelChanged()) {
            ctx.getCounter(Mr1Counter.DISKS_MODEL_CHANGE).increment(1);
        }
        ctx.getCounter(G_PARTITION, partitionName).increment(records);
    }

    private void flush(String serial, List<ObservationWritable> group, DiskProfile profile, Context ctx)
            throws IOException, InterruptedException {
        ObservationWritable kept = DuplicateResolver.resolve(group);
        if (group.size() > 1) {
            int keptIdx = DuplicateResolver.keptIndex(group);
            boolean conflict = DuplicateResolver.hasConflict(group);
            ctx.getCounter(Mr1Counter.DUPLICATE_GROUPS).increment(1);
            ctx.getCounter(Mr1Counter.DUPLICATE_RECORDS_DROPPED).increment(group.size() - 1);
            if (conflict) {
                ctx.getCounter(Mr1Counter.DUPLICATE_CONFLICTS).increment(1);
            }
            for (int i = 0; i < group.size(); i++) {
                if (i == keptIdx) {
                    continue;
                }
                ObservationWritable d = group.get(i);
                ctx.getCounter(Mr1Counter.REJECTED_RECORDS).increment(1);
                ctx.getCounter(Mr1Mapper.G_REJECT, RawRecordParser.Reason.DUPLICATE_SERIAL_DATE.name()).increment(1);
                out.set(RawRecordParser.Reason.DUPLICATE_SERIAL_DATE.name() + '\t' + d.getSourceFile() + '\t'
                        + d.getSourceOffset() + "\tkept=" + kept.getSourceFile() + ':' + kept.getSourceOffset()
                        + " conflict=" + conflict + '\t' + CleanedRecord.format(serial, d, attrs));
                mos.write(Mr1Driver.OUT_REJECTED, NullWritable.get(), out, "rejected/part");
            }
        }
        profile.add(kept);
        out.set(CleanedRecord.format(serial, kept, attrs));
        mos.write(Mr1Driver.OUT_CLEANED, NullWritable.get(), out, "cleaned/part");
        ctx.getCounter(Mr1Counter.CLEANED_RECORDS).increment(1);
    }

    @Override
    protected void cleanup(Context ctx) throws IOException, InterruptedException {
        mos.close();
    }
}
