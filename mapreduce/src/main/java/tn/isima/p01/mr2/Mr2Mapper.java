package tn.isima.p01.mr2;

import java.io.IOException;

import org.apache.hadoop.io.LongWritable;
import org.apache.hadoop.io.Text;
import org.apache.hadoop.mapreduce.Mapper;

import tn.isima.p01.common.CleanedRecord;
import tn.isima.p01.common.DiskDayKey;
import tn.isima.p01.common.ObservationWritable;

/**
 * MR2 mapper: reads MR1 cleaned records and emits (serial, date) -> observation (SMART values, quality
 * indicators, failure marker). The failure marker travels only to build the label in the reducer.
 */
public class Mr2Mapper extends Mapper<LongWritable, Text, DiskDayKey, ObservationWritable> {
    private int nAttrs;
    private final DiskDayKey outKey = new DiskDayKey();
    private final ObservationWritable outValue = new ObservationWritable();

    @Override
    protected void setup(Context ctx) {
        nAttrs = ctx.getConfiguration().getStrings(Mr2Driver.CONF_ATTRIBUTES).length;
    }

    @Override
    protected void map(LongWritable offset, Text line, Context ctx) throws IOException, InterruptedException {
        String s = line.toString();
        if (s.isEmpty()) {
            return;
        }
        String serial;
        try {
            serial = CleanedRecord.parse(s, nAttrs, outValue);
        } catch (IllegalArgumentException e) {
            ctx.getCounter(Mr2Counter.BAD_INPUT_LINES).increment(1);
            return;
        }
        ctx.getCounter(Mr2Counter.INPUT_RECORDS).increment(1);
        outKey.set(serial, outValue.getEpochDay());
        ctx.write(outKey, outValue);
    }
}
