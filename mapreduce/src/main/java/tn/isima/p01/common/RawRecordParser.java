package tn.isima.p01.common;

import java.util.ArrayList;
import java.util.HashMap;
import java.util.List;
import java.util.Map;
import java.util.Set;

/**
 * Pure (Hadoop-free) validation of one original Backblaze CSV line against the header of its own file.
 * Columns are resolved by name, so files whose schema differs (added/removed SMART columns) are handled;
 * an attribute absent from a header is reported as missing (null), never as zero.
 */
public final class RawRecordParser {

    /** Public rejection reasons (also the names of the Hadoop counters of group "MR1 rejected by reason"). */
    public enum Reason {
        MISSING_REQUIRED_COLUMN, MALFORMED_FIELD_COUNT, ENCODING_ERROR, EMPTY_LINE, MISSING_SERIAL, INVALID_DATE,
        OUT_OF_PERIOD, DATE_FILE_MISMATCH, MISSING_MODEL, INVALID_FAILURE, INVALID_NUMBER, DUPLICATE_SERIAL_DATE
    }

    public static final String[] REQUIRED = {"date", "serial_number", "model", "capacity_bytes", "failure"};

    /** Outcome of parsing one line: valid observation, out-of-scope model (filtered) or rejection. */
    public static final class Result {
        public final ObservationWritable obs;
        public final String serial;
        public final Reason reason;
        public final String detail;
        public final boolean filtered;
        public final boolean capacityUnknown;

        private Result(ObservationWritable obs, String serial, Reason reason, String detail, boolean filtered,
                       boolean capacityUnknown) {
            this.obs = obs;
            this.serial = serial;
            this.reason = reason;
            this.detail = detail;
            this.filtered = filtered;
            this.capacityUnknown = capacityUnknown;
        }

        static Result reject(Reason r, String detail) {
            return new Result(null, null, r, detail, false, false);
        }

        public boolean isValid() {
            return reason == null && !filtered;
        }
    }

    private final String header;
    private final String[] attributes;
    private final int nCols;
    private final int iDate;
    private final int iSerial;
    private final int iModel;
    private final int iCapacity;
    private final int iFailure;
    private final int[] attrIdx;
    private final List<String> missingRequired = new ArrayList<String>();
    private final List<String> missingAttributes = new ArrayList<String>();
    private final Set<String> models;
    private final int periodStart;
    private final int periodEnd;
    private final int fileDay;

    /**
     * @param headerLine first line of the source file (BOM tolerated)
     * @param models     models in scope, or null for all models
     * @param fileDay    epoch day encoded in the file name (yyyy-MM-dd.csv) or Integer.MIN_VALUE if unknown
     */
    public RawRecordParser(String headerLine, String[] attributes, Set<String> models, int periodStart,
                           int periodEnd, int fileDay) {
        String h = headerLine == null ? "" : headerLine;
        if (h.startsWith("﻿")) {
            h = h.substring(1);
        }
        h = stripEol(h);
        this.header = h;
        this.attributes = attributes.clone();
        this.models = models;
        this.periodStart = periodStart;
        this.periodEnd = periodEnd;
        this.fileDay = fileDay;
        String[] cols = h.split(",", -1);
        this.nCols = cols.length;
        Map<String, Integer> idx = new HashMap<String, Integer>();
        for (int i = 0; i < cols.length; i++) {
            idx.put(cols[i].trim(), i);
        }
        for (String r : REQUIRED) {
            if (!idx.containsKey(r)) {
                missingRequired.add(r);
            }
        }
        iDate = index(idx, "date");
        iSerial = index(idx, "serial_number");
        iModel = index(idx, "model");
        iCapacity = index(idx, "capacity_bytes");
        iFailure = index(idx, "failure");
        attrIdx = new int[attributes.length];
        for (int a = 0; a < attributes.length; a++) {
            attrIdx[a] = index(idx, attributes[a]);
            if (attrIdx[a] < 0) {
                missingAttributes.add(attributes[a]);
            }
        }
    }

    private static int index(Map<String, Integer> idx, String name) {
        Integer i = idx.get(name);
        return i == null ? -1 : i;
    }

    private static String stripEol(String s) {
        int end = s.length();
        while (end > 0 && (s.charAt(end - 1) == '\r' || s.charAt(end - 1) == '\n')) {
            end--;
        }
        return s.substring(0, end);
    }

    public List<String> missingAttributeColumns() {
        return missingAttributes;
    }

    public List<String> missingRequiredColumns() {
        return missingRequired;
    }

    public boolean isHeader(String line) {
        String l = stripEol(line);
        if (l.startsWith("﻿")) {
            l = l.substring(1);
        }
        return l.equals(header);
    }

    public Result parse(String rawLine, String sourceFile, long offset) {
        String line = stripEol(rawLine);
        if (!missingRequired.isEmpty()) {
            return Result.reject(Reason.MISSING_REQUIRED_COLUMN, "header lacks " + missingRequired);
        }
        if (line.trim().isEmpty()) {
            return Result.reject(Reason.EMPTY_LINE, "blank line");
        }
        String[] f = line.split(",", -1);
        if (f.length != nCols) {
            return Result.reject(Reason.MALFORMED_FIELD_COUNT, "fields=" + f.length + " expected=" + nCols);
        }
        String serial = f[iSerial].trim();
        if (serial.isEmpty()) {
            return Result.reject(Reason.MISSING_SERIAL, "empty serial_number");
        }
        int day;
        try {
            day = Dates.parse(f[iDate].trim());
        } catch (IllegalArgumentException e) {
            return Result.reject(Reason.INVALID_DATE, "date='" + f[iDate] + "'");
        }
        if (day < periodStart || day > periodEnd) {
            return Result.reject(Reason.OUT_OF_PERIOD, "date=" + f[iDate].trim());
        }
        if (fileDay != Integer.MIN_VALUE && day != fileDay) {
            return Result.reject(Reason.DATE_FILE_MISMATCH, "date=" + f[iDate].trim() + " file_date=" + Dates.format(fileDay));
        }
        String model = f[iModel].trim();
        if (model.isEmpty()) {
            return Result.reject(Reason.MISSING_MODEL, "empty model");
        }
        if (models != null && !models.contains(model)) {
            return new Result(null, serial, null, "model=" + model, true, false);
        }
        String fail = f[iFailure].trim();
        if (!"0".equals(fail) && !"1".equals(fail)) {
            return Result.reject(Reason.INVALID_FAILURE, "failure='" + fail + "'");
        }
        ObservationWritable o = new ObservationWritable(attributes.length);
        o.setEpochDay(day);
        o.setModel(model);
        o.setFailure(fail.charAt(0) - '0');
        o.setSourceFile(sourceFile);
        o.setSourceOffset(offset);
        boolean capacityUnknown = false;
        String cap = f[iCapacity].trim();
        if (!cap.isEmpty()) {
            try {
                long c = Long.parseLong(cap);
                if (c > 0) {
                    o.setCapacity(c);
                } else {
                    capacityUnknown = true;   // Backblaze uses non-positive values for "unknown": kept as null
                }
            } catch (NumberFormatException e) {
                return Result.reject(Reason.INVALID_NUMBER, "capacity_bytes='" + cap + "'");
            }
        } else {
            capacityUnknown = true;
        }
        for (int a = 0; a < attributes.length; a++) {
            int i = attrIdx[a];
            String v = i < 0 ? "" : f[i].trim();
            if (v.isEmpty()) {
                o.setMissing(a);
                continue;
            }
            try {
                o.set(a, Long.parseLong(v));
            } catch (NumberFormatException e) {
                return Result.reject(Reason.INVALID_NUMBER, attributes[a] + "='" + v + "'");
            }
        }
        return new Result(o, serial, null, null, false, capacityUnknown);
    }
}
