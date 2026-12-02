package tn.isima.p01.common;

import java.io.DataInput;
import java.io.DataOutput;
import java.io.IOException;

import org.apache.hadoop.io.Text;
import org.apache.hadoop.io.Writable;
import org.apache.hadoop.io.WritableComparable;
import org.apache.hadoop.io.WritableComparator;
import org.apache.hadoop.io.WritableUtils;
import org.apache.hadoop.mapreduce.Partitioner;

/**
 * Composite intermediate key (natural key = serial_number, secondary key = observation date).
 *
 * <p>Secondary sort contract used by MR1 and MR2:
 * <ul>
 *   <li>{@link DiskPartitioner}: partition on the serial only, so every day of a disk reaches the same reducer;</li>
 *   <li>{@link SortComparator}: order by (serial bytes, epoch day) directly on the serialized bytes;</li>
 *   <li>{@link GroupingComparator}: group on the serial only, so one reduce() call receives the whole disk series
 *       already in chronological order (the key object is updated by Hadoop while values are iterated).</li>
 * </ul>
 * Writable choice: Text (UTF-8, raw-comparable) + int epoch day (4 bytes, exact day arithmetic) instead of a
 * "serial|date" Text, which would sort dates lexicographically and cost string parsing in every comparison.
 */
public class DiskDayKey implements WritableComparable<DiskDayKey> {

    static {
        WritableComparator.define(DiskDayKey.class, new SortComparator());
    }

    private final Text serial = new Text();
    private int epochDay;

    public DiskDayKey() { }

    public DiskDayKey(String serial, int epochDay) {
        set(serial, epochDay);
    }

    public void set(String s, int day) {
        serial.set(s);
        epochDay = day;
    }

    public Text getSerial() {
        return serial;
    }

    public int getEpochDay() {
        return epochDay;
    }

    @Override
    public void write(DataOutput out) throws IOException {
        serial.write(out);
        out.writeInt(epochDay);
    }

    @Override
    public void readFields(DataInput in) throws IOException {
        serial.readFields(in);
        epochDay = in.readInt();
    }

    @Override
    public int compareTo(DiskDayKey o) {
        int c = serial.compareTo(o.serial);
        return c != 0 ? c : Integer.compare(epochDay, o.epochDay);
    }

    @Override
    public boolean equals(Object o) {
        return o instanceof DiskDayKey && compareTo((DiskDayKey) o) == 0;
    }

    @Override
    public int hashCode() {
        return serial.hashCode() * 31 + epochDay;
    }

    @Override
    public String toString() {
        return serial + "@" + Dates.format(epochDay);
    }

    /** Raw-byte comparator: serial (Text order = unsigned bytes) then epoch day; no deserialization in the shuffle. */
    public static class SortComparator extends WritableComparator {
        public SortComparator() {
            super(DiskDayKey.class);
        }

        @Override
        public int compare(byte[] b1, int s1, int l1, byte[] b2, int s2, int l2) {
            try {
                int n1 = WritableUtils.decodeVIntSize(b1[s1]);
                int n2 = WritableUtils.decodeVIntSize(b2[s2]);
                int len1 = readVInt(b1, s1);
                int len2 = readVInt(b2, s2);
                int c = compareBytes(b1, s1 + n1, len1, b2, s2 + n2, len2);
                if (c != 0) {
                    return c;
                }
                return Integer.compare(readInt(b1, s1 + n1 + len1), readInt(b2, s2 + n2 + len2));
            } catch (IOException e) {
                throw new IllegalArgumentException(e);
            }
        }

        @Override
        @SuppressWarnings("rawtypes")
        public int compare(WritableComparable a, WritableComparable b) {
            return ((DiskDayKey) a).compareTo((DiskDayKey) b);
        }
    }

    /** Groups reduce input on the natural key (serial) only. */
    public static class GroupingComparator extends WritableComparator {
        public GroupingComparator() {
            super(DiskDayKey.class);
        }

        @Override
        public int compare(byte[] b1, int s1, int l1, byte[] b2, int s2, int l2) {
            try {
                int n1 = WritableUtils.decodeVIntSize(b1[s1]);
                int n2 = WritableUtils.decodeVIntSize(b2[s2]);
                return compareBytes(b1, s1 + n1, readVInt(b1, s1), b2, s2 + n2, readVInt(b2, s2));
            } catch (IOException e) {
                throw new IllegalArgumentException(e);
            }
        }

        @Override
        @SuppressWarnings("rawtypes")
        public int compare(WritableComparable a, WritableComparable b) {
            return ((DiskDayKey) a).serial.compareTo(((DiskDayKey) b).serial);
        }
    }

    /** Partitions on the serial only (deterministic Text hash), never on the date. */
    public static class DiskPartitioner extends Partitioner<DiskDayKey, Writable> {
        @Override
        public int getPartition(DiskDayKey key, Writable value, int numPartitions) {
            return (key.serial.hashCode() & Integer.MAX_VALUE) % numPartitions;
        }
    }
}
