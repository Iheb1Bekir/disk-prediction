package tn.isima.p01.common;

import java.time.LocalDate;
import java.time.format.DateTimeParseException;

/** Strict ISO-8601 date helpers. Dates travel as int epoch days: compact, totally ordered, gap arithmetic is exact. */
public final class Dates {
    private Dates() { }

    /** Parses yyyy-MM-dd strictly (2025-02-30 or 2025-1-1 are rejected). */
    public static int parse(String iso) {
        if (iso == null || iso.length() != 10) {
            throw new IllegalArgumentException("invalid date '" + iso + "'");
        }
        try {
            return (int) LocalDate.parse(iso).toEpochDay();
        } catch (DateTimeParseException e) {
            throw new IllegalArgumentException("invalid date '" + iso + "'", e);
        }
    }

    public static String format(int epochDay) {
        return LocalDate.ofEpochDay(epochDay).toString();
    }
}
