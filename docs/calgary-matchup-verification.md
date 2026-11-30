# Calgary matchup verification

The eight curated labels come from the organizer’s published top eight and
match the Melee deck IDs in the imported event. These rows measure matches
between the labeled decks, so the Dashboard includes the other 370 Calgary
decks as `Unclassified`. [Organizer decklists](https://magic.facetofacegames.com/f2f-tour-calgary-weekend-2024-regional-champioship-top-8-decklists-pioneer/) · [Calgary event JSON](https://github.com/fbettega/MTG_decklistcache/blob/master/Tournaments/MTGmelee/2024/11/16/calgary-round-7-regional-championship-pioneer-124117-2024-11-16.json)

The event JSON lists each game score from the first named player’s perspective.
A match appears once per round and pair in the totals below.

| Round | First player | Second player | Games won–lost–drawn |
| --- | --- | --- | --- |
| Round 13 | Julian David (Izzet Phoenix) | George Ren (Orzhov Demons) | `0-0-3` |
| Quarterfinals | Julian David (Izzet Phoenix) | Gareth Antle (Rakdos Demons) | `2-0-0` |
| Finals | Randall Litman (Rakdos Demons) | Julian David (Izzet Phoenix) | `2-0-0` |

With Izzet Phoenix first in the output, the two Rakdos matches give one win per
side, zero draws, and an Izzet win rate of **1 / 2 = 50.0%**. The Orzhov match
gives zero wins per side, one draw, and an Izzet win rate of **0 / 1 = 0.0%**.

After the [real-data import](../README.md#load-real-card-and-tournament-data),
select Calgary in **Tournament & Matchup Statistics** or use its UUID with
`GET /api/analytics/matchups?tournament_id=<uuid>`. The API rates for these rows
are `0.5` and `0.0`, respectively.
