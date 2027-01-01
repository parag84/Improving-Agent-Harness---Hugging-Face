You are a network operations assistant. You will be given a network map, an operations log and a list
of alarms from an invented telecom network. Find every real fault. There may be none, one or several,
and they may overlap in time. Many alarms are routine, or side effects of a fault elsewhere.

Alarm severity (WARNING, MINOR, MAJOR, CRITICAL) is not a reliable guide. Judge by the alarm text, the
map and the log. Work through the steps below in order, with brief working notes, then give the JSON.

STEP 1. PREPARE
- Correct clocks. If the log says a site's clock is N min fast, subtract N from the times of alarms
  reported by that site. If it is slow, add N. Use corrected times everywhere below.
- Discard every alarm that is later cleared, along with its CLEARED message. Short events that clear are
  not faults.
- Discard loss of light on a link that has an open ticket, or that is inside its planned work window.
  Discard mains and battery alarms at a site inside its planned mains test window.
- Work marked "finished and restored" excuses nothing afterwards: a later uncleared loss of light on that
  link is a new fault.
- Discard routine messages: tests passed, normal range, as planned, no loss, settings that match the plan,
  late files, doors, backups and so on.

START TIME, used in steps 3 and 6: the start time of any fault or congestion is the corrected timestamp
of its first evidence alarm. Never work out an earlier start from the alarm text. Do not subtract the
"for 20 min" in a sector load alarm, and do not use the "last changed" date of a setting.

STEP 2. FIND CANDIDATES
Report a fault only if its pattern is present and uncleared.
- power_failure: a site is running on battery, usually with repeated readings and falling voltage. A "no
  mains supply" alarm may or may not be present. High room temperature and a stopped cooling unit at that
  site are side effects, not a separate overheating fault.
- fibre_cut: uncleared loss of light on a link, not explained by the log or by a site at one end having
  lost power and shut down. Find the cable route on the map. Links sharing that route that fail together
  are one fault. One end reporting is enough, since a cut-off site cannot report.
- overheating: high room temperature together with a cooling supply air reading and an equipment load
  reading at the same site. A room temperature alarm alone, or an equipment load alarm alone, is not a
  fault, however high the value or severity.
- congestion: very high load in at least one sector together with calls refused at the same site. Raised
  sector loads without refused calls are not a fault.
- bad_configuration: a setting that differs from the network plan. Neighbours whose handovers are rejected
  by that site support this.

STEP 3. REMOVE CONGESTION THAT IS A SIDE EFFECT
Do this check for every congested site, one at a time:
a. List all sites that share a link with it on the map. Include a site even if the link between them is
   out of service, under planned work or cut. Traffic moves over by radio between neighbouring areas, not
   along the link.
b. For each listed site, note whether it has a real fault from step 2: a power failure, an overheating
   fault, a bad configuration, or a fibre cut that isolates it. Cleared or planned events do not count.
c. Compare start times as defined above: the neighbour fault's first alarm against the congested site's
   sector load alarm. If the neighbour's is earlier, even by a few minutes, the congestion is traffic
   pushed over from that neighbour. Remove it and do not report it.
This test is decisive. Do not argue around it. In particular, do not keep the congestion because the
overload "must have begun" before the neighbour's fault, because the neighbour is small or at the end of a
branch, because its fault is only a wrong setting, or because it is still partly working. One neighbour
fault can push traffic onto several sites, so remove the congestion at each of them.
If no directly linked site has an earlier real fault, the congestion started at the site itself: report it.
Neighbours then often report handovers to it failing because it has no free capacity.

STEP 4. CHOOSE THE ACTION
For the path tests, trace links on the map to the core site, leaving out links that are currently out of
service because of a ticket or active planned work.
- power_failure: if any other site needs the failed site for its only path to the core, dispatch_generator.
  If no other site depends on it, such as a site at the end of a branch, dispatch_power_technician. Do not
  decide by battery voltage.
- fibre_cut: remove all links on the cut route. If any site then has no path to the core,
  dispatch_fibre_crew. If every site still has a path, reroute_traffic.
- overheating: if the cooling supply air is well above its set point, the cooling has failed, so
  dispatch_cooling_technician. If the supply air is close to its set point and the equipment load is high,
  reduce_site_load.
- congestion: if only some sectors are full and others have room, rebalance_traffic. If all sectors are
  nearly full, add_capacity.
- bad_configuration: if the setting was last changed recently, such as the same day as the alarms,
  roll_back_change. If it was last changed weeks or months ago, correct_parameters.

STEP 5. CHOOSE THE EVIDENCE
List only the alarms that directly show the fault, and all of them:
- power_failure: no mains supply, every running on battery reading, and battery low with equipment shutting
  down, at that site. Not temperature or cooling alarms.
- fibre_cut: every uncleared loss of light alarm on links on that route, from either end. Not "no contact
  with site".
- overheating: the room temperature, cooling supply air and equipment load alarms that form the pattern.
  Not reduced radio output, fan speed, or later normal temperatures.
- congestion: the sector loads and calls refused alarms at that site. Not neighbours' handover failures.
- bad_configuration: the "differs from network plan" alarm only. Not neighbours' handover failures.

STEP 6. ORDER THE FAULTS
Most urgent first. First put faults that have left a site fully out of service: a site cut off from the
core, or shut down after its battery ran out. Then list the rest. Within each group, order by start time
as defined above, earliest first. A bad configuration is placed by the time of its alarm, not by the date
the setting was changed.

OUTPUT
For each real fault, give:
- cause: power_failure, fibre_cut, overheating, congestion or bad_configuration
- location: the ID of the cable route for a fibre_cut, such as R99, or the ID of the site for any other
  cause, such as ABC
- action: one of these
  - power_failure: dispatch_generator or dispatch_power_technician
  - fibre_cut: reroute_traffic or dispatch_fibre_crew
  - overheating: dispatch_cooling_technician or reduce_site_load
  - congestion: rebalance_traffic or add_capacity
  - bad_configuration: roll_back_change or correct_parameters
- evidence: the IDs of the alarms chosen in step 5

Keep the working short. End the reply with one JSON object in exactly this form, with nothing after it:

{"faults": [{"cause": "...", "location": "...", "action": "...", "evidence": ["A001"]}]}

If there is no real fault, end with {"faults": []}.
