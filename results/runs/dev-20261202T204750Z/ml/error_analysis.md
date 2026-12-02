# Test-period error analysis (2025-02-01 .. 2025-02-04, threshold 0.1853)

Signal = at least one of SMART 5/187/197/198 > 0 on day t.

| Cell | rows | distinct disks | rows with signal |
|---|---:|---:|---:|
| negative/alert | 351 | 96 | 100.0% |
| negative/no alert | 16,385 | 4,108 | 13.5% |
| positive/alert | 6 | 2 | 100.0% |
| positive/no alert | 12 | 3 | 66.7% |

| Positive rows | rows | recall |
|---|---:|---:|
| silent (all error counters 0) | 4 | 0.0% |
| with signal | 14 | 42.9% |

Event level: 2 of 5 failing disks of the test period received at least one alert during their 7 days before failure (40.0%); 1 of these 5 disks never showed any error counter > 0 (detected: 0).

False alarms: 351 rows on 96 distinct disks (87.8 alerts per day over ~4,188 disks); 100.0% of the alerted rows carry an error signal; 1 of the alerted disks do fail later in the quarter (beyond the 7-day horizon), i.e. counted as false alarms by the protocol although they are early warnings.
