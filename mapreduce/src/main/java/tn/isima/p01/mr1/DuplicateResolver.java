package tn.isima.p01.mr1;

import java.util.Comparator;
import java.util.List;

import tn.isima.p01.common.ObservationWritable;

/**
 * Public, order-independent rule for several records of the same (serial_number, date):
 * <ol>
 *   <li>keep the most complete record (fewest missing selected attributes);</li>
 *   <li>tie: keep the record of the smallest (source_file, source_offset), i.e. the earliest original line;</li>
 *   <li>a failure reported by any duplicate is preserved on the kept record (failure = max), so an event is never lost.</li>
 * </ol>
 * The other records are written to mr1/rejected with reason DUPLICATE_SERIAL_DATE and a link to the kept line.
 */
public final class DuplicateResolver {
    public static final Comparator<ObservationWritable> PREFERENCE = new Comparator<ObservationWritable>() {
        @Override
        public int compare(ObservationWritable a, ObservationWritable b) {
            int c = Integer.compare(a.missingCount(), b.missingCount());
            if (c != 0) {
                return c;
            }
            c = a.getSourceFile().compareTo(b.getSourceFile());
            return c != 0 ? c : Long.compare(a.getSourceOffset(), b.getSourceOffset());
        }
    };

    private DuplicateResolver() { }

    public static int keptIndex(List<ObservationWritable> group) {
        int best = 0;
        for (int i = 1; i < group.size(); i++) {
            if (PREFERENCE.compare(group.get(i), group.get(best)) < 0) {
                best = i;
            }
        }
        return best;
    }

    /** Returns a copy of the kept record with dup_count and the preserved failure flag set. */
    public static ObservationWritable resolve(List<ObservationWritable> group) {
        ObservationWritable kept = group.get(keptIndex(group)).copy();
        int failure = 0;
        for (ObservationWritable o : group) {
            failure = Math.max(failure, o.getFailure());
        }
        kept.setFailure(failure);
        kept.setDupCount(group.size());
        return kept;
    }

    /** True when at least two records of the group disagree on a measurement (not an exact duplicate). */
    public static boolean hasConflict(List<ObservationWritable> group) {
        for (int i = 1; i < group.size(); i++) {
            if (!group.get(i).sameMeasurements(group.get(0))) {
                return true;
            }
        }
        return false;
    }
}
