package tn.isima.p01.mr2;

/**
 * Seven-day target built from the FUTURE of t only (never used as a feature).
 * <pre>
 * t == failure_date            -> EXCLUDED_FAILURE_DAY   (the event itself, not a prediction point)
 * t >  failure_date            -> EXCLUDED_AFTER_FAILURE (anomalous records after a declared failure)
 * t + H > period_end           -> CENSORED_END_OF_PERIOD (last H days of the collection interval, PDF 6.4)
 * 0 < failure_date - t <= H    -> POSITIVE (y=1)
 * last_observation < t + H     -> CENSORED_NO_FOLLOW_UP  (disk disappears without failure=1: unknown outcome,
 *                                                       NOT a failure and NOT a negative)
 * otherwise                    -> NEGATIVE (y=0): disk still observed at/after t+H with no failure in (t, t+H]
 * </pre>
 * A declared failure is the last record of a disk, so being observed at or after t+H proves the absence of a
 * failure in (t, t+H] even if some intermediate days are missing in the daily files.
 */
public final class LabelCalculator {
    public static final int NO_FAILURE = Integer.MIN_VALUE;

    public enum Status {
        POSITIVE, NEGATIVE, CENSORED_END_OF_PERIOD, CENSORED_NO_FOLLOW_UP, EXCLUDED_FAILURE_DAY, EXCLUDED_AFTER_FAILURE;

        public boolean isExcluded() {
            return this == EXCLUDED_FAILURE_DAY || this == EXCLUDED_AFTER_FAILURE;
        }

        /** 1, 0, or null for censored/excluded samples. */
        public Integer label() {
            return this == POSITIVE ? Integer.valueOf(1) : this == NEGATIVE ? Integer.valueOf(0) : null;
        }
    }

    private LabelCalculator() { }

    public static Status label(int t, int failureDay, int lastObsDay, int periodEnd, int horizon) {
        if (failureDay != NO_FAILURE && t == failureDay) {
            return Status.EXCLUDED_FAILURE_DAY;
        }
        if (failureDay != NO_FAILURE && t > failureDay) {
            return Status.EXCLUDED_AFTER_FAILURE;
        }
        if (t + horizon > periodEnd) {
            return Status.CENSORED_END_OF_PERIOD;
        }
        if (failureDay != NO_FAILURE && failureDay - t <= horizon) {
            return Status.POSITIVE;
        }
        if (lastObsDay < t + horizon) {
            return Status.CENSORED_NO_FOLLOW_UP;
        }
        return Status.NEGATIVE;
    }
}
