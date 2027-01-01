# Every number and rule that is palimpsest's own

Fire, native ranges, seed from outside, boxes opened from a history, and how weald's box preset is asked for. Made by `palimpsest provenance` from `src/palimpsest/provenance/records.yaml` and the code; a test holds it to both. How trees grow and die, how water moves and how deer live is in the same tables of weald, wold and wights.

**Published**: as the source has it. **Adapted**: changed from the source. **Assumed**: nobody has given it, or no source was written down. None was moved to suit a record. Sources by key are in [sources.tsv](sources.tsv).

|  | measured | published | adapted | assumed | all |
|---|---|---|---|---|---|
| rules | 0 | 3 | 7 | 7 | 17 |
| tables | 2 | 8 | 4 | 21 | 35 |

## Rules

| Rule | As | Kind | From | Note | Numbers inside | Where |
|---|---|---|---|---|---|---|
| drying of fine fuel | `m = E + (150 - E) 10^(-k d), E and k from warmth, damp of the air and wind; d dry days alike` | adapted, read there | vanwagner1987 | the Canadian daily rule (eqs. 4, 6, 8a, 9), run over a dry spell of equal days instead of day by day; made for litter under pine, used for heather and leaves too | 0.942 E; 0.679 E; 11 E; 0.18 E; 21.1 E; 0.115 E; 0.424 k; 1.7 k; 0.0694 k; 8 k; 0.581 k; 0.0365 k; 3.6 m/s to km/h | `models.fire.moisture`, `models.fire.Weather.moisture` |
| damp of the air | `RH = e(night low) / e(day high)` | assumed |  | Tetens' curve; that the dew point is the night's low is assumed, and fails by the sea and in long droughts | 17.27 Tetens; 237.3 Tetens | `models.fire.humidity` |
| chance that a start takes | `max(0, 1 - m / 30)` | published, read there | thonicke2010 | SPITFIRE's fire danger index, from one kind of fuel |  | `models.fire.takes` |
| how long a fire burns | `241 / (1 + 240 exp(-11.06 danger)) minutes, times a chance of mean 1` | adapted, read there | thonicke2010 | SPITFIRE's eq. 14 is the time of every fire; here it is the mean of an exponential draw. No fire lasts into a second day | 241 minutes; 240 rise; 11.06 rise | `models.fire.minutes` |
| spread under trees | `R = a (1 - exp(-b ISI))^c, ISI = 0.208 f(m) f(wind)` | published, read there | vanwagner1987, fbp1992, wotton2009 | FBP eqs. 26, 45, 52 to 55 and 75 to 77, tables 6 and 7; cases 3 and 8 of GLC-X-10 come out to 0.01 m/min; crowns that burn (eqs. 56 to 58) are left out, so the worst fires in pine are about half as hot as published; Canadian pine and aspen stand for Scots pine and all British broadleaves, untried here | 0.208 ISI; 91.9 f(m); 0.1386 f(m); 5.31 f(m); 49300000.0 f(m); 0.05039 f(wind); 40 km/h where the wind's curve bends; 12 f(wind); 0.0818 f(wind); 28 f(wind) | `models.fire._dry`, `models.fire._wind`, `models.fire._canadian` |
| spread in the open | `R = -0.147 + 0.0011 h^2 v, never under 0.5 m/min` | published, read there | davies2006 | fifteen managed burns in the Cairngorms in spring and autumn; grass, bracken, bog and crops burn as if heather | 0.147 m/min; 0.0011 per cm2 of height; 3.6 km/h to m/s | `models.fire._heather` |
| shape, slope and heat | `an ellipse of length over breadth from the wind, slope told as the wind that would drive it as fast; heat = 300 x fuel x speed` | adapted, read there | fbp1992, wotton2009 | FBP eqs. 39 to 50, 69 and 79 to 83, with the steepest slope, the least logarithm and the length over breadth in the open as GLC-X-10 has them (eqs. 39a to 41b, errata to eq. 80). Speeds, the slope's wind and length over breadth are mixed by the share of each fuel in a cell, where the reports keep each fuel apart; the slope's pull in heather is ours; the steepness is wold's of the hillsides inside a cell, all taken to face up the slope between cells, which is the most they can do | 3.533 slope; 1.2 slope; 0.7 steepest slope told apart; 0.05039 f(wind); 0.01 least argument of a logarithm; 8.729 length over breadth; 0.03 length over breadth; 2.155 length over breadth; 1.1 length over breadth in the open; 0.464 length over breadth in the open; 0.0011 heather; 3.6 m/s to km/h; 90 degrees; 180 degrees | `models.fire.ellipses`, `models.fire.Ellipse.rate`, `models.fire.Ellipse.at` |
| the front from cell to cell | `each place is reached by the quickest way there; a cell passes fire on at the pace drawn patches would, and not at all below 50 kW/m` | adapted, read there | thonicke2010 | least arrival time over an ellipse in every direction, held to the exact ellipse by tests; that what can burn lies in patches by chance, 25 m wide, is assumed. A fire inside one cell takes one strength, 0.9 to 2 times the mean over what it burned | 300 kW/m for kg/m2 and m/min, 18 MJ/kg | `models.fire.spread`, `models.fire._front`, `models.fire._from`, `models.fire.through` |
| what can burn | `(1 - wet) x min(1, years since fire / 10), averaged over the parts that burned in different years; also the chance that a start there finds something to burn` | assumed |  | wet is the share of the growing season roots stood in water that year, by wold's engine; without it one number a habitat. Crowns decide the fuel, needles first; no litter, grass or shrub is followed |  | `models.fire.Fire._burnable`, `models.fire.Fire._share`, `models.fire.Fire._mix`, `models.fire.Fire._slope`, `models.fire.Fire._fuel`, `models.fire.Fire._older`, `models.fire.Fire.see`, `models.fire.Fire.burn` |
| starts and their weather | `a Poisson number a year, evenly over land and days; dry days since rain from the month's rain; wind by Rayleigh's curve from any side` | assumed |  | warmth and rain are the recorded year's; the day is drawn. People light more fires in spring, on dry days and near roads, and this does not | 61774 name of a stream of chance; 60 longest dry spell in days; 360 degrees | `models.fire.Fire.run`, `models.fire.Fire.draw` |
| how native, by place | `a species' share is that of the regions it is native in, falling evenly over 25 km each side of an edge` | assumed, read there | plantatlas2020 | which regions is the Atlas's; where they end was drawn by hand |  | `models.native._inside`, `models.native.regions`, `models.native.share` |
| the usual seed from outside | `0.02 seeds per m2 a year of every species native there, alike` | assumed |  | a floor that lets a species come back, not a measurement; that all species send alike is the weakest part | 6 places of rounding | `models.drift.usual`, `models.drift.arriving` |
| seed from a wood beyond the edge | `1/2 (1 - d / sqrt(u^2 + d^2)), averaged over each cell` | adapted, read there | weald | weald's own dispersal curve added up over a half plane, so the seed is the one its trees send |  | `models.drift.beyond` |
| seed from larger cells around | `the same curve added up over each cell of the rim, by its corners` | adapted, read there | weald | exact but for the mean over a cell, taken at four points; what lies beyond the rim is left out, under 1 part in 500 at 3 km |  | `models.drift.ring`, `models.drift._corner` |
| a box opened from a history | `crowns of a coarse cell go to ground by area x growth there; after 150 years of growth each species is scaled to what is filed` | assumed |  | sizes and places inside a cell are the model's own, not the history's; tools/zoom_hold.py tries whether the box then holds |  | `models.zoom.share_out`, `models.zoom.back_to`, `models.zoom.begin` |
| how exposed a cell is, for weald's box preset | `DAMS = 16 + (height - 400) / 100; growth left = weald's worrell_share(height, topex 30, aspect), zone 16` | adapted, read there | weald | as weald's own box runs work it out (experiments/lake_district_sun.py); slope and zone are for northern hills, used in the lowlands too | 16.0 DAMS and zone; 400.0 m; 30.0 topex | `models.boxes.exposed` |
| trees set down by the patch | `stems of the ground / ground a patch speaks for, to whole trees by chance` | assumed |  | right on average; the numbers are a seed for the draw | 20270101 seed | `models.boxes.Singles._patch` |

## Numbers and tables

| Name | What | Value | Kind | From |
|---|---|---|---|---|
| `models.fire.C3` | pine: a, b, c of the speed (FBP table 6, C-3) | (110.0, 0.0444, 3.0) | published, read there | fbp1992 |
| `models.fire.D1` | bare broadleaves: a, b, c of the speed (FBP table 6, D-1) | (30.0, 0.0232, 1.6) | published, read there | fbp1992 |
| `models.fire.LEAFY` | speed in broadleaves in leaf beside bare ones: assumed by the report itself for the broadleaf part of a mixed wood (FBP eq. 28), here for all broadleaves | 0.2 | assumed, read there | fbp1992 |
| `models.fire.BUILDUP` | index of how far down fuel is dry, the same in every fire | 30.0 | assumed |  |
| `models.fire.DEEP` | speed at that index beside the usual: pine 0.78, bare broadleaves 0.99 (FBP eq. 54, table 7) | in the code | published, read there | fbp1992 |
| `models.fire.IN_LEAF` | months in leaf | range(4, 10) | assumed |  |
| `models.fire.HEATHER_CM` | height of heather, for all open ground, cm | 30.0 | assumed |  |
| `models.fire.CREEP` | slowest fire, m/min | 0.5 | published, read there | davies2006 |
| `models.fire.FUEL_KG` | fuel burned: pine, broadleaves, heather, kg/m2; FBP eqs. 11 and 16 give 0.60 and 0.63 | [0.6 0.6 0.7] | adapted, read there | fbp1992, davies2006 |
| `models.fire.WET_AFTER_RAIN` | moisture of fine fuel after a wet day, % | 150.0 | assumed |  |
| `models.fire.EXTINCTION` | moisture above which nothing takes, % | 30.0 | adapted, read there | thonicke2010 |
| `models.fire.GREEN` | how many times less often open ground in leaf takes | 5.5 | published, read there | nikonovas2024 |
| `models.fire.RAIN_HALF` | rain at which half of days are wet, mm a day | 4.0 | assumed |  |
| `models.fire.YEAR_SPREAD` | spread of a month's rain between years, where none is recorded | 0.5 | assumed |  |
| `models.fire.HOT_SPREAD` | spread of a day's high about its month's, degrees | 3.0 | assumed |  |
| `models.fire.WIND_MEAN` | mean wind at 10 m, m/s, everywhere alike | 4.5 | assumed |  |
| `models.fire.REGROWTH` | years until fuel is back | 10 | assumed |  |
| `models.fire.PATCH_M` | width of patches that can burn or cannot, m | 25.0 | assumed |  |
| `models.fire.REACH` | rows of THROUGH: how many patches a fire would cross each way | in the code | measured |  |
| `models.fire.THROUGH` | pace of a fire by the share of ground that can burn: from fires sent over drawn patches, tools/joined.py | in the code | measured |  |
| `models.fire.LEAST_KW` | heat below which a fire goes out, kW/m | 50.0 | published, read there | thonicke2010 |
| `models.native.SOFT_M` | half the width of a region's edge, m | 25000.0 | assumed |  |
| `models.native.REGIONS` | corners of nine regions, km | in the code | assumed |  |
| `models.native.LIMITS` | species not native everywhere: beech, lime, pine, yew | in the code | published, as another gives it | plantatlas2020, caledonianinventory, glasgownat1998, thomas2003yew |
| `models.native.EVERYWHERE` | species native throughout | in the code | published, read there | plantatlas2020 |
| `models.drift.USUAL` | seeds per m2 a year of every species | 0.02 | assumed |  |
| `models.zoom.INTERVAL` | years between wipings that the first ages come from; weald's own reset | 300.0 | adapted, read there | weald |
| `models.zoom.SETTLE` | years an opened box grows by itself before it is scaled | 150 | assumed |  |
| `models.zoom.LEAST` | share of full growth under which a species is given no ground | 0.1 | assumed |  |
| `models.zoom.MOST` | most a species' stems are scaled up at once | 8.0 | assumed |  |
| `models.zoom.RIM` | coarse cells around a box that send seed | 3 | assumed |  |
| `models.zoom.ANY` | m; cells a box is read in where it does not follow the squares of its history | 1000 | assumed |  |
| `models.boxes.ENDS` | the ends weald's box preset makes a run name: its main case for young trees, and the two its own box runs name | in the code | adapted, read there | weald |
| `models.boxes.FROM_OUTSIDE` | share of a ripe wood's seed that comes in everywhere, as in weald's box runs | 0.05 | assumed, read there | weald |
| `models.boxes.MOST_CELLS` | cells, so that the trees fit in memory | 2500 | assumed |  |
