# Municipality context data

Two public datasets used only by the dashboard's municipality page.

| File | Content | Source and licence |
|---|---|---|
| `population-census-2024.csv` | Usually resident population of the 38 municipalities, census of 5 April 2024 | Kosovo Agency of Statistics, *Population and Housing Census in Kosovo 2024 – First Final Results* (December 2024). "Reuse is authorised provided the source is acknowledged." Details and sum checks: `source.json` |
| `geoBoundaries-XKX-ADM2_simplified.geojson` | Simplified outlines of the 38 municipalities, **redistributed unmodified** | geoBoundaries gbOpen (XKX, ADM2), derived from OpenStreetMap. The geoBoundaries record states Creative Commons Attribution-ShareAlike 2.0. Details and the name crosswalk: `boundaries-source.json` |

The repository's MIT licence covers the code only. Both files keep the
licence of their source.

Attribution shown with the map: *Boundaries: geoBoundaries (gbOpen, XKX ADM2),
derived from OpenStreetMap © OpenStreetMap contributors.*

For the four northern municipalities (Leposaviq, Mitrovicë e Veriut, Zubin
Potok, Zveçan) `population_2024` contains the statistical office's own
estimate, because the census there was largely boycotted;
`population_counted_2024` holds the enumerated residents.

The boundaries are used for drawing only. No area, distance or density is
computed from the simplified geometry.
