package tn.isima.p01.common;

/**
 * Text layout of MR1 cleaned records (= MR2 input = silver table source). CSV without quoting
 * (Backblaze serials/models contain no comma, verified by the dataset audit); an empty field means NULL.
 */
public final class CleanedRecord {
    private CleanedRecord() { }

    public static String header(String[] attrs) {
        return "serial_number,obs_date,model,capacity_bytes,failure," + String.join(",", attrs)
                + ",missing_attr_count,dup_count,source_file,source_offset";
    }

    public static String format(String serial, ObservationWritable o, String[] attrs) {
        StringBuilder sb = new StringBuilder(96 + 12 * attrs.length);
        sb.append(serial).append(',').append(Dates.format(o.getEpochDay())).append(',').append(o.getModel()).append(',');
        if (o.hasCapacity()) {
            sb.append(o.getCapacity());
        }
        sb.append(',').append(o.getFailure());
        for (int a = 0; a < attrs.length; a++) {
            sb.append(',');
            if (o.isPresent(a)) {
                sb.append(o.get(a));
            }
        }
        sb.append(',').append(o.missingCount()).append(',').append(o.getDupCount()).append(',')
                .append(o.getSourceFile()).append(',').append(o.getSourceOffset());
        return sb.toString();
    }

    /** Parses a cleaned line into {@code into} and returns the serial; throws IllegalArgumentException if malformed. */
    public static String parse(String line, int nAttrs, ObservationWritable into) {
        String[] f = line.split(",", -1);
        int expected = 5 + nAttrs + 4;
        if (f.length != expected) {
            throw new IllegalArgumentException("cleaned record has " + f.length + " fields, expected " + expected);
        }
        into.reset(nAttrs);
        String serial = f[0];
        if (serial.isEmpty()) {
            throw new IllegalArgumentException("empty serial");
        }
        into.setEpochDay(Dates.parse(f[1]));
        into.setModel(f[2]);
        if (!f[3].isEmpty()) {
            into.setCapacity(Long.parseLong(f[3]));
        }
        into.setFailure(Integer.parseInt(f[4]));
        for (int a = 0; a < nAttrs; a++) {
            String v = f[5 + a];
            if (v.isEmpty()) {
                into.setMissing(a);
            } else {
                into.set(a, Long.parseLong(v));
            }
        }
        into.setDupCount(Integer.parseInt(f[5 + nAttrs + 1]));
        into.setSourceFile(f[5 + nAttrs + 2]);
        into.setSourceOffset(Long.parseLong(f[5 + nAttrs + 3]));
        return serial;
    }
}
