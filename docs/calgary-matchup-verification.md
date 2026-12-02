# Calgary matchup verification

The label file covers all 378 imported Calgary decklists across 78 archetypes.
MTGGoldfish identifies each deck by its player and lists its archetype. The
import uses the corresponding Melee deck ID. We matched 369 names exactly and
five after normalizing display names. For the four remaining aliases, the
published win, loss, and draw records identified a unique match among the
remaining players. The organizer’s published top eight confirms those eight
labels. [MTGGoldfish event results](https://www.mtggoldfish.com/tournament/calgary-round-7-regional-championship) · [MTGDecks match records](https://mtgdecks.net/Pioneer/calgary-round-7-regional-championship-f2ftour-com-tournament-176105) · [Organizer decklists](https://magic.facetofacegames.com/f2f-tour-calgary-weekend-2024-regional-champioship-top-8-decklists-pioneer/) · [Calgary event JSON](https://github.com/fbettega/MTG_decklistcache/blob/main/Tournaments/MTGmelee/2024/11/16/calgary-round-7-regional-championship-pioneer-124117-2024-11-16.json)

The source lists game scores from the first named player’s perspective. Count
each completed match with two players once per round, and group it by archetype
pair. Match draws count toward matches played. The full field gives these totals.

| Archetype A | Archetype B | Matches | A wins | B wins | Draws | A win rate |
| --- | --- | ---: | ---: | ---: | ---: | ---: |
| Izzet Phoenix | Rakdos Demons | 38 | 16 | 22 | 0 | 42.1% |
| Izzet Phoenix | Orzhov Demons | 2 | 0 | 1 | 1 | 0.0% |

The Izzet Phoenix vs. Orzhov Demons row can be checked from these two source
matches. The `0-0-3` game score counts as one drawn match.

| Round | First player | Second player | Games won–lost–drawn |
| --- | --- | --- | --- |
| Round 9 | George Ren (Orzhov Demons) | Peter Shmanka (Izzet Phoenix) | `2-1-0` |
| Round 13 | Julian David (Izzet Phoenix) | George Ren (Orzhov Demons) | `0-0-3` |

The Rakdos row is **16 / 38 = 42.1%** for Izzet Phoenix. The earlier top-eight
seed returned 50.0% over two matches.

After the [real-data import](../README.md#load-real-card-and-tournament-data),
select Calgary in **Tournament & Matchup Statistics** or use its UUID with
`GET /api/analytics/matchups?tournament_id=<uuid>`. The API rates for these rows
are `0.4211` and `0.0`, respectively.
