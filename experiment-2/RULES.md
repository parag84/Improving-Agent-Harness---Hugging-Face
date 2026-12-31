# Success rules for the harder experiment

The first version was written before any model call on these cases. This version was written after the
first pilot and before any practice or held-out case was run. What changed is listed at the end. The commit that holds this file is recorded in
`results/experiment.json` when the full run begins.

**Claim under test.** Operations teams follow rules that nobody has written down. An automated loop that
sees only practice mistakes and their right answers can work those rules out and write them into the
harness, so a fixed model (Haiku) does better on unseen cases.

**Harnesses.** The starting harness gives the task, the allowed answers and the reply format, and says
that not every rule is written down. `rulebook/instructions.md` holds every rule. It shows how well
Haiku can do when told everything. Opus is never given it as a hint.

**Score.** For each case: 2 x credit / (real faults + reported faults). A reported fault at the right
location earns a third each for cause, location and action. Missed faults and invented faults both
lower the score. A case with no real fault scores 100% only if none is reported. Also shown: the share
of cases with all faults right, with the order right too, and with the right evidence too.

**Difficulty.** Set on 40 throwaway pilot cases per level, starting at level 3. A level is used if the
starting harness scores 20% to 80%. The full rulebook must then reach 90% on the same cases, to show
that they are fair. If either fails, nothing else runs until the reason is written down here.

**Cases.** 60 practice cases, 40 of them shown to Opus when Haiku gets them wrong and 20 hidden from
it. 100 held-out cases, 50 on the practice network and 50 on a network never used before. A separate
rule-based program must solve every case from the text alone.

**Loops.** Three, each from the same starting harness, up to 5 rounds each. Opus sees a random dozen
mistakes per round. A change is kept only if the score rises on the 40 shown cases, rises on the 20
hidden cases, and rises over all 60 by more than one standard error. Opus is told whether a change was
kept, not the hidden scores. A change that names a site is rejected.

**Final test.** Run once, after all loops have ended: the starting harness, the three final harnesses,
one rewrite by Opus without feedback and the full rulebook, 2 answers per case, and Opus with the starting harness,
1 answer per case.

- **Supported:** the average held-out gain of the three loops has a 95% range wholly above zero, at
  least two loops each have a range wholly above zero, and so does the average gain on the new network.
- **Not supported:** the average gain is zero or less.
- **Unclear:** anything else.
- **Feedback matters:** the loops' average lead over the rewrite without feedback has a range wholly
  above zero. Reported separately.
- **Gap closed:** the loops' average gain as a share of the rulebook's gain. Reported separately.
- **Improves over several rounds:** at least two loops keep two or more changes. Reported separately.

The 95% range comes from drawing the held-out cases again 10,000 times within each network. It covers
the luck of the draw and Haiku's changes between answers. It does not cover how other loops might have
turned out, which is why each loop's result is shown.

Failed calls are asked again and never scored as wrong. Any later change to this file is dated and says
what had been seen.

## What changed, and what had been seen

All model calls so far used throwaway cases that appear in no other set. They are kept in
`results/first-pilot/`.

**After the 3-case test, 31 December 2026.** Haiku found every fault. One right answer said "cable route
R58" where the answer is R58, and scored 0%. The scorer now accepts a location that names one place
clearly. Levels 5 and 6 were added.

**After the first pilot, 31 December 2026.** That test gave Haiku every rule from the start, to see whether
feedback could improve reasoning alone. Haiku scored 95.8% to 98.5% on levels 2 to 6, which left
nothing to improve.

- **A flaw in the cases.** They never gave the date, which one rule needs, and the rule-based checker had
  it built in. Leaving out that rule, Haiku got the whole case right 40, 40, 39, 38 and 35 times out of
  40 on levels 2 to 6. The date is now shown, and the checker reads it from the text.
- **A new question.** The test now asks whether feedback can recover rules that are not written down. The
  earlier question, whether feedback improves reasoning when every rule is given, was not answered.
- **One rule is less obvious.** A generator now goes only to a running site that other sites depend on.
- **The difficulty range** changed from 40% to 65% to 20% to 80%. The 80% limit is the one used in the
  first experiment.
- **The full rulebook** joined the pilot and the final test as the best score to expect.
