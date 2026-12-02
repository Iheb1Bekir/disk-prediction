# Test-period error analysis (2025-03-11 .. 2025-03-24, threshold 0.7730)

Signal = at least one of SMART 5/187/197/198 > 0 on day t.

| Cell | rows | distinct disks | rows with signal |
|---|---:|---:|---:|
| negative/alert | 341 | 58 | 100.0% |
| negative/no alert | 580,312 | 41,532 | 16.2% |
| positive/alert | 61 | 19 | 100.0% |
| positive/no alert | 242 | 51 | 93.8% |

| Positive rows | rows | recall |
|---|---:|---:|
| silent (all error counters 0) | 15 | 0.0% |
| with signal | 288 | 21.2% |

Event level: 19 of 59 failing disks of the test period received at least one alert during their 7 days before failure (32.2%); 1 of these 59 disks never showed any error counter > 0 (detected: 0).

False alarms: 341 rows on 58 distinct disks (24.4 alerts per day over ~41,497 disks); 100.0% of the alerted rows carry an error signal; 7 of the alerted disks do fail later in the quarter (beyond the 7-day horizon), i.e. counted as false alarms by the protocol although they are early warnings.
