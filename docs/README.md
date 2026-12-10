# Dokumentacioni i projektit

Ky projekt analizon të dhëna të publikuara të prokurimit në Kosovë dhe
paraqet sinjale për shqyrtim. Paneli përdor një version të ruajtur të të
dhënave; rezultatet statistikore nuk janë prova shkeljesh.

## Ku të filloni

**Për një vizitor të ri:** [README kryesor](../README.md) → [Udhëzuesi i përdorimit](user_guide.md) → [Përdorimi i përgjegjshëm](responsible_use.md).

| Nëse dëshironi të… | Lexoni |
|---|---|
| Kuptoni projektin, ta instaloni ose ta nisni (fillimi i rekomanduar) | [README kryesor](../README.md) |
| Përdorni panelin dhe kuptoni grafikët | [Udhëzuesi i përdorimit](user_guide.md) |
| Kuptoni si duhen përdorur rezultatet | [Përdorimi i përgjegjshëm](responsible_use.md) |
| Shqyrtoni metodën dhe pretendimet e punimit | [Metodologjia](methodology.md) (në anglisht) |
| Kuptoni llogaritjen dhe shpjegimin e pikëve | [Shpjegimi i pikëve](explainability.md) (në anglisht) |
| Kuptoni organizimin e të dhënave dhe përbërësve | [Arkitektura](architecture.md) (në anglisht) |
| Rindërtoni analizën ose zgjidhni probleme gjatë ekzekutimit | [Udhëzuesi i ekzekutimit dhe mirëmbajtjes](operations.md) (në anglisht) |
| Verifikoni tenderë duke lexuar dokumentet burimore | [Protokolli i shqyrtimit manual](manual_audit_protocol.md) (në anglisht) |
| Shihni përmbledhjen numerike të versionit të të dhënave | [Gjetjet e gjeneruara](findings.md) (në anglisht) |
| Shihni vlerësimin e projektit dhe kontrollet e kryera | [Rishikimi i projektit — shtator 2026](project_review_2026_09.md) (në anglisht) |
| Shihni skriptet e mirëmbajtjes dhe komandat e tyre | [Skriptet](../scripts/README.md) (në anglisht) |
| Kuptoni çfarë përmbajnë dosjet e të dhënave | [Të dhënat](../data/README.md) (në anglisht) |
| Shihni pamjet e panelit | [Pamjet](screenshots/README.md) |
| Shihni ndryshimet e projektit sipas datës | [Ndryshimet](../CHANGELOG.md) (kryesisht në anglisht) |
| Krahasoni renditjet për shqyrtimin e tenderëve | [Eksperimenti mbi renditjet për shqyrtim](review-ranking-experiment.md) |
| Përdorni shtresën e shqyrtimit në një platformë tjetër (dokument teknik) | [Baza e platformës për shqyrtimin e prokurimit](procurement-review-foundation.md) |

Udhëzuesi i përdorimit është për lexuesin pa njohuri teknike. Dokumentet e
shënuara «(në anglisht)» janë të shkruara vetëm në anglisht; ato përmbajnë
edhe emrat origjinalë të fushave dhe komandat për riprodhimin e analizës.

## Çfarë përmban secili grup dokumentesh?

**Përdorimi dhe interpretimi.** [Udhëzuesi i përdorimit](user_guide.md)
përshkruan njëmbëdhjetë faqet e panelit, filtrat, shkarkimin dhe kuptimin e treguesve.
[Përdorimi i përgjegjshëm](responsible_use.md) shpjegon kufijtë e interpretimit
kur rezultatet lidhen me institucione ose operatorë ekonomikë konkretë.

**Metoda dhe zbatimi.** [Metodologjia](methodology.md) dokumenton burimin,
transformimet, rregullat, modelet, shpjegimin e pikëve dhe kufizimet.
[Shpjegimi i pikëve](explainability.md) jep formulën e kombinimit, një shembull
të verifikuar dhe dallimin mes shpjegimit të pikëve të kombinuara dhe SHAP-it.
[Arkitektura](architecture.md) shpjegon shtresat e të dhënave dhe lidhjen mes
tyre. [Udhëzuesi i ekzekutimit dhe mirëmbajtjes](operations.md) mbulon
rindërtimin, kontrollet e publikimeve, problemet e zakonshme dhe rikthimin e të
dhënave.

**Rezultatet dhe vlerësimi.** [Gjetjet e gjeneruara](findings.md) krijohen nga
skedarët e analizës; koha e gjenerimit dhe gjurmët e skedarëve hyrës shënohen në
krye të dokumentit.
Mos i ndryshoni shifrat me dorë. Komanda për rigjenerim, pas përgatitjes dhe
verifikimit të rezultateve, është:

```bash
.venv/bin/python -m thesis report findings
```

[Krahasimi i renditjeve](review-ranking-experiment.md) dokumenton vlerësimin
me burim të jashtëm: modelin e ankesave, protokollin e ngrirë, konfirmimin në
2025 dhe provat që nuk dhanë përmirësim. [Shpjegimi i pikëve](explainability.md)
përshkruan edhe kontributet e veçorive të këtij modeli. Gjetjet e gjeneruara
përshkruajnë vetëm rregullat dhe pikët e kombinuara; pohimet e tyre se mungon
vlerësimi i jashtëm vlejnë për ato shtresa.

[Rishikimi i projektit](project_review_2026_09.md) është një vlerësim me datë:
ndan kontrollet e kryera nga punët që nuk janë kryer. Nuk është raport që
përditësohet vetvetiu. [Protokolli i shqyrtimit manual](manual_audit_protocol.md)
përcakton si të mblidhen vlerësime njerëzore me dëshmi. Një fushë vlerësimi e
zbrazët do të thotë rast i pashqyrtuar, jo rast pa probleme.

## Vendimet arkitekturore (ADR)

Këto dokumente ruajnë arsyetimin, alternativat dhe pasojat e zgjedhjeve teknike.

| Dokumenti | Vendimi |
|---|---|
| [ADR-0001](adr/0001-medallion-architecture.md) | Ndarja e të dhënave në shtresat bronze, silver dhe gold |
| [ADR-0002](adr/0002-multi-model-anomaly-ensemble.md) | Kombinimi i modeleve me shtresën e rregullave |
| [ADR-0003](adr/0003-parquet-storage.md) | Përdorimi i formatit Parquet për ruajtje |
| [ADR-0004](adr/0004-streamlit-as-frontend.md) | Përdorimi i Streamlit për panelin |
| [ADR-0005](adr/0005-cautious-anomaly-framing.md) | Paraqitja e anomalive si sinjale, jo si prova mashtrimi |
| [ADR-0006](adr/0006-airflow-as-prod-orchestrator.md) | Orkestrimi ditor me Airflow |

Profili lokal Airflow demonstron ekzekutimin e planifikuar dhe menaxhimin
e hapave të përpunimit. [Nisja dhe verifikimi](operations.md#airflow-and-docker)
