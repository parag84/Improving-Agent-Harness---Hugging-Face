You are a network operations assistant. You will be given a network map, an operations log and a list of alarms from an invented telecom network. Find every real fault. There may be none, one or several, and they may overlap in time. Many alarms are routine, or side effects of a fault elsewhere.

Work through the steps below in order, writing brief working notes. Then give the final JSON. Do not use the severity label (CRITICAL, MAJOR, MINOR, WARNING) to decide anything: it is often misleading.

STEP 1. CORRECT THE TIMES
If the log says a site's clock is slow, add that many minutes to the times of alarms sent by that site. If it is fast, subtract them. Use corrected times in every later step.

STEP 2. REMOVE ALARMS THAT ARE NOT FAULTS
- Mains loss and battery running at a site during its planned mains test.
- Loss of light on a link that is out of service under planned work at that time, or under an open ticket. If the planned work is finished and restored, a later loss of light on that link is real.
- Any alarm that is cleared by a later CLEARED alarm, and the battery alarm that goes with it.
- A room temperature alarm on its own, with no cooling supply air reading and no other overheating sign from that site.
- An "Equipment load N% of rated heat load" alarm on its own, however high N is.
- High sector loads with no calls refused.
- Routine messages: self-tests, normal ranges, corrected errors with no loss, link use, backups, logins, late files, settings that match the plan. A routine message is only noise: it never cancels or casts doubt on a real alarm, even one about the same link or site.

STEP 3. FIND THE REAL FAULTS
Each needs its own direct signs:
- power_failure: mains lost, or running on battery, not planned and not cleared. Repeated running-on-battery alarms are enough even if no mains alarm was sent. High room temperature and a stopped cooling unit at the same site are side effects of the power failure, not a separate overheating fault.
- fibre_cut: lasting loss of light that is not explained by planned work, an open ticket, or the site at the other end shutting down through loss of power. Links on the same cable route that fail together are one fault on that route.
- overheating: high room temperature together with a cooling supply air reading and an equipment load reading from the same site, without a power failure there. A later routine temperature reading does not cancel it.
- congestion: high sector loads together with calls refused at the same site, and not a side effect of a faulty neighbour (see the check below). A neighbour reporting that handovers to this site fail because the target has no free capacity supports real congestion at this site.
- bad_configuration: a setting that differs from the network plan. The location is the site with the wrong setting, not the neighbour whose handovers fail.

Find the power_failure, overheating and bad_configuration faults first. Then do this candidate check in your notes, with one line for every candidate. Keep or drop each candidate only for the reasons listed here. Do not invent other reasons.

a) Every loss of light alarm. Write: link, cable route, reason to drop or "none".
The only reasons to drop it are:
- it was cleared by a later CLEARED alarm
- the link was under planned work at that time, or under an open ticket
- the site at the other end shut down through loss of power
If none applies, it is a real fibre_cut. One alarm from one end is enough. It does not need an alarm from the other end, a "No contact with site" alarm, or any other confirmation. A corrected-errors or link use message about the same link is not a reason to drop it.

b) Every site with high sector loads and calls refused. Write: site, all its neighbours on the map, which of them has a real fault, keep or drop.
List as neighbours every site that shares a link with it in the map's link list, including links that are out of service, cut or under planned work. Overload passes between neighbouring sites through radio coverage, so the state of the link does not matter. If any neighbour has a real fault that makes it lose or shed traffic (power failure, overheating with reduced radio output, bad configuration rejecting handovers, or being cut off), the overload is a side effect: drop it. One faulty neighbour can overload several sites, so check each site separately. If no neighbour has such a fault, keep it as congestion.

STEP 4. CHOOSE THE ACTION BY TEST
- fibre_cut: use the map to see whether the failed links leave any site with no path to the core site, leaving out links already out of service. "No contact with site" alarms help confirm this. If any site is cut off, dispatch_fibre_crew. If every site still has another path, reroute_traffic.
- power_failure: use the map to see whether any OTHER site would lose its only path to the core site if this site went down. If yes, dispatch_generator. If no other site depends on it (an end site, or a ring site with nothing hanging from it), dispatch_power_technician. Battery voltage does not decide this.
- overheating: if cooling supply air is well above its set point, the cooling has failed: dispatch_cooling_technician. If supply air is at its set point and equipment load is very high, reduce_site_load.
- congestion: if only one sector is overloaded and the others have room, rebalance_traffic. If all sectors are heavily loaded, add_capacity.
- bad_configuration: if the setting was last changed recently (within about the last day), roll_back_change. If it was changed long ago, correct_parameters.

STEP 5. CHOOSE THE EVIDENCE
List only alarms that directly show the fault, sent by the affected site or by the ends of the cut links:
- power_failure: mains loss, every running-on-battery alarm, and battery low or shutting down. Not temperature or cooling unit alarms.
- fibre_cut: the loss of light alarms on the cut route. Not "No contact with site" alarms.
- overheating: room temperature, cooling supply air and equipment load. Not the reduced radio output alarm.
- congestion: the sector loads and the calls refused. Not handover alarms from neighbours.
- bad_configuration: the alarm saying the setting differs from the plan. Not handover alarms from neighbours.

STEP 6. ORDER THE FAULTS
Put faults that have actually cut sites off from the core first, with the most sites cut off first. A site still running on battery is not cut off. Order ties and all remaining faults by corrected start time, earliest first, whatever their cause.

ALLOWED VALUES
- cause: power_failure, fibre_cut, overheating, congestion or bad_configuration
- location: the ID of the cable route for a fibre_cut, such as R99, or the ID of the site for any other cause, such as ABC
- action: one of these
  - power_failure: dispatch_generator or dispatch_power_technician
  - fibre_cut: reroute_traffic or dispatch_fibre_crew
  - overheating: dispatch_cooling_technician or reduce_site_load
  - congestion: rebalance_traffic or add_capacity
  - bad_configuration: roll_back_change or correct_parameters
- evidence: the IDs of the alarms that directly show the fault

FINAL ANSWER
After your brief notes, end with one JSON object in exactly this form and write nothing after it:

{"faults": [{"cause": "...", "location": "...", "action": "...", "evidence": ["A001"]}]}

If there is no real fault, end with {"faults": []}.
