package tn.isima.p01.common;

import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertFalse;
import static org.junit.jupiter.api.Assertions.assertNull;
import static org.junit.jupiter.api.Assertions.assertThrows;
import static org.junit.jupiter.api.Assertions.assertTrue;

import java.io.ByteArrayInputStream;
import java.io.ByteArrayOutputStream;
import java.io.DataInputStream;
import java.io.DataOutputStream;
import java.io.IOException;
import java.util.Collections;
import java.util.Random;

import org.junit.jupiter.api.Test;

import tn.isima.p01.TestUtil;

/** Key ordering/grouping/partitioning, Writable round trip, raw-line validation (T01). */
class CommonTest {
    private static final int D0 = Dates.parse("2025-01-01");
    private static final int D9 = Dates.parse("2025-01-10");

    private static byte[] bytes(DiskDayKey k) throws IOException {
        ByteArrayOutputStream bo = new ByteArrayOutputStream();
        k.write(new DataOutputStream(bo));
        return bo.toByteArray();
    }

    @Test
    void rawSortComparatorAgreesWithCompareTo() throws IOException {
        Random r = new Random(42);
        DiskDayKey.SortComparator raw = new DiskDayKey.SortComparator();
        for (int i = 0; i < 2000; i++) {
            DiskDayKey a = new DiskDayKey("S" + r.nextInt(30), D0 + r.nextInt(90));
            DiskDayKey b = new DiskDayKey("S" + r.nextInt(30), D0 + r.nextInt(90));
            byte[] ba = bytes(a);
            byte[] bb = bytes(b);
            assertEquals(Integer.signum(a.compareTo(b)), Integer.signum(raw.compare(ba, 0, ba.length, bb, 0, bb.length)));
        }
    }

    @Test
    void groupingIgnoresDateAndPartitionerUsesSerialOnly() throws IOException {
        DiskDayKey early = new DiskDayKey("ZA1234", D0);
        DiskDayKey late = new DiskDayKey("ZA1234", D9);
        DiskDayKey other = new DiskDayKey("ZA1235", D0);
        DiskDayKey.GroupingComparator g = new DiskDayKey.GroupingComparator();
        byte[] e = bytes(early);
        byte[] l = bytes(late);
        byte[] o = bytes(other);
        assertEquals(0, g.compare(e, 0, e.length, l, 0, l.length));
        assertTrue(g.compare(e, 0, e.length, o, 0, o.length) != 0);
        assertTrue(new DiskDayKey.SortComparator().compare(e, 0, e.length, l, 0, l.length) < 0, "date is the secondary key");
        DiskDayKey.DiskPartitioner p = new DiskDayKey.DiskPartitioner();
        for (int n = 1; n <= 8; n++) {
            assertEquals(p.getPartition(early, null, n), p.getPartition(late, null, n));
        }
    }

    @Test
    void observationWritableRoundTripKeepsNulls() throws IOException {
        ObservationWritable o = new ObservationWritable(3);
        o.setEpochDay(D9);
        o.setModel("ST4000DM000");
        o.setFailure(1);
        o.set(0, 123456789012L);
        o.setMissing(1);
        o.set(2, 0L);
        o.setSourceFile("2025-01-10.csv");
        o.setSourceOffset(4242);
        ByteArrayOutputStream bo = new ByteArrayOutputStream();
        o.write(new DataOutputStream(bo));
        ObservationWritable r = new ObservationWritable();
        r.readFields(new DataInputStream(new ByteArrayInputStream(bo.toByteArray())));
        assertTrue(r.sameMeasurements(o));
        assertFalse(r.hasCapacity());
        assertNull(r.getOrNull(1), "missing must stay missing, not 0");
        assertEquals(Long.valueOf(0L), r.getOrNull(2));
        assertEquals(1, r.missingCount());
        assertEquals("2025-01-10.csv", r.getSourceFile().toString());
    }

    @Test
    void t01AbsentColumnAndEmptyValueAreNullNeverZero() {
        String[] attrs = {"smart_5_raw", "smart_187_raw", "smart_197_raw"};
        RawRecordParser p = new RawRecordParser("﻿date,serial_number,model,capacity_bytes,failure,smart_5_raw,smart_197_raw",
                attrs, null, D0, D9, D0);
        assertEquals(Collections.singletonList("smart_187_raw"), p.missingAttributeColumns());
        RawRecordParser.Result r = p.parse("2025-01-01,S1,M1,-1,0,,7\r", "2025-01-01.csv", 10);
        assertTrue(r.isValid());
        assertNull(r.obs.getOrNull(0), "empty value -> NULL");
        assertNull(r.obs.getOrNull(1), "absent column -> NULL");
        assertEquals(Long.valueOf(7), r.obs.getOrNull(2));
        assertTrue(r.capacityUnknown);
        assertFalse(r.obs.hasCapacity());
        assertEquals(2, r.obs.missingCount());
    }

    @Test
    void invalidRecordsAreRejectedWithReason() {
        String[] attrs = {"smart_5_raw"};
        RawRecordParser p = new RawRecordParser("date,serial_number,model,capacity_bytes,failure,smart_5_raw",
                attrs, Collections.singleton("M1"), D0, D9, D0);
        assertEquals(RawRecordParser.Reason.MALFORMED_FIELD_COUNT, p.parse("2025-01-01,S1,M1,1,0", "f", 1).reason);
        assertEquals(RawRecordParser.Reason.INVALID_DATE, p.parse("2025-02-30,S1,M1,1,0,1", "f", 1).reason);
        assertEquals(RawRecordParser.Reason.OUT_OF_PERIOD, p.parse("2024-12-31,S1,M1,1,0,1", "f", 1).reason);
        assertEquals(RawRecordParser.Reason.DATE_FILE_MISMATCH, p.parse("2025-01-02,S1,M1,1,0,1", "f", 1).reason);
        assertEquals(RawRecordParser.Reason.MISSING_SERIAL, p.parse("2025-01-01, ,M1,1,0,1", "f", 1).reason);
        assertEquals(RawRecordParser.Reason.INVALID_FAILURE, p.parse("2025-01-01,S1,M1,1,yes,1", "f", 1).reason);
        assertEquals(RawRecordParser.Reason.INVALID_NUMBER, p.parse("2025-01-01,S1,M1,1,0,1.5e3", "f", 1).reason);
        assertTrue(p.parse("2025-01-01,S1,M2,1,0,1", "f", 1).filtered, "out-of-scope model is filtered, not rejected");
        assertTrue(p.isHeader("date,serial_number,model,capacity_bytes,failure,smart_5_raw\r"));
        RawRecordParser noFailure = new RawRecordParser("date,serial_number,model,capacity_bytes", attrs, null, D0, D9, D0);
        assertEquals(RawRecordParser.Reason.MISSING_REQUIRED_COLUMN, noFailure.parse("2025-01-01,S1,M1,1", "f", 1).reason);
    }

    @Test
    void cleanedRecordRoundTrip() {
        String line = TestUtil.cleaned("S9", "2025-01-03", 5L, null, 0L, 1);
        assertEquals("S9,2025-01-03,ST4000DM000,4000787030016,1,5,,0,1,1,2025-01-03.csv,100", line);
        ObservationWritable o = new ObservationWritable();
        assertEquals("S9", CleanedRecord.parse(line, 3, o));
        assertNull(o.getOrNull(1));
        assertEquals(1, o.getFailure());
        assertThrows(IllegalArgumentException.class, () -> CleanedRecord.parse("S9,2025-01-03", 3, o));
        assertThrows(IllegalArgumentException.class, () -> Dates.parse("2025-1-3"));
    }
}
