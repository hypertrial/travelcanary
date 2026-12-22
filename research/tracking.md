# Did the aircraft return?

The [flight-record study](flight-records.md) found 165 Southwest late arrivals from March through October 2026 with zero minutes in each of five delay categories. These records totaled 33,806 minutes of arrival delay, or 563 hours and 26 minutes. This counts flights, without weighting by passengers. All carried code 9 and listed the departure airport as a landing airport. We used historical aircraft broadcasts (ADS-B) to check the return interpretation. This exploratory follow-up leaves the [frozen protocol](../docs/protocol.md) unchanged.

## Two flights on June 1, 2026

Both records showed a 127-minute arrival delay. We rounded the first observation after each change in airborne or ground status to the nearest local minute. These times approximate aircraft movement. Arrival delay comes from the flight record and cannot be calculated from the landing time alone.

| Flight | Took off | Returned | Took off again | Landed at destination | Aircraft |
| --- | --- | --- | --- | --- | --- |
| WN247 | Las Vegas 7:13 AM | Las Vegas 7:58 AM | Las Vegas 9:39 AM | Santa Ana 10:19 AM | Different |
| WN808 | Oakland 2:04 PM | Oakland 2:50 PM | Oakland 4:18 PM | Honolulu 6:08 PM | Same |

Times are Pacific daylight time except in Honolulu, which uses Hawaii standard time. The Honolulu landing falls on June 2 in UTC. The second Oakland departure and Honolulu landing are visible despite a long gap in tracking over the Pacific. These examples illustrate different aircraft outcomes, without establishing how passengers traveled.

## Evidence for all 165 records

| First return evidence | Flights |
| --- | ---: |
| Airborne to ground near the departure airport within the time window | 112 |
| Ground sighting only later in the stop | 5 |
| First track found but ground evidence missing | 41 |
| No matching first track | 7 |

For the first group the aircraft changed to ground status within 5 km of the origin and within 10 minutes of the reported return. Two matches used unexpected callsigns. Excluding them leaves 110. Gaps between broadcasts limit how precisely a touchdown can be placed. Missing observations leave the return unresolved.

Separately, 50 records indicated different aircraft for the two attempts, 106 indicated the same aircraft and 9 were inconclusive. The search used the reported registrations and callsigns. Agreement with those registrations is a consistency check. The observations cannot tell us why an aircraft returned or whether a reporting exemption applied. Selection on the five zeros precludes estimating how often returns occur across the airline.

## Sources and checks

We matched [BTS flight records](https://www.transtats.bts.gov/PREZIP/) to historical data from [ADSB.lol contributors](https://www.adsb.lol/docs/open-data/historical) under [ODbL 1.0](https://opendatacommons.org/licenses/odbl/1-0/) using [OurAirports coordinates](https://davidmegginson.github.io/ourairports-data/airports.csv). The [replay guide](../aviation/adsb/README.md) explains the 377 candidates, 145 releases and five unreadable archive entries. The indexed comparison reproduced the 165 saved summaries and all 660 event comparisons, including empty observations. It relies on existing indexes for coverage. No complete rescan of every release is claimed.

The [publication code](../aviation/adsb/publication.py) selects only aggregate results and the two rounded examples after replay. See the [monthly table](../publication/evidence.csv) for the comparison with other reporting airlines. The public package excludes raw traces and private replay tables.
