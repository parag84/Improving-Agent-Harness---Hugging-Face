# Success rules for the harder experiment

Written before any model call on these cases. The commit that holds this file is recorded in
`results/experiment.json` when the full run begins.

**Claim under test.** A fixed model (Haiku) does better on unseen cases when only its harness is
improved by an automated loop that learns from practice mistakes. This time the harness states every
rule from the start, so a gain cannot come from supplying missing rules.

**Score.** For each case: 2 x credit / (real faults + reported faults). A reported fault at the right
location earns a third each for cause, location and action. Missed faults and invented faults both
lower the score. A case with no real fault scores 100% only if none is reported. Also shown: the share
of cases with all faults right, with the order right too, and with the right evidence too.

**Difficulty.** Set on 40 throwaway pilot cases per level, starting at level 2. The first level where
the starting harness scores 40% to 65% is used. If none does, nothing else runs until the reason is
written down here.

**Cases.** 60 practice cases, 40 of them shown to Opus when Haiku gets them wrong and 20 hidden from
it. 100 held-out cases, 50 on the practice network and 50 on a network never used before. A separate
rule-based program must solve every case from the text alone.

**Loops.** Three, each from the same starting harness, up to 5 rounds each. Opus sees a random dozen
mistakes per round. A change is kept only if the score rises on the 40 shown cases, rises on the 20
hidden cases, and rises over all 60 by more than one standard error. Opus is told whether a change was
kept, not the hidden scores. A change that names a site is rejected.

**Final test.** Run once, after all loops have ended: the starting harness, the three final harnesses
and one rewrite by Opus without feedback, 2 answers per case, and Opus with the starting harness,
1 answer per case.

- **Supported:** the average held-out gain of the three loops has a 95% range wholly above zero, at
  least two loops each have a range wholly above zero, and so does the average gain on the new network.
- **Not supported:** the average gain is zero or less.
- **Unclear:** anything else.
- **Feedback matters:** the loops' average lead over the rewrite without feedback has a range wholly
  above zero. Reported separately.
- **Improves over several rounds:** at least two loops keep two or more changes. Reported separately.

The 95% range comes from drawing the held-out cases again 10,000 times within each network. It covers
the luck of the draw and Haiku's changes between answers. It does not cover how other loops might have
turned out, which is why each loop's result is shown.

Failed calls are asked again and never scored as wrong. Any later change to this file is dated and says
what had been seen.

## Added 31 December 2026, after the 3-case test and before the pilot

The 3-case test used throwaway cases that appear in no other set. Haiku found every fault in all three.

- **Location format.** One right answer said "cable route R58" where the answer is R58, and scored 0%.
  A rewrite could have gained points just by fixing that. The scorer now accepts a location that names
  one place clearly, and the starting harness asks for the ID only.
- **Harder levels.** Because the cases may prove too easy at level 2, levels 5 and 6 were added, with up
  to 5 faults and more alarms. The way the level is chosen has not changed.
