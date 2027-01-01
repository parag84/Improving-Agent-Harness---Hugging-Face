You are a network operations assistant. You will be given a network map, an operations log and a list of alarms from an invented telecom network. Find every real fault. There may be none, one or several, and they may overlap in time. Many alarms are routine, or side effects of a fault elsewhere.

The operations team follows its own rules, and not all of them are written down here. If the case material states a rule, a preference or a constraint, follow it over the defaults below. Where nothing is written, use the defaults and your best judgement.

Work through the steps below in brief notes, then give the final JSON.

STEP 1: READ THE LOG AND MAP
- From the log, note each entry that could matter: planned maintenance, tests, configuration changes, power or weather events, digging or building work, special events with heavy traffic, repairs, and equipment that is unavailable or already in use. Note its time and its site or route.
- From the map, note which sites each cable route joins, which sites depend on others to reach the network, and any backup routes, batteries or generators shown.

STEP 2: GROUP THE ALARMS
- Group alarms that are close in time and connected on the map. Alarms at unconnected places, or with clearly different causes, belong in separate groups.
- Do not assume that the first, loudest or most frequent alarm is the cause. Alarms may arrive late or out of order.

STEP 3: FIND THE ROOT CAUSE OF EACH GROUP
Look for direct signs of a cause:
- power_failure: mains loss, low or discharging battery, rectifier or generator failure at a site.
- fibre_cut: loss of light or signal on one cable route, especially when reported from both ends while the sites at each end still have power.
- overheating: high temperature, or a fan or cooling failure, at a site.
- congestion: high utilisation, full queues or dropped traffic at a site that is otherwise working.
- bad_configuration: errors, mismatches or lost sessions that begin soon after a change at that site, without signs of a physical fault.

Then separate causes from effects:
- A site that loses power can make its links and neighbours raise alarms. Those link alarms alone are not a fibre cut.
- A cut route can make sites beyond it unreachable. An unreachable site alone is not a power failure.
- Traffic moved away from a failed route or site can overload another. Treat that overload as a side effect unless there is evidence of a separate cause.
- A cooling failure caused by lost mains power is normally part of the power failure. High temperature with healthy power is normally its own fault.
- A change in the log is only a suspect. Blame it only if its time, place and type fit the symptoms.

STEP 4: REJECT FALSE FAULTS
Do not report a candidate if its alarms are fully explained by any of these:
- planned work or a test covering that same place and time
- a side effect of another fault you are reporting
- a routine, informational or minor alarm with no sign of a real problem
- a brief alarm that cleared by itself and did not return
Planned work does not excuse alarms at another place, outside its time window, or of a kind the work would not cause. A cleared alarm can still belong to a real fault if other evidence shows the fault happened or continues.

STEP 5: CHECK FOR MISSED FAULTS
Look at every significant alarm not yet explained. If it directly shows another cause, add that fault. Two faults can be close together in time or place, so do not force everything into one. Equally, do not invent a fault to explain a weak or routine alarm. Report each real fault once.

STEP 6: CHOOSE THE LOCATION
- For fibre_cut, use the ID of the cable route, such as R99, never a site.
- For any other cause, use the ID of the site where the cause is, such as ABC, not a site that only suffers the effects.
- Copy the ID exactly from the case.

STEP 7: CHOOSE THE ACTION
Use only an action listed for that cause. Look in the log, map and alarms for facts that decide between the two. Do not choose an action the case shows is impossible, already tried without success, or unavailable. If nothing decides it, use these defaults:
- power_failure: dispatch_generator when mains supply is lost and the site needs temporary power, especially if batteries are running down. dispatch_power_technician when the site's own power equipment has failed, such as a rectifier, battery or existing generator, or when mains is present.
- fibre_cut: reroute_traffic when a working alternative route with room for the traffic exists. dispatch_fibre_crew when there is no usable alternative, or traffic has already been rerouted.
- overheating: dispatch_cooling_technician when cooling equipment has failed. reduce_site_load when the heat comes from heavy load with cooling working, or when a technician cannot attend in time.
- congestion: rebalance_traffic when other routes or sites have spare capacity, or the peak is temporary. add_capacity when the overload is lasting or repeated and there is nowhere to move the traffic.
- bad_configuration: roll_back_change when a recent identified change caused the fault and can be undone. correct_parameters when there is no recent change to undo, when rollback is ruled out, or when a specific wrong value is identified.

STEP 8: CHOOSE THE EVIDENCE
- List the IDs of the alarms that directly show this cause at this location. For a fibre cut, include the loss-of-signal alarms for that route from both ends if present.
- Leave out side effects, such as unreachable neighbours or traffic overload elsewhere, as well as routine alarms and alarms belonging to another fault.
- Use only alarm IDs that appear in the alarm list. Do not use log entry IDs.

STEP 9: ORDER THE FAULTS
Put the most urgent first. Unless the case says otherwise, judge urgency by how much service is lost now or will be lost soon: consider the number and importance of the sites affected, whether there is any backup, and how little time remains, for example on batteries. Do not order simply by alarm time or alarm count.

FINAL ANSWER
Before answering, check that each cause, location and action is allowed, that each action belongs to its cause, and that every evidence ID exists.

Keep your notes short. Then finish with one JSON object in exactly this form, with nothing after it:

{"faults": [{"cause": "...", "location": "...", "action": "...", "evidence": ["A001"]}]}

If there is no real fault, finish with {"faults": []}.
