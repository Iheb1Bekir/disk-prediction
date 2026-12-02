package tn.isima.p01.common;

import java.io.DataInput;
import java.io.DataOutput;
import java.io.IOException;
import java.util.Arrays;

import org.apache.hadoop.io.Text;
import org.apache.hadoop.io.Writable;
import org.apache.hadoop.io.WritableUtils;

/**
 * One daily SMART observation of a disk (map output value of MR1 and MR2).
 *
 * <p>Missing values are explicit: a presence bitmask marks which SMART attributes (and the capacity) were
 * reported. A missing value is never stored or emitted as zero. SMART raw counters are written as VLongs
 * because most of them are small (often 0), which keeps the shuffle compact.
 */
public class ObservationWritable implements Writable {
    public static final int MAX_ATTRIBUTES = 63;

    private int epochDay;
    private final Text model = new Text();
    private boolean hasCapacity;
    private long capacity;
    private byte failure;
    private int nAttrs;
    private long presentMask;
    private long[] values = new long[0];
    private final Text sourceFile = new Text();
    private long sourceOffset = -1;
    private int dupCount = 1;

    public ObservationWritable() { }

    public ObservationWritable(int nAttrs) {
        reset(nAttrs);
    }

    public final void reset(int n) {
        if (n < 0 || n > MAX_ATTRIBUTES) {
            throw new IllegalArgumentException("unsupported number of attributes: " + n);
        }
        nAttrs = n;
        if (values.length != n) {
            values = new long[n];
        } else {
            Arrays.fill(values, 0L);
        }
        presentMask = 0L;
        epochDay = 0;
        model.clear();
        hasCapacity = false;
        capacity = 0L;
        failure = 0;
        sourceFile.clear();
        sourceOffset = -1;
        dupCount = 1;
    }

    public int getEpochDay() { return epochDay; }
    public void setEpochDay(int d) { epochDay = d; }
    public Text getModel() { return model; }
    public void setModel(String m) { model.set(m); }
    public boolean hasCapacity() { return hasCapacity; }
    public long getCapacity() { return capacity; }
    public void setCapacity(long c) { capacity = c; hasCapacity = true; }
    public void clearCapacity() { capacity = 0L; hasCapacity = false; }
    public int getFailure() { return failure; }
    public void setFailure(int f) { failure = (byte) f; }
    public int getAttributeCount() { return nAttrs; }
    public Text getSourceFile() { return sourceFile; }
    public void setSourceFile(String f) { sourceFile.set(f); }
    public long getSourceOffset() { return sourceOffset; }
    public void setSourceOffset(long o) { sourceOffset = o; }
    public int getDupCount() { return dupCount; }
    public void setDupCount(int c) { dupCount = c; }

    public boolean isPresent(int i) {
        return (presentMask & (1L << i)) != 0;
    }

    public long get(int i) {
        if (!isPresent(i)) {
            throw new IllegalStateException("attribute " + i + " is missing");
        }
        return values[i];
    }

    /** Value or null when the attribute was not reported. */
    public Long getOrNull(int i) {
        return isPresent(i) ? Long.valueOf(values[i]) : null;
    }

    public void set(int i, long v) {
        values[i] = v;
        presentMask |= (1L << i);
    }

    public void setMissing(int i) {
        values[i] = 0L;
        presentMask &= ~(1L << i);
    }

    public int missingCount() {
        return nAttrs - Long.bitCount(presentMask);
    }

    /** True when both records carry exactly the same measurements (used to tell exact duplicates from conflicts). */
    public boolean sameMeasurements(ObservationWritable o) {
        if (nAttrs != o.nAttrs || presentMask != o.presentMask || failure != o.failure
                || hasCapacity != o.hasCapacity || capacity != o.capacity || !model.equals(o.model)) {
            return false;
        }
        for (int i = 0; i < nAttrs; i++) {
            if (isPresent(i) && values[i] != o.values[i]) {
                return false;
            }
        }
        return true;
    }

    public ObservationWritable copy() {
        ObservationWritable c = new ObservationWritable(nAttrs);
        c.epochDay = epochDay;
        c.model.set(model);
        c.hasCapacity = hasCapacity;
        c.capacity = capacity;
        c.failure = failure;
        c.presentMask = presentMask;
        System.arraycopy(values, 0, c.values, 0, nAttrs);
        c.sourceFile.set(sourceFile);
        c.sourceOffset = sourceOffset;
        c.dupCount = dupCount;
        return c;
    }

    @Override
    public void write(DataOutput out) throws IOException {
        out.writeInt(epochDay);
        model.write(out);
        out.writeBoolean(hasCapacity);
        if (hasCapacity) {
            out.writeLong(capacity);
        }
        out.writeByte(failure);
        out.writeByte(nAttrs);
        out.writeLong(presentMask);
        for (int i = 0; i < nAttrs; i++) {
            if (isPresent(i)) {
                WritableUtils.writeVLong(out, values[i]);
            }
        }
        sourceFile.write(out);
        WritableUtils.writeVLong(out, sourceOffset);
        WritableUtils.writeVInt(out, dupCount);
    }

    @Override
    public void readFields(DataInput in) throws IOException {
        epochDay = in.readInt();
        model.readFields(in);
        hasCapacity = in.readBoolean();
        capacity = hasCapacity ? in.readLong() : 0L;
        failure = in.readByte();
        int n = in.readByte();
        if (values.length != n) {
            values = new long[n];
        }
        nAttrs = n;
        presentMask = in.readLong();
        for (int i = 0; i < n; i++) {
            values[i] = isPresent(i) ? WritableUtils.readVLong(in) : 0L;
        }
        sourceFile.readFields(in);
        sourceOffset = WritableUtils.readVLong(in);
        dupCount = WritableUtils.readVInt(in);
    }

    @Override
    public String toString() {
        return Dates.format(epochDay) + " " + model + " f=" + failure + " mask=" + Long.toBinaryString(presentMask)
                + " " + Arrays.toString(values) + " src=" + sourceFile + ":" + sourceOffset;
    }
}
