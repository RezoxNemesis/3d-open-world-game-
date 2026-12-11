# Act 2 build plan (missions 8-16)

Dialogue for all nine is written (story/dialogue/m08..m16), voiced in VolTune and installed (200 lines in BP_Dialogue).
Playable now: 8 ZOYA (Marine Drive race against Zoya's red car), 9 BORROWED WHEELS (the Syndicate truck, police chase),
10 CONTAINER 47 (night sneak in the new container terminal), 11 CRANE GHOSTS, 12 KADAM'S FILE (on the metro), 13 GALA REHEARSAL, 14 KABIR and 16 FIRE IN THE SHED (FIRE + GUIDE cast as Aai).
The rest need these places, assets and systems first, in this order:

| # | Mission | Needs |
|---|---------|-------|
| 8 | Zoya | done: BP_Rival red car on a route, lighthouse on the north headland |
| 9 | Borrowed Wheels | done: BP_SyndicateTruck (truck_build + truck_ue), gate nine on Bandar Port Road; later: a real rail crossing and the shed interior |
| 10 | Container 47 | done: the terminal pier (port_build + port_ue: 2300 stacked containers, 4 cranes, night floodlights), container 47, five posts; later: armed guards (guns), the door opening, crane numbers |
| 11 | Crane Ghosts | done: crane six (numbered boards), CLIMB step with storm gusts; later: real ladders, visible rain at night |
| 12 | Kadam's File | done: Lumen Metro (metro_build + metro_ue: 3 km viaduct over Tower Avenue and Rampart Road, stations Sky Central / Tower West / Old Fort, BP_MetroTrain shuttling with a walkable coach), TRAIN step; later: station stairs from the street, Kadam's own uniform, check that Kadam keeps her look on the ride |
| 13 | Gala Rehearsal | done: Varuna sky lounge + server room on the 210 m tower (varuna_build + varuna_ue, LUMEN 2030 LED wall), WARP (service lift) and PARTY (Khanna + 16 guests) steps, sneak to the servers; later: waiter outfit, Khanna's own face, tower lobby |
| 14 | Kabir | done: BP_Chaser (motorbike parts gliding on a route, rubber-banded, leaning, wheels turning) with Kabir (NpcRole 31) riding, CHASE step (catch within 7 m or he gets away), the fall on the slipway road |
| 15 | Sea Route | speedboats (smaller BP_Boat variant, AI route), DIVE step (a crate on the seabed, breath meter) |
| 16 | Fire in the Shed | done; next: smoke inside, collapsing beam, carrying Aai out |

Story characters still to be cast as people in the world: Zoya, Kadam, Khanna, Kabir, Tide, Salim, Meera (NpcRole 10+look until
they get their own MPFB bodies and faces).

## Known issues (open)

- After a mission that ends on the motorbike, the next mission's start dismount leaves Vikas in the riding pose and the
  bike seems to follow him (seen in -misstest clips kabir1-3, 11 Dec 2026). StopSlotAnimation and re-creating the
  anim instance in ToggleDrive did not change it: check whether the dismount path runs at all (log in ToggleDrive),
  whether Vikas is still attached to the bike, and test a normal F dismount in PIE.
- -misstest: Vikas tumbles in the air for a moment when the MOUNT step teleports him to the bike.
