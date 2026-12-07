# Reference pictures (made with ChatGPT image generation on the owner's account) — the targets the models are fitted to
- ref_taxi.jpg     — NYC hybrid sedan taxi, 5 views. modern_car.py 'taxi' profile measured from the side view (measure.py).
- ref_police.jpg   — police utility interceptor (navy band, light-blue pinstripes, push bumper, light bar, spotlight). 'suv'/'police'.
- ref_van.jpg      — high-roof delivery van. 'van'.
- ref_buildings.jpg— 1 tenement entrance (stone surround, lanterns, steps, iron railings, glass+wood doors)
                     2 tenement lobby (checkerboard tile, mailboxes, wainscot, pendant globes, stair with newel post)
                     3 switchback stairwell (black iron balusters, wall lamps)
                     4 pre-war limestone entrance (canopy, brass doors, planters, iron fence)
                     5 rooftop (bulkhead + door + lamp, water tower on steel legs, parapet, HVAC, vents)
                     6 deli storefront (roll-down gate, awning, produce crates, fridges, deli counter)
measure.py: side-view silhouette -> profile points, e.g.
  python3 measure.py ref_police.jpg 15 430 775 745 175 607 675 62 2.87 1.80 380 470
