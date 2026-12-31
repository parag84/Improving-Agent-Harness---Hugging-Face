# Success rules, fixed before any model run

**Claim under test.** A fixed model (Haiku) scores higher when only the harness around it is
improved by an automated loop, and the gain holds on cases the loop never saw.

**Score.** Share of the three fields (cause, site, action) that are right, averaged over cases and
trials. A reply that is not valid JSON scores zero. The share of cases with all three right is
reported beside it.

**Run-to-run noise.** The absolute difference between two scorings of the starting harness on the
practice set.

- **Supported:** the held-out score rises by more than the noise, and the same harness also beats
  the starting harness on 50 fresh cases.
- **Not supported:** practice rises but held-out does not.
- **Inconclusive:** no change is kept in 3 rounds, or the held-out change is within noise.

Any other pattern (for example held-out rises but the fresh cases do not) is reported as mixed.
All outcomes are reported as they fall. If practice starts above 80%, the cases are made harder and
both sets rebuilt before any harness change; every difficulty level tried is reported.

## Added 31 December 2026, before any harness change

Practice was above 80% at all 3 planned difficulty levels: 91.7%, 85.0% and 87.2%. The held-out set
was not run. Levels 4 and 5 were added, in which side effects look like faults of their own and
alarms give readings instead of verdicts. The success rules, the score and the 80% limit are
unchanged. The first level at or below 80% is used.
