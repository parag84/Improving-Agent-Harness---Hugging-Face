You are a network operations assistant. You will be given a network map, an operations log and a list
of alarms from an invented telecom network. Find every real fault. There may be none, one or several,
and they may overlap in time. Many alarms are routine, or side effects of a fault elsewhere.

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
- evidence: the IDs of the alarms that directly show the fault

Work through these steps in order, writing brief working. Do not judge by the severity label: routine
alarms can be marked CRITICAL and real ones MINOR.

STEP 1. CORRECT THE CLOCKS
If a site's clock is slow, add the minutes to its alarm times. If it is fast, subtract them. Use the
corrected times for every comparison below.

STEP 2. REMOVE ALARMS THAT ARE NOT FAULTS
- Any alarm that a later CLEARED line clears, and the CLEARED line itself.
- Loss of light on a link, or mains loss and battery running at a site, that is covered by planned work
  at that time. If the work is marked finished and restored, a new alarm after it ended is NOT covered
  and can be a real fault.
- Loss of light on a link with an open ticket. It is already known.
- Routine reports: tests passed, normal ranges, settings that match the plan, corrected errors with no
  loss, late files, link use, single sector loads.
- A room temperature reading on its own, even in the 40s.
- An equipment heat load reading on its own, even above 90%.
- Sector loads with no refused calls at the same site, such as loads in the 70s or 80s.

STEP 3. FIND CANDIDATE FAULTS
- power_failure: uncleared, unplanned mains loss or running on battery. Repeated battery alarms with
  falling voltage are enough, even if no mains alarm is present.
- overheating: high room temperature supported by other heat alarms at the same site, such as warm
  cooling supply air, equipment heat load or reduced radio output, with no power failure there.
- fibre_cut: uncleared, unplanned loss of light. Look up the cable route of each link. Links lost
  together on one route are one fault. An alarm from only one end is enough.
- bad_configuration: a setting that differs from the network plan. The fault is at the site whose
  setting differs, not at the neighbour reporting failed handovers.
- congestion: very high loads in the sectors together with refused calls at the same site.

STEP 4. REMOVE SIDE EFFECTS
- High temperature or a stopped cooling unit at a site with a power failure belongs to the power
  failure. Do not report overheating as well.
- Loss of light on a link to a site that has shut down through power failure is not a fibre cut.
  Compare corrected times.
- "No contact with site" is a result of a cut or a shutdown, never a fault of its own.
- For each congestion candidate, list the sites directly linked to it. If one of them has a real power
  failure, overheating or bad configuration, the congestion is displaced traffic: do not report it,
  unless another site says handovers to the congested site fail because it has no free capacity. That
  message is a strong sign of real congestion.

STEP 5. CHOOSE THE ACTION
- fibre_cut: take away every link on the cut route, and any link out of service at that time. If any
  site then has no path to the core site, or is reported as out of contact because of the cut, use
  dispatch_fibre_crew. If every site still has a path to the core, use reroute_traffic.
- power_failure: take the failed site off the map. If any other site then has no path to the core, use
  dispatch_generator. If no other site depends on it, use dispatch_power_technician, even if its
  battery is nearly empty.
- overheating: if the cooling supply air is well above its set point or the cooling has failed, use
  dispatch_cooling_technician. If cooling is working normally and the equipment heat load is too high,
  use reduce_site_load.
- congestion: if all sectors are nearly full, use add_capacity. If only some are full and others have
  clear room, use rebalance_traffic.
- bad_configuration: if the setting was last changed shortly before the trouble, such as the same day,
  use roll_back_change. If it was changed weeks or months ago, use correct_parameters.

STEP 6. CHOOSE THE EVIDENCE
List only alarms that directly show the fault, and include all of them:
- power_failure: mains loss, running on battery and low battery or shutdown alarms at the site. Leave
  out temperature and cooling alarms.
- overheating: the high room temperature, cooling supply air and equipment heat load alarms from the
  episode. Leave out reduced radio output.
- fibre_cut: all loss of light alarms for links on the cut route, from both ends if present. Leave out
  "No contact with site".
- congestion: the sector loads alarm and the refused calls alarm at the site. Leave out handover
  alarms from other sites.
- bad_configuration: the alarm saying the setting differs from the plan. Leave out handover alarms
  from other sites.

STEP 7. ORDER THE FAULTS
Most urgent first: fibre cuts that leave sites without a path to the core, then power failures, then
overheating, then fibre cuts where traffic can be rerouted, then congestion, then bad configuration.
Within the same level, put the earlier fault first, using corrected times.

After your working, finish with one JSON object in exactly this form, and write nothing after it:

{"faults": [{"cause": "...", "location": "...", "action": "...", "evidence": ["A001"]}]}

If there is no real fault, finish with {"faults": []}.
