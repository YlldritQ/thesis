# Krahasimi i renditjeve për shqyrtimin e tenderëve

Vlerësimi i fundit mat gjetjen e tenderëve për të cilët është regjistruar
një ankesë formale në OSHP, pavarësisht rezultatit të saj. Pjesa e parë
përshkruan modelin e përditësuar me historikun e ofertuesve; pjesa e dytë
ruan modelin e mëparshëm dhe rezultatet e tij të ngrira. Studimet e
mëparshme mbi anomalitë, urdhrat korrigjues dhe vendimet gjyqësore ruhen
më poshtë me objektivin e tyre fillestar. Zbatimi përshkruhet te
[baza e platformës për shqyrtim](procurement-review-foundation.md).

## Modeli i përditësuar: më pak sinjalizime për të njëjtin mbulim

Modeli i mëparshëm gjente 94,05% të tenderëve me ankesë në 2025, por
sinjalizonte 44,46% të të gjithë tenderëve. Ky raund kërkoi një renditje
që gjen po aq raste me më pak sinjalizime, ose më shumë raste me të njëjtën
listë. Objektivi mbetet i njëjtë: ankesë e regjistruar në OSHP, pavarësisht
përfundimit. Etiketat, regjistri dhe grupet e vlerësimit janë ato të raundit
të mëparshëm; rezultatet e tij ruhen të pandryshuara më poshtë.

### Protokolli i ngrirë para trajnimit

Modeli i mëparshëm ishte përzgjedhur sipas mbulimit në 5% të renditjes.
Protokolli i ri u ngri para çdo trajnimi dhe përdor si kriter **ngarkesën
mesatare në brezin e mbulimit 80–95%**: pjesën mesatare të tenderëve që
duhet sinjalizuar që mbulimi të kalojë nga 80% në 95%. Vlera më e ulët është
më e mirë. Raportohen edhe pikat 80%, 90% dhe 95%. Lëvizja e pragut në të
njëjtën renditje nuk numërohet si përmirësim.
[Protokolli](../data/external/review_evaluation/registration_v2/protocol/protocol-v2.json)

Vlerësimi është kohor dhe i njëpasnjëshëm: për vitin *Y* modeli trajnohet
vetëm me vitet para tij. Eksplorimi përdori vitet 2022 dhe 2023, me etiketat
e 2024 e më vonë të fshehura nga programi. Viti 2024 u hap vetëm pasi u
ngrinë shtatë kandidatë përfundimtarë me radhë thjeshtësie. Fituesi u
ritrajnua me 2020–2024 dhe u vlerësua një herë në 2025 dhe 2026.

Një përjashtim është shënuar në shtojcën e protokollit: para ngrirjes,
gjatë hulumtimit paraprak, u llogaritën statistika përshkruese me etiketat
e vitit 2024 dhe matjet e reja mbi rezultatet e ngrira të modelit të
mëparshëm në 2025. Asnjëra nuk i përkiste një kandidati të ri dhe programi
i eksperimentit nuk i ngarkoi etiketat e vitit 2024 gjatë eksplorimit.

Para eksperimenteve të reja u rivlerësuan 20 konfigurimet ekzistuese sipas
kriterit të ri. Asnjëra nuk ishte dukshëm më e mirë se modeli i zgjedhur:
kombinimet me AP më të lartë ndryshonin me −0,3 deri në −0,4 pikë përqindjeje,
brenda pasigurisë së kampionit.
[Tabela](../data/external/review_evaluation/registration_v2/stage0-v1-development-under-v2.csv)

### Çfarë u shtua

Arkivi burimor përmban emrat e ofertuesve për çdo tender, kurse regjistri i
OSHP-së emrin e ankuesit. Ankesat janë të përqendruara: 124 operatorë me të
paktën dhjetë ankesa paraqesin 43% të rasteve. Emrat u lidhën me një çelës
determinist që heq formën juridike, shenjat dhe hapësirat; 91% e ankesave
përputhen me një ofertues të arkivit. Ky çelës përdoret vetëm për veçori,
asnjëherë për etiketa.

| Grupi i veçorive | Përmbajtja | Kur njihet |
|---|---|---|
| Historiku i ofertuesve (19) | Pjesëmarrjet, fitimet dhe ankesat e mëparshme të operatorëve që ofertuan; ankesat kundër të njëjtit autoritet; ofertues të rinj | Pas hapjes së ofertave |
| Tregu i ofertuesve (7) | Pjesa e tenderëve të mëparshëm të çdo ofertuesi që patën ankesë nga kushdo; ankesat në të njëjtën kategori; koha nga ankesa e fundit | Pas hapjes së ofertave |
| Tenderë të ngjashëm (8) | Njëzet tenderët më të ngjashëm të mëhershëm sipas titullit: pjesa me ankesë, vlera dhe numri i ofertuesve në krahasim me ta | Në njoftim; krahasimi i ofertuesve pas hapjes |
| Vlerësimi i titullit (1) | Regresion logjistik mbi titullin, i përshtatur me ndarje sipas autoritetit dhe titullit | Në njoftim |

Çdo ngjarje historike hyn në llogaritje vetëm nga dita kur bëhet e njohur:
ankesa nga data e paraqitjes dhe jo para fillimit të tenderit të saj;
pjesëmarrja nga afati i ofertimit; fitimi nga data e dhënies. Tenderi sheh
vetëm ngjarje para ditës së vet të fillimit, prandaj ankesat, ofertuesit
dhe dhënia e tij nuk hyjnë në historikun e vet. Dhënia e vetë tenderit nuk
përdoret si veçori.

### Kontrolli i rrjedhjes së informacionit

Dy kontrolle mekanike u kryen para ngrirjes së kandidatëve. Në të parin
fshihen të gjithë tenderët dhe ankesat pas një date; veçoritë e tenderëve
më të hershëm duhet të mbeten identike. Në të dytin fshihen ankesat e një
tenderi; veçoritë e tij nuk duhet të ndryshojnë. Kalimi i parë gjeti raste
ku afati, dhënia ose ankesa mbante datë para fillimit të tenderit përkatës
dhe hynte shumë herët në historikun e të tjerëve. Rregulli u shtrëngua dhe
kontrollet kaluan pa asnjë ndryshim në 9 692, 22 969 dhe 26 695 tenderë.
[Kontrolli](../data/external/review_evaluation/registration_v2/audit/audit-asof.json)

U gjet edhe një problem në një veçori ekzistuese. Deri rreth 24 janarit
2023 afati i regjistruar në arkiv ndjek korrigjimet e mëvonshme, kurse më
pas ruan afatin e publikuar. Tenderët e hapur me më shumë se 60 ditë të
regjistruara përbëjnë 0,6–2,8% për gjysmëvjetor në 2020–2022 dhe 0,0–0,1%
në 2023; para kufirit, 67–89% e tyre kishin ankesë, sepse zgjatja pasonte
kontestin. Kandidatët përdorin afatin e kufizuar në 45 ditë. Kufizimi nuk
e ndihmon modelin: te veçoritë e vjetra ngarkesa mbetet 33,1% kundrejt
33,3%, ndërsa AP bie nga 0,341 në 0,328.
[Shtojca e protokollit](../data/external/review_evaluation/registration_v2/protocol/amendment-1.json)

### Përzgjedhja mbi vitet 2022–2024

Në eksplorim u regjistruan 70 prova. Parametrat e modelit, peshat e
klasave, regresioni logjistik, përforcimi me histograme dhe kombinimet e
renditjeve nuk dhanë përmirësim përtej pasigurisë; peshimi i plotë i
klasave e përkeqësoi rezultatin. Gjashtë grupe të tjera veçorish (struktura
e numrit të prokurimit, lotet, kalendari, lloji i autoritetit, historiku i
autoritetit sipas datës, procedurat e përsëritura) nuk shtuan asgjë pas
grupeve të mësipërme. Përmirësimi erdhi nga informacioni i ri.

| Kandidati (mesatare e viteve 2022–2024) | Ngarkesa 80–95% | Në 80% | Në 90% | Në 95% | AP |
|---|---:|---:|---:|---:|---:|
| Modeli i mëparshëm (referenca) | 33,0% | 24,6% | 35,9% | 44,8% | 0,354 |
| Veçoritë e vjetra, afat i kufizuar | 32,9% | 24,6% | 35,7% | 44,4% | 0,345 |
| + historiku i ofertuesve | 31,4% | 23,4% | 33,6% | 43,8% | 0,375 |
| + tregu i ofertuesve | 31,0% | 22,8% | 33,3% | 43,4% | 0,371 |
| + tenderë të ngjashëm | 30,3% | 22,0% | 31,9% | 42,5% | 0,381 |
| + vlerësimi i titullit | 30,2% | 22,5% | 32,4% | 42,4% | 0,379 |
| **I njëjti, thellësi 8 dhe pesë përshtatje** | **30,0%** | 22,2% | 32,6% | 42,2% | 0,379 |
| Të gjitha grupet e provuara | 30,0% | 22,3% | 32,4% | 42,1% | 0,397 |

Sipas rregullit të ngrirë fiton kandidati më i thjeshtë brenda një gabimi
standard nga më i miri: CatBoost me thellësi 8 dhe mesatare të pesë
përshtatjeve mbi veçoritë e vjetra dhe katër grupet e reja. Kundrejt
referencës, ngarkesa në brezin 80–95% ulet me 3,0 pikë përqindjeje
(intervali 95% me rikampionim të çiftuar: 2,0 deri 4,1) dhe AP rritet me
0,025. Në asnjë nga tre vitet ngarkesa në 90% ose 95% nuk është më e lartë
se e referencës. Referenca e ritrajnuar për vitin 2024 riprodhon saktësisht
të 10 784 rezultatet e ngrira të raundit të mëparshëm.
[Rezultatet](../data/external/review_evaluation/registration_v2/stage2/finalist-results.csv) ·
[Përzgjedhja](../data/external/review_evaluation/registration_v2/stage2/selection.json)

Dy korrigjime të programit u bënë pas ngrirjes së kandidatëve dhe para
përzgjedhjes; të dyja u gjetën nga kontrollet e vetë protokollit dhe nuk
ndryshuan asnjë kandidat. I pari plotësoi veçoritë e tenderëve të ngjashëm
për 37 tenderë në kufirin e vitit. I dyti rregulloi radhën e rreshtave,
nga e cila varet CatBoost; kalimi i parë, me radhën e pakorrigjuar, ruhet
dhe raportohet në të njëjtën tabelë.

### Konfirmimi në 2025

Grupi ka 9 049 tenderë, prej tyre 723 me ankesë. Rezultatet u ngrinë para
bashkimit me etiketat. Ky vit ishte parë në raundin e mëparshëm dhe tri
ankesa të tij kishin nxitur idetë e veçorive; prandaj është konfirmim, jo
provë e paprekur.

| Krahasimi | Modeli i mëparshëm (v1) | Modeli i përditësuar (v2) |
|---|---:|---:|
| Raste të gjetura në 2 289 tenderë | 570 | **585** |
| Raste të gjetura në 3 179 tenderë | 640 | **652** |
| Raste të gjetura në 4 023 tenderë | 680 | **688** |
| Tenderë për 570 raste (78,8%) | 2 289 | **2 090** |
| Tenderë për 640 raste (88,5%) | 3 179 | **2 876** |
| Tenderë për 680 raste (94,1%) | 4 023 | **3 639** |
| Ngarkesa mesatare në brezin 80–95% | 34,6% | **31,9%** |
| AP | 0,378 | **0,416** |
| Raste në 5% të renditjes (453 tenderë) | 207 | **228** |

Për të njëjtat raste të gjetura duhen 8–10% më pak sinjalizime: lista më
e shkurtër e modelit të mëparshëm për 570, 640 dhe 680 raste ka 2 269,
3 121 dhe 4 019 tenderë, pra modeli i përditësuar kursen 7,9%, 7,8% dhe 9,5%.
Ndryshimi i ngarkesës në brez është −2,7 pikë përqindjeje (intervali 95%: −4,6 deri
−0,9). Në pikat e veçanta pasiguria është më e madhe: në 95% intervali
përfshin zeron (−6,9 deri +1,5). Me listën prej 4 023 tenderësh mbeten 35
raste të pagjetura kundrejt 43; 20 nga të mëparshmet gjenden tani, 12 të
reja humbasin dhe 23 mbeten jashtë te të dy modelet.

Pragjet e reja u caktuan në vitin 2024 dhe u bartën pa ndryshim:

| Pragu i zhvillimit | Tenderë | Me ankesë | Mbulimi | Precizioni | Ngarkesa |
|---|---:|---:|---:|---:|---:|
| 80% | 2 187 | 577 | 79,81% | 26,38% | 24,17% |
| 90% | 3 260 | 659 | 91,15% | 20,21% | 36,03% |
| 95% | 4 130 | 689 | 95,30% | 16,68% | 45,64% |

Pragjet e reja janë më të gjera se të mëparshmet, ndaj precizioni i tyre
duket i ngjashëm; krahasimi i drejtë është ai me listë të njëjtë ose me
raste të njëjta. Bartja e pragut nga viti në vit devijoi mesatarisht 3,4
pikë nga mbulimi i synuar në tri prova zhvillimi; pragu sipas pjesës së
listës devijoi 3,8. Emri i pragut përshkruan synimin, jo garanci.

Përmirësimi mbetet kur hiqen 68 tenderët me ankesë para afatit të
regjistruar (ngarkesa 31,0% kundrejt 33,8%) dhe kur hiqen tenderët, titulli
dhe autoriteti i të cilëve shfaqen edhe në vitet e trajnimit (31,6%
kundrejt 34,5%). Sipas grupeve, fitimi vjen kryesisht nga tenderët me dy
ofertues (156 kundrejt 149 nga 159) dhe nga ata pa ofertues të regjistruar;
te tenderët me pesë ose më shumë ofertues modeli i përditësuar gjen tre raste më pak
(249 kundrejt 252).
[Rezultatet](../data/external/review_evaluation/registration_v2/results.json) ·
[Analizat plotësuese](../data/external/review_evaluation/registration_v2/secondary-analyses.json)

Në grupin e vogël të arkivit 2026 (575 tenderë, 20 me ankesë) modeli i përditësuar
gjen 10, 14 dhe 18 raste në listat ku i mëparshmi gjente 8, 12 dhe 15. Me
20 raste kjo është vetëm përshkruese.

### Saktësia kur edhe përzgjedhja pa ankesë numërohet gabim

Matjet e mësipërme tregojnë sa ankesa gjenden dhe sa tenderë duhen shqyrtuar;
tenderi i përzgjedhur pa ankesë në to është vetëm ngarkesë. Këtu çdo tender
klasifikohet në një nga katër grupet: i përzgjedhur me ankesë (TP), i
përzgjedhur pa ankesë (FP), me ankesë jashtë përzgjedhjes (FN) dhe pa ankesë
jashtë përzgjedhjes (TN). Saktësia është (TP + TN) / N; FP dhe FN janë gabime
me peshë të njëjtë.

Në 2025 kanë ankesë 723 nga 9 049 tenderë (8,0%), prandaj edhe pa asnjë
përzgjedhje saktësia është 92,0%. Çdo tender i përzgjedhur pa ankesë shton
një gabim dhe çdo tender i përzgjedhur me ankesë heq një; një listë e rrit
saktësinë vetëm kur më shumë se gjysma e tenderëve të saj kanë ankesë.

| Pragu në 2025 | Tenderë | TP | FP | FN | TN | Gabime | Saktësia | Mbulimi | Precizioni |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| Asnjë tender i përzgjedhur | 0 | 0 | 0 | 723 | 8 326 | 723 | 92,01% | 0,00% | — |
| **Saktësia më e lartë** | 162 | 99 | 63 | 624 | 8 263 | **687** | **92,41%** | 13,69% | 61,11% |
| Të paktën gjysma e listës me ankesë | 431 | 217 | 214 | 506 | 8 112 | 720 | 92,04% | 30,01% | 50,35% |
| Synim mbulimi 80% | 2 187 | 577 | 1 610 | 146 | 6 716 | 1 756 | 80,59% | 79,81% | 26,38% |
| Synim mbulimi 90% | 3 260 | 659 | 2 601 | 64 | 5 725 | 2 665 | 70,55% | 91,15% | 20,21% |
| Synim mbulimi 95% | 4 130 | 689 | 3 441 | 34 | 4 885 | 3 475 | 61,60% | 95,30% | 16,68% |

Pragu me saktësinë më të lartë dhe pragu me të paktën gjysmën e listës me
ankesë u caktuan me rezultatet e vitit 2024 nga modeli i trajnuar me
2020–2023 dhe u bartën pa ndryshim te modeli i ritrajnuar, njësoj si pragjet
80–95%. Pragu 0,530 jep numrin më të vogël të gabimeve në 2024; pragu
0,353 jep listën më të gjatë në të cilën të paktën gjysma e tenderëve kishin
ankesë. Kur disa pragje japin të njëjtin numër gabimesh në 2024, merret më i
ulëti, pra lista më e gjatë; ky është edhe vlerësimi më i ulët për të cilin
pjesa e ankesave sipas regresionit izotonik arrin 50%. Pragu tjetër me të
njëjtin numër gabimesh në 2024 (0,540) jep në 2025 155 tenderë, 94 me ankesë,
dhe saktësi 92,37%.

Pragu me saktësinë më të lartë e rrit saktësinë me 0,40 pikë përqindjeje
krahasuar me mungesën e përzgjedhjes (intervali 95%: +0,12 deri +0,67, pa
pasigurinë e caktimit të pragut). Pragu më i mirë i zgjedhur me vetë të
dhënat e vitit 2025 do të jepte 686 gabime (159 tenderë, 98 me ankesë), pra
bartja nga viti 2024 shton vetëm një gabim. Asnjë prag mbi këtë renditje nuk
e kalon saktësinë 92,42% në 2025.

I njëjti rregull, i caktuar çdo herë me vitin paraprak, dha përmirësim të
vogël të saktësisë në secilin vit:

| Caktuar me | Zbatuar në | Tenderë | TP | FP | Saktësia | Pa përzgjedhje |
|---|---|---:|---:|---:|---:|---:|
| 2021 | 2022 | 92 | 66 | 26 | 95,21% | 94,85% |
| 2022 | 2023 | 147 | 79 | 68 | 94,05% | 93,96% |
| 2023 | 2024 | 68 | 53 | 15 | 93,35% | 93,00% |
| 2024 | 2025 | 162 | 99 | 63 | 92,41% | 92,01% |

Këto dy pragje u shtuan pasi rezultatet e konfirmimit të vitit 2025 ishin
parë. Protokolli nuk e numëron lëvizjen e pragut mbi një renditje si
përmirësim të modelit dhe renditja nuk ndryshoi; megjithatë, për këto pragje
viti 2025 ishte parë më herët dhe nuk është provë e re. Në grupin e vitit
2026 (575 tenderë, 20 me ankesë) pragu me saktësinë më të lartë përzgjedh një
tender, pa ankesë, dhe saktësia është 96,35% kundrejt 96,52% pa asnjë
përzgjedhje; me 20 raste kjo nuk lejon përfundim.

Pragu me saktësinë më të lartë është parazgjedhja në demonstrim. Në të gjithë
arkivin e vlerësuar ai përzgjedh 1 380 tenderë kundrejt 32 825 me pragun 95%;
vlerësimet e viteve 2020–2024 janë brenda të dhënave të trajnimit. Zgjedhja e
pragut varet nga gabimi që kushton më shumë: lista e shkurtër lë jashtë 624
nga 723 ankesa, lista e gjerë përzgjedh 3 441 tenderë pa ankesë.
[Rezultatet](../data/external/review_evaluation/registration_v2_accuracy/results.json) ·
[Pragjet për demonstrim](../data/models/review_registration_v2_operating_points.json)

```bash
.venv/bin/python scripts/evaluate_registration_operating_points.py \
  --labels data/external/review_evaluation/registration/labels.csv \
  --folds data/external/review_evaluation/registration_v2_accuracy/folds \
  --selection data/external/review_evaluation/registration_v2/selected-freeze.json \
  --model data/models/review_registration_v2 \
  --gold data/gold/tender_summary.parquet \
  --awards data/silver/awards.parquet \
  --output review-study/accuracy/results.json \
  --report review-study/accuracy/operating-points.json
```

### Shpjegimi i vlerësimit të modelit

Për çdo tender të vlerësuar ruhen kontributet e veçorive në vlerësimin e
modelit. Ato janë vlera TreeSHAP të pesë përshtatjeve të ngrira, të
mesatarizuara, në njësi log-shansesh. Së bashku me vlerën bazë (−4,18) japin
saktësisht mesataren e log-shanseve të pesë përshtatjeve (gabimi më i madh
9,8 × 10⁻¹⁵). Vlerësimi i publikuar është mesatarja e pesë probabiliteteve,
prandaj kontributet nuk janë zbërthim i saktë i tij; të dy madhësitë i
rendisin tenderët pothuajse njësoj (korrelacioni Spearman brenda vitit
0,99994). Para llogaritjes programi kontrollon që veçoritë e rindërtuara
riprodhojnë saktësisht të 75 679 vlerësimet e publikuara.

| Grupi i veçorive | Veçori | Pjesa e ndikimit |
|---|---:|---:|
| Tenderi: vlera, procedura dhe afati | 13 | 30,7% |
| Ankesat e mëparshme të ofertuesve | 13 | 12,1% |
| Historiku i kategorisë dhe i procedurës | 4 | 12,1% |
| Tenderë të ngjashëm të mëparshëm | 8 | 11,2% |
| Fjalët e titullit | 1 | 8,8% |
| Numri i ofertuesve | 4 | 7,3% |
| Autoriteti kontraktues dhe historiku i tij | 8 | 6,6% |
| Tregjet ku veprojnë ofertuesit | 3 | 5,9% |
| Përvoja e ofertuesve | 8 | 5,3% |

Pjesa e ndikimit është kontributi mesatar absolut i grupit te 9 049 tenderët
e vitit 2025. Veçoritë e veçanta me ndikimin më të madh janë: lloji i procedurës (9,0%); numri i ofertuesve krahasuar me kategorinë (8,2%); vlera krahasuar me tenderët e mëparshëm të kategorisë (7,0%); fjalët e titullit (vlerësuar nga modeli i tekstit) (6,4%); dallimi i vlerës nga tenderët e ngjashëm (6,3%).
Te tenderët e përzgjedhur me pragun 95%, krahasuar me të tjerët, kontributi
mesatar është më i lartë me 1,29 për grupin e tenderit, 0,49 për tenderët e
ngjashëm, 0,40 për ankesat e mëparshme të ofertuesve dhe 0,40 për historikun
e kategorisë.

Një kontribut tregon çfarë e lëvizi renditjen e modelit për atë tender; nuk
është shkak i ankesës dhe nuk është provë për tenderin. Veçoritë e lidhura
ndajnë ndikimin mes tyre, ndaj një veçori duhet lexuar bashkë me grupin e
saj. Kontributi i titullit është ndikimi i një hyrjeje të vetme, vlerësimit
të modelit të tekstit, dhe nuk zbërthehet në fjalë. Paneli i shfaq
kontributet te **Sinjalet për shqyrtim**; [fjalori i veçorive](#fjalori-i-veçorive-të-modelit-të-ankesave)
jep kuptimin e secilës.
[Manifesti](../data/models/review_registration_v2_explanations/manifest.json) ·
[Ndikimi sipas veçorive](../data/models/review_registration_v2_explanations/global-importance-2025.csv)

### Raundi i tretë: lidhjet ndërmjet ofertuesve

Pas modelit të përditësuar u provuan lidhjet ndërmjet operatorëve, me të
njëjtat rregulla dhe vetëm në vitet e eksplorimit 2022–2023. Grupi i parë
(15 veçori) përshkruan çiftet e ofertuesve: sa herë njëri është ankuar në
tenderë ku tjetri ka ofertuar ose fituar, sa shpesh fitimet e një operatori
janë kontestuar, ankesat për çdo humbje, sa herë çifti ka ofertuar bashkë
dhe sa operatorë të ndryshëm janë ankuar kundër autoritetit. Grupi i dytë
(11 veçori) ndërton fushën e pritur nga tenderët e ngjashëm: operatorët që
zakonisht ofertojnë për atë objekt, ata që mungojnë dhe ankuesit e
mëparshëm që kthehen. Të dy grupet kaluan kontrollin e rrjedhjes.

| Shtesa mbi modelin e përditësuar | Ndryshimi i ngarkesës 80–95% | Intervali 95% |
|---|---:|---:|
| Lidhjet e çifteve | −0,3 pikë | −0,9 deri +0,3 |
| Fusha e pritur | 0,0 pikë | −0,4 deri +0,4 |
| Të dyja | −0,2 pikë | −0,8 deri +0,3 |

Asnjë shtesë nuk e kalon pasigurinë. Veçoritë mbartin sinjal kur shihen
veçmas: tenderët ku kthehet një ankues i mëparshëm i të njëjtit objekt kanë
ankesë në 18,4% të rasteve kundrejt 6,2%. Por ky informacion gjendet
tashmë te historiku i ofertuesve. Nuk u ngri asnjë kandidat, viti 2024 nuk
u përdor dhe modeli i përditësuar mbetet i pandryshuar.
[Rezultatet](../data/external/review_evaluation/registration_v2/round-3-bidder-connections.json)

### Prova me çmimet e ofertave

Çmimet e ofertave nuk gjenden në arkiv; API-ja zyrtare i jep vetëm për një
tender në një kërkesë. Para se të mblidheshin për të gjithë tenderët, u
bë një provë me 356 çifte nga vitet 2022–2023. Çdo çift ka një tender me
ankesë dhe një pa ankesë, nga i njëjti vit, me të njëjtën klasë të numrit
të ofertuesve dhe me pothuajse të njëjtin rezultat të modelit. 237 çifte
janë tenderët me ankesë që modeli i rendit më poshtë; 214 prej tyre kishin
çmime për të dy tenderët dhe hyjnë në analizë. Rregulli i vendimit u ngri
para mbledhjes: çmimet duhet ta dallojnë tenderin me ankesë në së paku 58%
të këtyre çifteve, me kufirin e poshtëm të intervalit mbi 50%.

| Matja (214 çiftet e renditura më poshtë) | Vlera | Intervali 95% |
|---|---:|---:|
| Të gjitha veçoritë e çmimit së bashku | 55,1% | 48,1 deri 61,7 |
| Vetëm oferta më e ulët ndaj vlerës së parashikuar (pas provës) | 61,7% | 55,1 deri 68,2 |

Rregulli nuk u plotësua. Një efekt është i vërtetë: te tenderët me ankesë
ofertat janë më të ulëta ndaj vlerës së parashikuar. Dy matje të lidhura
e tregojnë këtë pas korrigjimit Holm (p = 0,02 secila): oferta më e ulët
është më larg nën vlerën e parashikuar dhe më pak oferta e tejkalojnë atë.
Diferenca midis dy ofertave më të ulëta dhe shpërndarja e çmimeve brenda
tenderit nuk dallojnë. U morën çmime për 673 nga 712 tenderë; përgjigjet
bosh janë 4,2% te tenderët me ankesë dhe 6,7% te të tjerët. Mbledhja zgjati
9 orë, pra rreth 520 orë për të gjithë tenderët. Çmimet nuk u mblodhën më
tej dhe modeli mbetet i pandryshuar.
[Rezultatet](../data/external/review_evaluation/registration_v2/bid-price-pilot.json)

### Prova me përmbajtjen e njoftimeve

Njoftimi për kontratë, ashtu siç është publikuar, përmban kodin CPV,
sigurimin e tenderit dhe të ekzekutimit, kohëzgjatjen, afatin e publikuar
dhe kërkesat e kualifikimit. Këto fusha nuk gjenden në arkiv; portali
e-Prokurimi i jep me tri kërkesa për çdo tender. Prova përdori të njëjtat
çifte si prova e çmimeve, aty ku të dy tenderët kanë njoftim: 318 çifte,
prej të cilave u morën të dy njoftimet për 315 (200 te tenderët me ankesë
që modeli i rendit më poshtë). Nëntëmbëdhjetë veçori dhe rregulli i vendimit
(së paku 58%, me kufirin e poshtëm mbi 50%) u ngrinë para mbledhjes.

| Matja (200 çiftet e renditura më poshtë) | Vlera | Intervali 95% |
|---|---:|---:|
| Të gjitha veçoritë e njoftimit së bashku | 48,0% | 41,0 deri 55,0 |
| Vetëm kërkesat e kualifikimit | 42,3% | 35,7 deri 49,0 |
| Vetëm kodi CPV | 52,0% | 45,3 deri 58,5 |

Rregulli nuk u plotësua dhe asnjë veçori e veçantë nuk dallon, as para
korrigjimit për krahasime të shumëfishta (p më e vogël 0,15 te çiftet e
renditura më poshtë dhe 0,12 te të gjitha çiftet). Te të 315 çiftet vlera e
përbashkët është 51,4% (46,0 deri 56,8). Ndër tenderët që modeli i vlerëson
njësoj, kodi CPV, sigurimet, kohëzgjatja, afati i publikuar dhe masat e
thjeshta të kërkesave nuk e dallojnë tenderin me ankesë. U provuan vetëm
gjatësia e kërkesave, numri i pikave dhe shuma më e madhe në euro ndaj
vlerës së parashikuar, jo formulimi i tyre. U morën 633 nga 636 njoftime;
marrja nuk varet nga etiketa (316 dhe 317 nga 318). Me rreth 11 sekonda për
tender, mbledhja për të gjithë tenderët do të kërkonte rreth 125 orë.
Njoftimet nuk u mblodhën më tej dhe modeli mbetet i pandryshuar.
[Rezultatet](../data/external/review_evaluation/registration_v2/notice-content-pilot.json)

### Çfarë nuk u arrit

Kufiri i informacionit mbetet. Për mbulim 95% duhet ende të shqyrtohen
42–46% e tenderëve (41,9% për saktësisht 95% në 2025; 45,6% me pragun e
bartur nga viti 2024). Rastet e fundit janë kryesisht kuotime çmimesh nën
10 000 euro dhe tenderë të hapur të zakonshëm me një deri tre ofertues;
metadatat publike nuk i dallojnë nga mijëra tenderë pa ankesë. Dy provat
e mësipërme treguan se as çmimet e ofertave, as fushat e njoftimit nuk i
dallojnë mjaftueshëm këto raste nga tenderët që modeli i vlerëson njësoj.
Specifikimet teknike, formulimi i kërkesave dhe arsyet e eliminimit të
ofertuesve nuk u provuan; ato gjenden vetëm në dokumente që kërkojnë lexim
të tekstit ose qasje që nuk është publike.

Nuk u sigurua një grup i ri dhe i paprekur. Protokolli parashikonte
tenderët e publikuar pas arkivit (afate nga 6 marsi deri më 13 gusht 2026)
nga API-ja zyrtare e KRPP-së. Shërbimi dha 49 nga 165 ditë afatesh (1014
tenderë) dhe pastaj nuk u përgjigj; pa një bllok të pandërprerë ditësh
grupi nuk u ndërtua dhe asnjë tender i tij nuk u vlerësua. Modeli i përditësuar
nuk ka ende provë plotësisht të pavarur.
[Gjendja e marrjes](../data/external/review_evaluation/registration_v2/fresh-cohort-status.json)

Historiku i ofertuesve njihet vetëm pas hapjes së ofertave, ndërsa rreth
një në tetë ankesa paraqitet më herët. Fushat e arkivit mund të jenë
ndryshuar pas ankesës. Tarifa e ankesës u dyfishua më 11 nëntor 2024 dhe
viti 2025 bie tërësisht në regjimin e ri. Analizat plotësuese për modelin
vetëm me të dhënat e njoftimit, vonesën 30-ditore të historikut, etiketat e
papjekura të trajnimit dhe kontrollin me etiketa të përziera ishin
parashikuar në protokoll dhe nuk u kryen në këtë raund.

### Riprodhimi i modelit të përditësuar

```bash
.venv/bin/python scripts/train_registration_history_ranker.py \
  --gold data/gold/tender_summary.parquet \
  --raw data/raw/kosovo_ocds.jsonl \
  --labels data/external/review_evaluation/registration/labels.csv \
  --cases data/external/review_evaluation/registration/linked-cases.csv \
  --selection data/external/review_evaluation/registration_v2/selected-freeze.json \
  --output review-study/registration-v2-reproduction/model

.venv/bin/python scripts/evaluate_registration_history.py \
  --labels data/external/review_evaluation/registration/labels.csv \
  --v1-scores data/external/review_evaluation/registration/heldout-scores.csv \
  --v2-scores data/external/review_evaluation/registration_v2/confirmation-scores.csv \
  --selection data/external/review_evaluation/registration_v2/selected-freeze.json \
  --output review-study/registration-v2-reproduction/results.json
```

Trajnimi kërkon varësinë opsionale CatBoost: `uv pip install -e '.[review-ranking]'`.
Ritrajnimi me kodin e repos riprodhon saktësisht të 57 558 rezultatet e
ngrira të konfirmimit për vitet 2020–2026; skedari i publikuar i konfirmimit
përmban 9 624 rreshtat e viteve 2025 dhe 2026.
[Kontrolli i riprodhimit](../data/external/review_evaluation/registration_v2/reproduction-check.json)
Modeli demonstrues publikohet te `data/models/review_registration_v2/`; modeli i
mëparshëm mbetet te `data/models/review_registration/`. Programet e
eksperimentit, regjistri i 70 provave dhe ngrirjet gjenden te
`data/external/review_evaluation/registration_v2/`. Përditësimi ditor në
Airflow nuk e ritrajnon dhe nuk e zëvendëson automatikisht këtë model.

### Fjalori i veçorive të modelit të ankesave

Emërtimet janë ato që shfaq paneli; përcaktohen një herë te
`src/procurement_review/registration_explain.py`. «Pas hapjes së ofertave» do
të thotë se veçoria kërkon listën e ofertuesve. Historiku përdor vetëm
ngjarje të njohura para ditës së fillimit të tenderit.

| Veçoria | Kuptimi | Grupi | Kur njihet | Ndikimi në 2025 |
|---|---|---|---|---:|
| `procedure_subtype` | Lloji i procedurës | Tenderi | Në njoftim | 9,0% |
| `category_value_percentile` | Vlera krahasuar me tenderët e mëparshëm të kategorisë | Tenderi | Në njoftim | 7,0% |
| `log_open_days` | Ditët e hapura për oferta (më së shumti 45) | Tenderi | Në njoftim | 4,1% |
| `log_estimated_eur` | Vlera e parashikuar | Tenderi | Në njoftim | 3,9% |
| `category` | Kategoria (mallra, shërbime, punë) | Tenderi | Në njoftim | 1,0% |
| `num_lots` | Numri i loteve | Tenderi | Në njoftim | 0,7% |
| `month_cos` | Muaji i publikimit | Tenderi | Në njoftim | 0,5% |
| `month_sin` | Muaji i publikimit | Tenderi | Në njoftim | 0,4% |
| `open_days_missing` | Afati i ofertimit mungon | Tenderi | Në njoftim | 0,4% |
| `title_chars` | Gjatësia e titullit | Tenderi | Në njoftim | 0,3% |
| `title_words` | Numri i fjalëve në titull | Tenderi | Në njoftim | 0,1% |
| `retender` | Titulli tregon rishpallje | Tenderi | Në njoftim | 0,1% |
| `award_criteria` | Kriteri i dhënies së kontratës | Tenderi | Në njoftim | 0,0% |
| `buyer_bidders_percentile` | Numri i ofertuesve krahasuar me tenderët e autoritetit | Autoriteti kontraktues dhe historiku i tij | Pas hapjes së ofertave | 3,1% |
| `buyer_value_percentile` | Vlera krahasuar me tenderët e mëparshëm të autoritetit | Autoriteti kontraktues dhe historiku i tij | Në njoftim | 1,7% |
| `buyer_historical_single_share` | Pjesa e tenderëve me një ofertues te autoriteti | Autoriteti kontraktues dhe historiku i tij | Në njoftim | 1,3% |
| `buyer` | Autoriteti kontraktues | Autoriteti kontraktues dhe historiku i tij | Në njoftim | 1,0% |
| `buyer_review_rate` | Shkalla e ankesave te tenderët e mëparshëm të autoritetit | Autoriteti kontraktues dhe historiku i tij | Në njoftim | 0,8% |
| `buyer_log_review_count` | Numri i ankesave të mëparshme te autoriteti | Autoriteti kontraktues dhe historiku i tij | Në njoftim | 0,7% |
| `buyer_log_mean_value` | Vlera mesatare e tenderëve të mëparshëm të autoritetit | Autoriteti kontraktues dhe historiku i tij | Në njoftim | 0,6% |
| `buyer_log_count` | Numri i tenderëve të mëparshëm të autoritetit | Autoriteti kontraktues dhe historiku i tij | Në njoftim | 0,6% |
| `category_bidders_percentile` | Numri i ofertuesve krahasuar me kategorinë | Historiku i kategorisë dhe i procedurës | Pas hapjes së ofertave | 8,2% |
| `procedure_review_rate` | Shkalla e ankesave për llojin e procedurës | Historiku i kategorisë dhe i procedurës | Në njoftim | 1,7% |
| `category_historical_single_share` | Pjesa e tenderëve me një ofertues në kategori | Historiku i kategorisë dhe i procedurës | Në njoftim | 1,5% |
| `category_review_rate` | Shkalla e ankesave në kategori në vitet e mëparshme | Historiku i kategorisë dhe i procedurës | Në njoftim | 0,3% |
| `log_bidders` | Numri i ofertave | Numri i ofertuesve | Pas hapjes së ofertave | 3,6% |
| `bd_consortium_bids` | Oferta nga grupe operatorësh | Numri i ofertuesve | Pas hapjes së ofertave | 2,5% |
| `bd_operators` | Numri i operatorëve ofertues | Numri i ofertuesve | Pas hapjes së ofertave | 0,9% |
| `bidders_missing` | Numri i ofertave mungon | Numri i ofertuesve | Pas hapjes së ofertave | 0,0% |
| `bd_rate_max` | Shkalla më e lartë e ankesave për pjesëmarrje | Ankesat e mëparshme të ofertuesve | Pas hapjes së ofertave | 2,4% |
| `bd_rate_mean` | Shkalla mesatare e ankesave për pjesëmarrje | Ankesat e mëparshme të ofertuesve | Pas hapjes së ofertave | 1,9% |
| `bd_cases_365_sum` | Ankesat e ofertuesve në 12 muajt e fundit | Ankesat e mëparshme të ofertuesve | Pas hapjes së ofertave | 1,3% |
| `bd_cases_buyer_sum` | Ankesat e ofertuesve për tenderë të këtij autoriteti | Ankesat e mëparshme të ofertuesve | Pas hapjes së ofertave | 1,1% |
| `b2_cases_category_sum` | Ankesat e ofertuesve në të njëjtën kategori (3 vjet) | Ankesat e mëparshme të ofertuesve | Pas hapjes së ofertave | 0,7% |
| `bd_complainers` | Ofertues që kanë paraqitur ankesë më parë | Ankesat e mëparshme të ofertuesve | Pas hapjes së ofertave | 0,7% |
| `b2_cases_90_sum` | Ankesat e ofertuesve në 90 ditët e fundit | Ankesat e mëparshme të ofertuesve | Pas hapjes së ofertave | 0,7% |
| `bd_cases_second` | Ankesat e ofertuesit të dytë sipas numrit të ankesave | Ankesat e mëparshme të ofertuesve | Pas hapjes së ofertave | 0,7% |
| `b2_cases_category_max` | Ankesat në të njëjtën kategori të një ofertuesi (3 vjet) | Ankesat e mëparshme të ofertuesve | Pas hapjes së ofertave | 0,6% |
| `bd_cases_max` | Ankesat e ofertuesit me më shumë ankesa (3 vjet) | Ankesat e mëparshme të ofertuesve | Pas hapjes së ofertave | 0,6% |
| `bd_cases_sum` | Ankesat e të gjithë ofertuesve (3 vjet) | Ankesat e mëparshme të ofertuesve | Pas hapjes së ofertave | 0,6% |
| `b2_days_since_complaint_min` | Ditët nga ankesa e fundit e një ofertuesi | Ankesat e mëparshme të ofertuesve | Pas hapjes së ofertave | 0,4% |
| `bd_cases_all_max` | Ankesat e ofertuesit me më shumë ankesa (gjithë periudha) | Ankesat e mëparshme të ofertuesve | Pas hapjes së ofertave | 0,3% |
| `bd_part_mean` | Pjesëmarrjet mesatare të ofertuesve (3 vjet) | Përvoja e ofertuesve | Pas hapjes së ofertave | 1,5% |
| `bd_win_rate_max` | Shkalla më e lartë e fitoreve ndër ofertuesit | Përvoja e ofertuesve | Pas hapjes së ofertave | 0,9% |
| `bd_part_min` | Pjesëmarrjet e ofertuesit më pak aktiv (3 vjet) | Përvoja e ofertuesve | Pas hapjes së ofertave | 0,9% |
| `bd_incumbents` | Ofertues që kanë fituar më parë te ky autoritet | Përvoja e ofertuesve | Pas hapjes së ofertave | 0,8% |
| `bd_part_max` | Pjesëmarrjet e ofertuesit më aktiv (3 vjet) | Përvoja e ofertuesve | Pas hapjes së ofertave | 0,5% |
| `bd_wins_max` | Fitoret e ofertuesit me më shumë fitore (3 vjet) | Përvoja e ofertuesve | Pas hapjes së ofertave | 0,5% |
| `bd_buyer_known` | Ofertues që kanë ofertuar më parë te ky autoritet | Përvoja e ofertuesve | Pas hapjes së ofertave | 0,2% |
| `bd_newcomers` | Ofertues pa pjesëmarrje të mëparshme | Përvoja e ofertuesve | Pas hapjes së ofertave | 0,1% |
| `b2_market_rate_mean` | Pjesa mesatare e tenderëve me ankesë ku kanë marrë pjesë ofertuesit | Tregjet ku veprojnë ofertuesit | Pas hapjes së ofertave | 1,9% |
| `b2_market_rate_max` | Pjesa më e lartë e tenderëve me ankesë ku kanë marrë pjesë ofertuesit | Tregjet ku veprojnë ofertuesit | Pas hapjes së ofertave | 1,8% |
| `b2_market_rate_min` | Pjesa më e ulët e tenderëve me ankesë ku kanë marrë pjesë ofertuesit | Tregjet ku veprojnë ofertuesit | Pas hapjes së ofertave | 1,1% |
| `sim_value_gap` | Dallimi i vlerës nga tenderët e ngjashëm | Tenderë të ngjashëm të mëparshëm | Në njoftim | 6,3% |
| `sim_rate` | Shkalla e ankesave te tenderët e ngjashëm | Tenderë të ngjashëm të mëparshëm | Në njoftim | 3,0% |
| `sim_bidders_ratio` | Numri i ofertave krahasuar me tenderët e ngjashëm | Tenderë të ngjashëm të mëparshëm | Pas hapjes së ofertave | 3,0% |
| `sim_reviewed` | Tenderë shumë të ngjashëm që kishin ankesë | Tenderë të ngjashëm të mëparshëm | Në njoftim | 0,8% |
| `sim_label_neighbours` | Tenderë shumë të ngjashëm me përfundim të njohur | Tenderë të ngjashëm të mëparshëm | Në njoftim | 0,6% |
| `sim_mean` | Ngjashmëria mesatare me tenderët e ngjashëm | Tenderë të ngjashëm të mëparshëm | Në njoftim | 0,6% |
| `sim_same_buyer_share` | Pjesa e tenderëve të ngjashëm nga i njëjti autoritet | Tenderë të ngjashëm të mëparshëm | Në njoftim | 0,5% |
| `sim_top1` | Ngjashmëria me tenderin më të ngjashëm të mëparshëm | Tenderë të ngjashëm të mëparshëm | Në njoftim | 0,3% |
| `tx_title_logit` | Fjalët e titullit (vlerësuar nga modeli i tekstit) | Fjalët e titullit | Në njoftim | 6,4% |

## Anomalitë e pambikëqyrura dhe ankesat

Detektorët e pambikëqyrur gjejnë tenderë që dallojnë nga tenderët e
zakonshëm; ata nuk shohin ankesa. Kjo provë mat sa nga anomalitë e tyre kanë
ankesë të regjistruar në OSHP dhe nëse kombinimi i katër detektorëve është më
i mirë se një detektor i vetëm. Rregullat e vendimit u ngrinë në plan para se
detektorët të ritrajnoheshin, por pasi ankesat e të gjitha viteve ishin parë
në raundet e mëparshme. Prova është prandaj eksploruese me vendime të ngrira,
jo konfirmim, dhe për vitin 2025 nuk është provë e re.
[Plani](../data/external/review_evaluation/anomaly_signals/plan.json) ·
[Rezultatet](../data/external/review_evaluation/anomaly_signals/results/results.json) ·
[Krahasimet pas planit](../data/external/review_evaluation/anomaly_signals/posthoc-baselines.json)

Detektorët për vitin Y mësojnë si duket një tender i zakonshëm vetëm nga
tenderët e viteve para Y, pa etiketa, me parametrat e publikuar. Një
ritrajnim i pavarur i vitit 2024 dha të njëjtat vlerësime. Statistikat
krahasuese të fazës gold (renditja e vlerës, numri i tenderëve të autoritetit,
devijimet standarde) llogariten mbi tërë kopjen nga vlerat e parashikuara dhe
numërimet, kurrë nga rezultatet; kur llogariten vetëm me vitet e mëparshme,
AP e vitit 2024 ndryshon me 0,0005.

Përdoren vetëm 12 fusha që njihen në njoftim ose në hapjen e ofertave, me
afatin e kufizuar në 45 ditë. Shtatë nga 20 hyrjet e publikuara njihen vetëm
pas dhënies (numri dhe vlera e vendimeve, ditët deri te vendimi i parë, pjesa
e fituesit, statusi i dhënies, numri i furnizuesve), ndërsa afati i
pakufizuar përfshin zgjatjet e mëvonshme. Ankesa e shtyn vendimin: në
2020–2024 mediana deri te vendimi i parë është 135 ditë me ankesë dhe 22 pa
ankesë, dhe vetëm kjo fushë i rendit ankesat e vitit 2025 me ROC AUC 0,93
(te tenderët me vendim të regjistruar). Detektori që i sheh këto fusha e gjen
gjurmën e ankesës, nuk e parashikon.

| Sinjali | AP 2022–2024 | Me ankesë në 5% e parë të vitit 2025 |
|---|---:|---:|
| Detektori më i mirë i vitit paraprak (kNN në çdo vit) | 0,086 | 10,6% |
| Mesatarja e katër detektorëve të publikuar | 0,070 | 16,8% |
| Votimi i katër detektorëve të publikuar | 0,069 | 15,7% |
| Mesatarja e të tetë detektorëve | 0,063 | 13,0% |
| Formula e publikuar (4 detektorë, rregulla, kontekst) | 0,073 | 17,9% |
| **Gjasa për ankesë nga sinjalet e anomalive** | **0,166** | **20,8%** |
| Vetëm numri i ofertuesve (pas planit) | 0,136 | 20,8% |
| Vetëm vlera e parashikuar (pas planit) | 0,252 | 34,7% |
| Vlera dhe numri i ofertuesve, regresion (pas planit) | 0,265 | 37,7% |
| Modeli i ankesave v2, për krahasim | 0,379 | 50,3% |
| Ensembli i publikuar, me fusha pas dhënies (jo i vlefshëm) | 0,168 | 24,7% |

Një renditje e rastësishme arrin AP sa pjesa e tenderëve me ankesë, 5–7% në
vitet 2022–2024; në 2025 kjo pjesë është 8,0%. Intervalet më poshtë vijnë nga
rimostrimi i tenderëve brenda vitit me peshat e fiksuara, prandaj janë pak
më të ngushta se pasiguria e vërtetë.

Pa fushat pas dhënies, detektorët janë afër rastësisë, e disa tregojnë në
drejtim të kundërt: ROC AUC për Isolation Forest dhe One-Class SVM është
0,36–0,42 dhe për pikët sipas rregullave 0,31–0,34. Këta detektorë i
rendisin si të pazakontë tenderët me një ofertues, të cilët rrallë kanë
ankesë. kNN, i vetmi qartë mbi 0,5, ndjek madhësinë e tenderit. Ensembli i
publikuar duket më i mirë kryesisht për shkak të fushave pas dhënies: e njëjta
formulë me ato fusha, por me detektorë të trajnuar vetëm me vitet e
mëparshme, arrin 0,140.

Përfundimi për ensemblin varet nga matja. Sipas AP, mesatarja e katër
detektorëve është 0,016 nën detektorin e vetëm më të mirë të vitit paraprak
(intervali 95%: −0,020 deri −0,013), ndërsa votimi në vend të mesatares nuk
ndryshon asgjë. Në 5% e parë, përkundrazi, mesatarja ka 1,0 pikë përqindjeje
më shumë tenderë me ankesë se kNN (0,3 deri 1,8), dhe AP e saj (0,070) është
mbi mesataren e katër detektorëve të veçantë (0,068). Ensembli është pra më i
mirë se detektori tipik, por jo se më i miri. Kur nuk ka etiketa, askush nuk
e di cili detektor është më i miri, dhe kombinimi kufizon dëmin e një
zgjedhjeje të keqe [Zimek et al., 2013; Aggarwal dhe Sathe, 2017]. Këtu
anëtarët tregojnë edhe në drejtime të kundërta, prandaj vota e barabartë
pjesërisht i anulon. Kur ka një rezultat të jashtëm, zgjedhja mund të
provohet, dhe peshat e mësuara dalin më të mira se votat e barabarta.

Peshat mësohen me regresion logjistik mbi renditjet e tetë detektorëve,
dallimin nga tenderët e krahasueshëm dhe tetë rregullat që njihen para
dhënies; për vitin Y modeli mëson vetëm nga ankesat e viteve 2020 deri Y−1. AP
rritet me 0,093 kundrejt formulës së publikuar (intervali 95%: 0,082 deri
0,103). Renditja vetëm sipas vlerës së parashikuar, bazë krahasimi edhe në
studimin e mëparshëm të ankesave, del ende më e mirë (AP më e lartë me 0,086,
intervali 0,070 deri 0,103), edhe te tenderët me të paktën dy ofertues (0,310
kundrejt 0,172). Ankesat përqendrohen te tenderët e mëdhenj me konkurrencë,
dhe modeli i ankesave mbetet shumë më i saktë (AP më e lartë me 0,213).

Ankesa si shenjë suksesi ka një pikë të verbër. Tenderët me një ofertues kanë
ankesë në 0,3% (jashtë procedurave të hapura standarde) dhe 2,9% (në
procedurat e hapura standarde) të rasteve, kundrejt 6,4% mesatarisht, sepse
ankesën e paraqet zakonisht ofertuesi që humb. Prandaj peshat e mësuara nga
ankesat i bëjnë negative këto rregulla, dhe në 5% e parë të vlerësimit të
peshuar janë 2–3% tenderë me një ofertues, kundrejt 40–45% në gjithë vitin.
Kjo tregon çfarë sheh ankesa, jo që mungesa e konkurrencës është e padëmshme;
peshat e rregullave nuk u ndryshuan.

Në këtë projekt zbulimi i anomalive jep arsye të shpjegueshme për të
shqyrtuar një tender (cilët detektorë e rendisin ndër 10% më të pazakontët e
vitit, cilat krahasime dhe rregulla plotësohen), ndërsa gjetja e tenderëve me
gjasë për ankesë i takon modelit të mbikëqyrur. Paneli e shfaq vlerësimin e
peshuar si pamje të veçantë, «Gjasa për ankesë nga sinjalet e anomalive», me
5% e parë të çdo viti nga 2020, me anomalitë që ka tenderi si arsye dhe me
shënimin për tenderët me një ofertues. Peshat e tij janë brenda të dhënave të
trajnimit për 2020–2024. Publikimi i ngrirë, ensembli i tij, peshat e
rregullave dhe lista e parazgjedhur nuk ndryshuan.

```bash
.venv/bin/python scripts/evaluate_anomaly_signals.py \
  --plan data/external/review_evaluation/anomaly_signals/plan.json \
  --gold data/gold/tender_summary.parquet \
  --awards data/silver/awards.parquet \
  --labels data/external/review_evaluation/registration/labels.csv \
  --champions data/models/benchmark/champions.json \
  --folds data/external/review_evaluation/registration_v2_accuracy/folds \
  --model data/models/review_registration_v2 \
  --output review-study/anomaly-signals/results \
  --demo review-study/anomaly-signals/demo

.venv/bin/python scripts/evaluate_anomaly_signal_baselines.py \
  --gold data/gold/tender_summary.parquet \
  --labels data/external/review_evaluation/registration/labels.csv \
  --rolling review-study/anomaly-signals/results/rolling-detector-scores.parquet \
  --output review-study/anomaly-signals/posthoc-baselines.json
```

## Një ofertues dhe çmim afër vlerës së parashikuar

Ankesa nuk e përfshin tenderin në të cilin askush nuk humbi. Për këtë arsye u
shtua një listë që paraqet vetëm fakte të regjistruara, pa model dhe pa
etiketa: procedurë e hapur standarde, saktësisht një ofertues i regjistruar
dhe kontratë e dhënë me çmim brenda 2% të vlerës së parashikuar, aty ku
rregullat e shqyrtimit e quajnë çmimin të krahasueshëm me vlerën e
parashikuar.
[Rastet](../data/models/competition_review/cases.csv) ·
[Shifrat](../data/models/competition_review/manifest.json)

Arsyeja pse kjo ndërthurje faktesh meriton vëmendje shihet në vetë arkivin. Në
procedurat e hapura për punë, ku çmimi i kontratës është çmim i plotë dhe jo
çmim për njësi, çmimi bie me çdo ofertues të shtuar:

| Ofertues | Tenderë (punë) | Çmimi (mediana), % e vlerës së parashikuar | Me çmim brenda 2% të vlerës së parashikuar |
|---|---:|---:|---:|
| 1 | 1 159 | 99,3% | 69,5% |
| 2 | 1 311 | 95,3% | 35,2% |
| 3 | 1 233 | 90,9% | 19,1% |
| 4–5 | 1 947 | 84,6% | 9,0% |
| 6 ose më shumë | 2 921 | 75,7% | 1,9% |

E njëjta rënie vlen për të gjitha kategoritë (99,1% me një ofertues, 75,9% me
gjashtë ose më shumë; 19 209 vendime me çmim të krahasueshëm). Dallimi
ndërmjet një ofertuesi dhe tre ose më shumë ofertuesve nuk vjen nga tenderët e
mëdhenj, nga një periudhë ose nga pak autoritete: te punët është 18,5, 17,7,
14,6 dhe 11,8 pikë përqindjeje për vlerat nën 100 000 euro, deri në 500 000,
deri në 1 milion dhe mbi 1 milion; 18,9, 19,1 dhe 11,9 pikë në 2016–2019,
2020–2022 dhe 2023–2026; dhe pozitiv brenda secilit nga 46 autoritetet me
mjaft tenderë për punë (mediana 14,6 pikë).

Kjo marrëdhënie është përshkruese dhe pjesërisht mekanike. Oferta më e ulët
bie kur shtohen oferta edhe nëse ofertuesit veprojnë pavarësisht, vlera e
parashikuar e publikuar vepron si kufi i sipërm të cilit një ofertues i vetëm
mund t'i afrohet, dhe një vlerë e parashikuar e ulët i largon ofertuesit e nuk
lë hapësirë nën të. Tabela tregon prandaj ku çmimi nuk u krahasua me oferta të
tjera; nuk tregon sa duhej të ishte çmimi dhe nuk është dëshmi e pagesës së
tepërt.

Lista ka 2 669 tenderë me vlerë të parashikuar gjithsej 413 milionë euro, 63%
e të gjitha vendimeve të hapura me një ofertues dhe çmim të krahasueshëm. Prej
tyre 830 kanë vlerë të parashikuar së paku 100 000 euro (342 milionë euro
vlerë e parashikuar; 364 tenderë për punë me 165 milionë euro) dhe 60 së paku
1 milion euro (135 milionë euro). Çdo rast ka adresën e njoftimit zyrtar, dhe
lista është pamja me të cilën hapet faqja Sinjalet për shqyrtim. Një
ofertues shfaqet në 24,0% të 36 036 procedurave të hapura me numër të
regjistruar ofertuesish. Për 40 tenderët më të mëdhenj të listës (111 milionë
euro vlerë e parashikuar) u kërkuan ofertat nga shërbimi zyrtar i KRPP-së: në
të 40 rastet ofertat janë nga saktësisht një operator ekonomik, me ofertë
brenda 2% të vlerës së parashikuar.
[Kontrolli me ofertat zyrtare](../data/external/review_evaluation/competition_review/official-bid-check.json)
Në 305 raste (60 milionë euro; 150 furnizime, 135
shërbime, 20 punë) vlera sipas vendimit është saktësisht sa vlera e
parashikuar; te furnizimet dhe shërbimet me çmime për njësi kjo mund të jetë
mënyrë regjistrimi e buxhetit të kontratës, prandaj këto raste shënohen
veçmas dhe punët janë rezultati kryesor.

Listat e tjera të projektit matin gjëra të tjera dhe nuk i nxjerrin në pah
këto raste. Nga 830 tenderët me së paku 100 000 euro, lista e parazgjedhur e
modelit të ankesave përmban 3; lista me përparësi për shqyrtim përmban 1, i
shënon 405 me përparësi të ulët dhe 424 për verifikim në burim, sepse nuk i
jep pikë një ofertuesi të vetëm; ndërsa 100 arrijnë 0,5 pikë sipas rregullave
(rregulli për një ofertues shton vetëm 0,375). Nga 731 raste me mbulim të
regjistrit (2020–2026), ankesë kanë 31 (4,2% kundrejt 6,6% të të gjithë
tenderëve me mbulim).

Kufizimet. **Asnjë rezultat i jashtëm nuk tregon se tenderët e listës janë
më problematikë se të tjerët**; lista shërben për të zgjedhur dosjet që duhen
lexuar, nuk është gjetje e vlerësuar. Ajo nuk provon shkelje: në një treg të
specializuar mund të ketë vetëm një ofertues të kualifikuar, dhe një
distributor i vetëm mund të jetë arsye e ligjshme për vetëm një ofertë. Asnjë
nga shtatë tenderët e lidhur me rastet gjyqësore nuk e ka këtë ndërthurje (ata
kishin tre deri në tetë ofertues), prandaj lista mbulon një lloj rreziku, jo
të gjithë. Numri i ofertuesve dhe vlera e parashikuar vijnë nga arkivi i
përmbledhur; pjesa e autoritetit dhe fituesit e përsëritur numërohen mbi të
gjitha vitet. Nëse një tender kishte kërkesa kufizuese mund të gjykohet vetëm
nga dosja e tenderit, që arkivi nuk e përmban. Dëshmia e radhës do të ishte
leximi i verbër i dosjeve për një kampion të rastësishëm të listës, krahasuar
me tenderë të ngjashëm me tre ose më shumë ofertues.

```bash
.venv/bin/python scripts/build_competition_review.py \
  --gold data/gold/tender_summary.parquet \
  --awards data/silver/awards.parquet \
  --raw data/raw/kosovo_ocds.jsonl \
  --labels data/external/review_evaluation/registration/labels.csv \
  --output review-study/competition-review
```

## Modeli i mëparshëm: regjistrimi i një ankese formale

Një tender është rast pozitiv kur regjistri publik dokumenton të paktën
një ankesë të lidhur me të deri më **11 nëntor 2026**, përfshirë ankesat
në pritje, të refuzuara, të tërhequra ose të aprovuara. Njësia e analizës
është tenderi me OCID unik; disa ankesa për të njëjtin tender japin një
rast pozitiv. Nuk kërkohet urdhër korrigjues ose konstatim mashtrimi.
Ky objektiv përputhet me kërkimin e rasteve që kanë hyrë në një proces
formal shqyrtimi. [Regjistri i ankesave të OSHP-së](https://oshp.rks-gov.net/sq/ProcurementActivities/Search)

Burimi mbulon regjistrin e OSHP-së. Kërkesat për rishqyrtim vetëm pranë
autoritetit kontraktues, auditimet dhe procedurat penale kërkojnë burime
të tjera. Një etiketë zero do të thotë se nuk u gjet ankesë e lidhur në
regjistrin dhe periudhën e përcaktuar; nuk vërteton që tenderi është i
rregullt ose që nuk meriton shqyrtim.

### Regjistri i plotë dhe lidhja me arkivin

U morën **9 533 ankesa nga 954 faqe** të regjistrit. Eksportet e plota para
dhe pas marrjes së faqeve kishin të njëjtët identifikues, data, tituj,
ankues dhe autoritete. U ruajtën përgjigjet burimore, koha e marrjes dhe
gjurmët SHA-256. Një lexues i pavarur kontrolloi 213 raste nga 22 faqe pa
mospërputhje. Numri i prokurimit u lexua nga hollësitë HTML: kolona e parë
e eksportit, megjithëse emërtohet si numër prokurimi, përmban numrin e
ankesës. Regjistri njofton mbulim nga dhjetori 2019; mungesa e një rasti
më të hershëm nuk përdoret si etiketë negative.

| Hapi i lidhjes | Rezultati |
|---|---:|
| Tenderë në arkivin e punimit | 75 710 |
| Ankesa të lidhura me identifikues të saktë dhe unik | 7 535 |
| Ankesa të tjera të lidhura me numër të plotë të verifikuar në PDF zyrtare | 7 |
| Ankesa pa lidhje të verifikuar me arkivin | 1 991 |
| Tenderë unikë me ankesë të lidhur, për të gjitha vitet | 4 685 |
| Tenderë me mbulim të përcaktuar për vlerësimin 2020–2026 | 57 558 |
| Prej tyre, tenderë me ankesë të lidhur | 3 806 |
| Tenderë me identitet të pazgjidhur, të përjashtuar nga etiketimi dhe vlerësimi | 16 |

Përputhja automatike normalizon vetëm paraqitjen e identifikuesit, duke
ruajtur përmbajtjen e tij. Shtatë lidhjet shtesë kanë URL dhe gjurmë të
PDF-së që vërteton identitetin. Nuk u përdor afërsia e titullit si etiketë.
Nga 1 991 ankesat e palidhura, 579 kanë identifikues të vitit 2026 dhe
832 nuk kanë format të plotë nga i cili mund të nxirret viti me siguri.
Data më e vonshme e fillimit në arkiv është 5 mars 2026, ora 23:42 UTC.
Prandaj rastet e palidhura përfshijnë kufizime të freskisë së arkivit,
formate të vjetra dhe identitete të pazgjidhura; nuk numërohen si gabime
të modelit. Përveç grupit të vlerësimit, ka 879 tenderë me ankesë të
njohur jashtë periudhës me mbulim të plotë dhe 17 257 tenderë pa etiketë
të përcaktuar. [Mbulimi dhe gjurmët](../data/external/review_evaluation/registration/coverage.json)

### Përzgjedhja e ngrirë e modelit

Protokolli përcaktoi **20 konfigurime para trajnimit**: variante CatBoost,
përforcim me gradient me histograme, Extra Trees, Random Forest, regresion
logjistik, regresion me tekstin e titullit, rrjet nervor dhe katër kombinime
të paracaktuara. U krahasuan veçoritë e njoftimit, shtesa e ofertuesve dhe
afatit, si dhe heqja e historikut të ankesave ose e autoritetit.

Trajnimi fillestar përdori vitet 2020–2023. Viti 2024 shërbeu për
përzgjedhjen sipas mbulimit të ankesave ndër 5% të tenderëve të renditur
më lart; barazimet zgjidheshin sipas AP-së dhe pastaj emrit të modelit.
Fituesi ishte **CatBoost me thellësi 6, pa pesha shtesë për klasat**, 450
iteracione dhe mesatare të dy përshtatjeve me vlera fillestare 7 dhe 19
të gjeneratorit të numrave të rastësishëm. Kombinimet
e modeleve nuk fituan këtë krahasim. Konfigurimi fitues u përshtat një
herë mbi 2020–2024; zgjedhja dhe rezultatet numerike të 2025–2026 u ngrinë
para bashkimit me etiketat e testit. Nuk pati rregullim pas leximit të
rezultateve të testit. [Protokolli](../data/external/review_evaluation/registration/protocol.json) ·
[Zgjedhja e ngrirë](../data/external/review_evaluation/registration/selected-freeze.json)

Veçoritë përfshijnë vlerën e parashikuar, lotet, procedurën, autoritetin,
afatin, ofertuesit dhe kontekstin historik. Nuk përdoren ankesa aktuale,
rezultati i dhënies, fituesi, çmimi i dhënies ose mosha e regjistrimit.
Historiku i ankesave përmban vetëm tenderë të viteve të mëparshme me
ankesë të paraqitur para 1 janarit të vitit që vlerësohet. Pragu për
mbulim 80%, 90% ose 95% u caktua vetëm në 2024 dhe u transferua pa
ndryshim. Këta emra përshkruajnë objektivin në zhvillim, jo garanci për
mbulimin në një vit tjetër. Barazimet në renditje zgjidhen sipas OCID-së.
Pragjet e modelit të përditësuar sipas saktësisë përshkruhen te
[saktësia kur edhe përzgjedhja pa ankesë numërohet gabim](#saktësia-kur-edhe-përzgjedhja-pa-ankesë-numërohet-gabim).

### Rezultatet e vitit 2025

Grupi përmban **9 049 tenderë**, prej të cilëve **723 kanë ankesë të
regjistruar**. Mbulimi (`recall`) është pjesa e këtyre 723 rasteve që
gjenden. Precizioni (`precision`) është pjesa e listës së sinjalizuar
që përputhet me regjistrin. Ngarkesa është pjesa e të gjithë tenderëve
që kërkon shqyrtim. Këto matje nuk janë saktësi e zbulimit të mashtrimit.
Saktësia e klasifikimit kundrejt ankesave, ku edhe tenderi i përzgjedhur pa
ankesë numërohet gabim, jepet për modelin e përditësuar në seksionin e
mësipërm.

| Përzgjedhja | Tenderë për shqyrtim | Me ankesë të regjistruar | Mbulimi | Precizioni | Ngarkesa |
|---|---:|---:|---:|---:|---:|
| Kombinimi fillestar, prag 0,50 | 3 009 | 449 | 62,10% | 14,92% | 33,25% |
| Modeli i mëparshëm (v1), i njëjti numër prej 3 009 rastesh | 3 009 | 630 | 87,14% | 20,94% | 33,25% |
| Modeli i mëparshëm (v1), 5% e renditjes | 453 | 207 | 28,63% | 45,70% | 5,01% |
| Modeli i mëparshëm (v1), pragu i zhvillimit 80% | 2 289 | 570 | 78,84% | 24,90% | 25,30% |
| Modeli i mëparshëm (v1), pragu i zhvillimit 90% | 3 179 | 640 | 88,52% | 20,13% | 35,13% |
| Modeli i mëparshëm (v1), pragu i zhvillimit 95% | 4 023 | 680 | 94,05% | 16,90% | 44,46% |

Me të njëjtën ngarkesë prej 3 009 rastesh, modeli v1 gjen **181 tenderë
më shumë me ankesë** dhe ka 181 raste më pak pa përputhje në regjistër.
Mungesa e përputhjes nuk mjafton për ta quajtur sinjalizimin të rremë.
Pragu më i gjerë gjen 680 nga 723, por lë 43 raste të pazbuluara dhe
kërkon shqyrtimin e 44,46% të grupit. AP-ja, që përmbledh precizionin
përgjatë renditjes, është 0,3785 për modelin v1, 0,2866 për renditjen
vetëm sipas vlerës dhe 0,1740 për kombinimin fillestar.

Politika e veçantë e treguesve të shpjegueshëm ka 85 raste me status
`review` dhe gjen vetëm një nga 723 ankesat. Bashkimi i `review` me
`source_check` përfshin 5 146 tenderë dhe gjen 376 ankesa. Këto statuse
kanë objektiv më të ngushtë, si tejkalimi monetar ose verifikimi i burimit;
nuk janë i njëjti rezultat me kombinimin fillestar ose me modelin v1.
Përputhja e rreshtave dhe OCID-ve u kontrollua edhe duke përmbysur të
gjithë rendin hyrës. [Rezultatet e plota](../data/external/review_evaluation/registration/results.json) ·
[Kontrolli i pavarur](../data/external/review_evaluation/registration/audit/independent-model-results-audit.json)

![Mbulimi i ankesave të regjistruara sipas ngarkesës së shqyrtimit në 2025 dhe 2026](figures/review-registration-coverage.png)

Figura përdor renditjet e ngrira dhe tregon pjesën e rasteve me ankesë
që gjendet kur zgjerohet lista e shqyrtimit.
[Versioni PDF për punimin](figures/review-registration-coverage.pdf)

### Kontrolli i vitit 2026 dhe kufijtë e përgjithësimit

Grupi i paplotë i vitit 2026 ka 575 tenderë dhe 20 me ankesë të lidhur.
Pragu i zhvillimit 95% gjen **15 nga 20** me 143 sinjalizime: mbulim
75%, precizion 10,49% dhe ngarkesë 24,87%. Me 5% të renditjes gjenden
vetëm katër nga 20. **Renditja vetëm sipas vlerës ka AP më të mirë**:
0,1699 kundrejt 0,1286 të modelit. Pra përmirësimi i vitit 2025 nuk
vërteton epërsi të përgjithshme në vitet e tjera. Afati i vëzhgimit,
përbërja e grupit dhe mbulimi i arkivit ndryshojnë.

Viti 2025 është jashtë trajnimit të këtij eksperimenti, por disa raste
të tij ishin parë në raundet e mëparshme të projektit. Nuk paraqitet si
provë e paprekur gjatë gjithë zhvillimit. Rezultatet e 2020–2024 pas
ripërshtatjes janë brenda kampionit të trajnimit. Fushat e arkivit janë
të përmbledhura dhe mund të pasqyrojnë ndryshime pas ankesës; edhe një
model pa çmimin e dhënies mbetet vlerësim retrospektiv. Regjistri mat
ankesat e paraqitura, prandaj modeli mund të mësojë edhe gatishmërinë
dhe mundësinë e operatorëve për t'u ankuar.

### Tre raste që mbetën jashtë sinjalizimit

Pas ngrirjes së modelit u lexuan tri ankesa për raste që mbeten nën të
tre pragjet. Përzgjedhja ilustron boshllëqe të ndryshme të veçorive;
nuk është kampion i rastësishëm ose gjykim për bazueshmërinë e ankesave.

- **Transformatori në Brezovicë, `210-25-8078-1-2-1`, ankesa 940/25.**
  Arkivi ka një ofertues, 22,20 ditë dhe dhënie 16 496,40 euro kundrejt
  parashikimit 16 500 euro. Ankuesi kundërshton kërkesën për përvojë me
  pajisje të monitorimit të ajrit në një furnizim transformatori; blerësi
  e arsyeton me funksionimin e stacionit. Përmbajtja e këtij kriteri
  mungon te veçoritë. Ankesa e 22 shtatorit i paraprin afatit të ofertimit
  më 26 shtator, ndaj ofertuesit dhe dhënia përfundimtare nuk mund të
  trajtohen si informacion i disponueshëm në hapjen e ankesës.
  [Ankesa zyrtare, f. 2–6](https://oshp.rks-gov.net/sq/ProcurementActivities/Download/5e49a673-4898-f011-b5d6-005056ba09d5#page=4)
- **Renovimi i DMRR-së, `205-25-6248-5-2-1`, ankesa 901/25.** Dy
  ofertues, 21,57 ditë dhe dhënie 34 345,08 euro kundrejt parashikimit
  40 000 euro nuk japin tejkalim ose afat të shkurtër. Ankesa kundërshton
  kualifikimet profesionale të stafit të operatorit të përzgjedhur.
  Diplomat, kriteret dhe arsyetimi i vlerësimit mungojnë nga hyrjet e
  modelit. [Ankesa zyrtare, f. 2–4](https://oshp.rks-gov.net/sq/ProcurementActivities/Download/9474e6f5-0092-f011-b5d6-005056ba09d5#page=4)
- **Pajisjet teknike të KQZ-së, `320-25-6642-1-3-6`, ankesa 817/25.**
  Procesverbali i riprodhuar në ankesë ka gjashtë oferta, përfshirë
  850,00 euro, ofertën e ankuesit 831,20 euro dhe një ofertë 769,01 euro.
  Ankuesi kundërshton interpretimin e specifikimeve dhe pranueshmërinë
  e ofertave. Lista e çmimeve dhe arsyet e përjashtimit mungojnë nga
  modeli. Një çmim nominal më i ulët nuk vërteton vetë të drejtën për
  kontratë. [Ankesa zyrtare, f. 6–10](https://oshp.rks-gov.net/sq/ProcurementActivities/Download/ff16c1fc-1183-f011-b5d5-005056ba09d5#page=6)

Analiza TreeSHAP tregon se numri i ulët i ofertuesve e ul rezultatin e
regjistrimit për transformatorin; për pajisjet e KQZ-së, vlera e ulët dhe
procedura e kuotimit e ulin, ndërsa disa ofertues e rrisin. Këto shpjegojnë
sjelljen e modelit për këtë objektiv, jo shkaqe të mashtrimit. Nga të 43
rastet e humbura, 18 kanë vlerë deri në 10 000 euro, 20 kanë të paktën dy
ofertues dhe tetë kanë numër ofertuesish të panjohur. Përmirësimi i mëtejshëm
kërkon dokumente të versionuara të specifikimeve, kualifikimit, ofertave
dhe vlerësimit. [Analiza me burime dhe gjurmë](../data/external/review_evaluation/registration/audit/residual-miss-case-audit.json)

### Riprodhimi i vlerësimit aktual

`procurement_review.review_registry` merr regjistrin dhe verifikon
përputhjen e faqeve me eksportet e plota. Një marrje e re mund të përmbajë
korrigjime të mëvonshme; për përsëritjen e numrave më sipër përdoret kopja
e ngrirë te `data/external/review_evaluation/registration/`. Kjo dosje
përmban regjistrin, etiketat, protokollin me 20 konfigurime, programin
`experiment.py`, zgjedhjen, rezultatet dhe kontrollet e pavarura.
Skedari `page-evidence.json` ruan metadatat dhe gjurmët e 954 faqeve.
Përgjigjet e plota HTML të ngjeshura ruhen në arkivin lokal të studimit,
jashtë repos, te `thesis-review-study/model-validation/review-opening-2026-11-12/registry/`.
Riprodhimi i etiketave dhe i matjeve përdor tabelat e përfshira; kontrolli
i pavarur i leximit nga HTML kërkon atë arkiv ose një marrje të re nga burimi.

```bash
.venv/bin/python -m procurement_review.review_registry \
  --through 2026-11-11 --output review-study/registration-new-capture

.venv/bin/python scripts/prepare_review_registration.py \
  --cases data/external/review_evaluation/registration/registry-cases.csv \
  --census-manifest data/external/review_evaluation/registration/registry-manifest.json \
  --gold data/gold/tender_summary.parquet \
  --identity-bridges data/external/review_evaluation/registration/audit/verified-identity-bridges.csv \
  --uncertain-identities data/external/review_evaluation/registration/audit/unresolved-identity-candidates.csv \
  --output review-study/registration-reproduction/cohort

.venv/bin/python scripts/train_registration_ranker.py \
  --gold data/gold/tender_summary.parquet \
  --labels data/external/review_evaluation/registration/labels.csv \
  --selection data/external/review_evaluation/registration/selected-freeze.json \
  --output review-study/registration-reproduction/model

.venv/bin/python scripts/evaluate_review_registration.py \
  --labels data/external/review_evaluation/registration/labels.csv \
  --scores data/external/review_evaluation/registration/heldout-scores.csv \
  --baselines data/external/review_evaluation/registration/operational-baselines.csv \
  --freeze data/external/review_evaluation/registration/heldout-freeze.json \
  --output review-study/registration-reproduction/results.json
```

Dosjet e daljes duhet të jenë të reja. Skripti i trajnimit riprodhon vetëm
konfigurimin e përzgjedhur; nuk kërkon prag ose model tjetër mbi testin.
Modeli demonstrues, rezultatet dhe manifesti publikohen te
`data/models/review_registration/`. Me `--all-source` dhe `--model` mund
të përdoret modeli i ngrirë pa ritrajnim mbi të gjithë tenderët me vit të
njohur. Demonstrimi mbulon 75 679 tenderë; 31 me vit të munguar mbeten
të pavlerësuar. Vitet pa mbulim dhe 16 identitetet e pazgjidhura ruajnë
statusin jashtë vlerësimit. Përputhja me të 57 558 rezultatet e grupit
fillestar është e saktë. [Manifesti i modelit](../data/models/review_registration/manifest.json) ·
[Kontrolli i riprodhimit](../data/external/review_evaluation/registration/reproduction-check.json)

## Studimet e mëparshme dhe objektivat e tyre

Pjesa e mbetur dokumenton raundet historike. Numrat për urdhra korrigjues,
gjetje auditimi ose dënime kanë objektiva dhe grupe të tjera krahasimi;
nuk bashkohen me etiketën e re të regjistrimit të ankesës. Përshkrimet e
versioneve dhe listave në këto pjesë i përkasin raundit përkatës.

## Pyetja kërkimore

A i sjell lista e shqyrtimit në vëmendje tenderët që kanë tregues të dallueshëm
konkurrence ose rrethana që kërkojnë verifikim në dokumentet burimore? Eksperimenti
mat përbërjen e listave me të njëjtin numër rastesh, ndjeshmërinë ndaj të dhënave
problematike dhe mbulimin e rasteve me gjetje të dokumentuara. Shqyrtimi i
verbër jep të dhëna për një pjesë të kampionit, me pasiguri për rastet që
dokumentet publike i lënë të pazgjidhura.

## Si krijohej lista në versionin fillestar

Pragu fillestar 0,50 zbatohet mbi pikët e rregullave. Të 235 tenderët që e
plotësojnë pragun kanë një ofertues të regjistruar. Te 134 prej tyre, sinjali
i përqendrimit të vlerës së vendimeve te një furnizues është vendimtar për
kalimin e pragut. Përqendrimi dhe mungesa e konkurrencës mund të pasqyrojnë
të njëjtën rrethanë kur ka një ofertues. Po të kërkoheshin të paktën dy
ofertues të regjistruar për pikët e përqendrimit, me peshat ekzistuese dhe
pragun 0,50 do të mbeteshin 101 tenderë. Të 270 rastet e përqendrimit me të
paktën dy ofertues janë nën pragun fillestar.

Rezultati i kombinuar u jep peshë të barabartë katër renditjeve nga modelet,
rezultatit të rregullave dhe rezultatit të krahasimit me tenderë të tjerë.
Katër modelet përbëjnë kështu dy të tretat e rezultatit dhe përdorin veçori
të përbashkëta. Një vlerë e pazakontë mund të ndikojë te disa modele njëherësh.
Në procedurat e negociuara pa njoftim, 4 569 nga 4 572 rreshta kanë kohëzgjatje
negative, krahasuar me 9 nga 39 650 rreshta të procedurave të hapura standarde.
Modelet mund ta shfrytëzojnë këtë ndryshim edhe kur ai pasqyron mënyrën e
regjistrimit të datave. Matjet e klasifikuesit të mbikëqyrur përdorin etiketat
e nxjerra nga rregullat dhe matin përputhjen me to.

## Metoda e krahasimit

- Njësia e analizës është tenderi me OCID unik. Versioni i ruajtur përmban
  75 710 tenderë. Për krahasimin kronologjik retrospektiv, periudha referuese
  përfshin 21 979 tenderë të viteve 2022–2023. U përjashtuan 794 rreshta të
  këtyre viteve me afat të regjistruar pas kufirit kohor, vendim të mëvonshëm
  ose vendim me datë të panjohur. U vlerësuan më vete 10 785 tenderë të vitit
  2024 dhe 9 056 të vitit 2025, sipas vitit të publikimit në të dhënat gold.
- Me farat 7 dhe 19, u përzgjodhën nga 8 000 tenderë referues për përshtatjen
  e modeleve dhe nga 3 000 tenderë të tjerë referues për kalibrimin empirik
  të percentileve të modeleve. Konfigurimet e modeleve vijnë nga krahasimi
  i mëparshëm mbi versionin e plotë. Të dhënat janë regjistrime të përmbledhura
  dhe mund të përfshijnë vendime të publikuara pas vitit të tenderit. Prandaj
  eksperimenti përshkruan sjelljen retrospektive të renditjeve. Një provë
  parashikuese do të kërkonte versione të datuara të njoftimeve, vendimeve
  dhe ndryshimeve, si dhe përzgjedhje të modeleve pa përdorur periudhën e testit.
- U krahasuan tetë familjet e modeleve pa mbikëqyrje, secila me dy bashkësi
  veçorish. E para rindërton veçoritë e plota me renditje historike për
  autoritetin, kategorinë dhe metodën. E dyta përdor vlerën e parashikuar,
  lotet, ofertuesit, kohëzgjatjen e vlefshme dhe raportin e vlerave brenda
  intervalit 0,01–4,00. Vlerat e munguara zëvendësohen me medianën e
  kampionit të përshtatjes, pa shtuar tregues për mungesën. U provua edhe
  një renditje e thjeshtë sipas skajeve empirike dyanëshe të shpërndarjeve.
- Alternativat për shqyrtim përfshijnë rregullat me dhe pa pikët e dyfishta,
  vlerën e parashikuar, përbërësit e publikuar, përqendrimin historik të
  vendimeve për çiftet autoritet–furnizues me identifikues të publikuar dhe
  afatin e shkurtër krahasuar me procedura të hapura të së njëjtës kategori.
  Për përsëritjen autoritet–furnizues kërkohen një furnizues plotësisht i
  identifikuar në të gjitha vendimet e tenderit, 30 tenderë referues të
  autoritetit brenda kategorisë dhe të paktën tri raste për çiftin. Te
  kohëzgjatja përfshihen vetëm datat e vlefshme dhe skaji i poshtëm prej 5%.
- **Konkurrenca sipas grupeve të krahasueshme** përfshin vendime për tenderë
  me një ofertues të regjistruar dhe tenderë me disa ofertues ku të paktën
  95% e vlerës së vendimeve përqendrohet te një furnizues sipas rregullit
  ekzistues. Pesha rritet me rrallësinë historike të sinjalit brenda kategorisë
  dhe nënllojit të procedurës, si dhe me percentilin e vlerës së parashikuar
  brenda kategorisë. Frekuenca zbutet dhe kërkon të paktën 50 tenderë
  referues. Në mungesë të një grupi të mjaftueshëm, përdoret nënlloji i
  procedurës ose vetëm pesha bazë e sinjalit. Një variant i jep 25% të
  rezultatit renditjes së modeleve me veçoritë e pakësuara.
- U krahasuan 34 renditje dhe variante, përfshirë klasifikuesin e
  mbikëqyrur HGB të trajnuar me etiketat e rregullave, me kufij prej 50, 100 dhe 235
  tenderësh. Barazimet zgjidhen sipas vlerës së parashikuar në zbritje,
  pastaj sipas OCID-së. Për dy renditjet e rregullave u provua edhe renditja
  e barazimeve vetëm sipas OCID-së. Në vitin 2025 këto dy mënyra kishin
  vetëm 84 raste të përbashkëta ndër 235 të parat sipas rregullave të
  publikuara. Vetë pragu 0,50 përfshin 32 raste në 2024 dhe 52 në 2025.

Për një sinjal të vëzhguar, renditja sipas konkurrencës shumëzon
`0,5 + 0,5 × (1 − frekuenca)` me `0,5 + 0,5 × percentili i vlerës`.
Frekuenca e zbutur është `(rastet me sinjal + 1) / (rastet e krahasueshme + 2)`.
Renditja sipas përsëritjes llogarit sa e tejkalon pjesa e vendimeve të
autoritetit për furnizuesin pjesën e të njëjtit furnizues në kategorinë e
plotë, pas zbutjes me 20 vëzhgime referuese. Të dyja formulat përcaktojnë
përparësinë e shqyrtimit dhe pesha e tyre mbetet zgjedhje metodologjike.

Përzgjedhja sipas treguesve të matshëm të konkurrencës mbështetet në punën e
Fazekas, Tóth dhe King dhe në udhëzuesin e Open Contracting Partnership.
Studimi i Gallego dhe bashkautorëve lidh të dhënat e prokurimit me rezultate
të përcaktuara nga burime të pavarura dhe krahason renditjet me një numër të
kufizuar rastesh për shqyrtim. ADBench tregon se renditja relative e modeleve
ndryshon sipas të dhënave. Prova e skajeve empirike këtu është frymëzuar nga
ECOD dhe përdor formulë më të thjeshtë. [Fazekas, Tóth dhe King](https://research.ceu.edu/en/publications/an-objective-corruption-risk-index-using-public-procurement-data/),
[OCP](https://www.open-contracting.org/resources/red-flags-in-public-procurement-a-guide-to-using-data-to-detect-and-mitigate-risks/),
[Gallego et al.](https://pmc.ncbi.nlm.nih.gov/articles/PMC7368425/),
[ADBench](https://papers.neurips.cc/paper_files/paper/2022/hash/cf93972b116ca5268827d575f2cc226b-Abstract-Datasets_and_Benchmarks.html),
[ECOD](https://arxiv.org/abs/2201.00382)

## Prova me ndryshime të kontrolluara

Për secilën farë u përzgjodhën 256 tenderë të vitit 2025 me procedurë të
hapur, të paktën tre ofertues, një lot ose më pak, një furnizues dhe
kohëzgjatje të vlefshme. U ndryshua veçmas numri i ofertuesve në një,
mungesa e numrit të ofertuesve dhe kohëzgjatja në −14 ditë. Ndryshimet u
kryen mbi veçoritë hyrëse. Tenderët dhe dokumentet burimore u ruajtën siç
janë. Përqindjet më poshtë tregojnë sa shpesh u rrit rezultati përkatës.

| Ndryshimi | Modelet me veçoritë e plota | Modelet me veçoritë e pakësuara | Konkurrenca sipas grupeve |
|---|---:|---:|---:|
| Një ofertues i regjistruar | 82,8–84,4% | 50,0–55,5% | 100% |
| Mungesë e numrit të ofertuesve | 93,4–95,7% | 15,2–21,1% | 0% |
| Kohëzgjatje negative | 100% | 19,1–27,3% | 0% |

Kur mungon numri i ofertuesve, pozicioni median i modelit me veçoritë e
plota rritet me 34,6–38,9 pikë percentili. Me veçoritë e pakësuara bie me
3,5–5,4 pikë percentili. Të dyja provat ndryshojnë njëkohësisht përbërjen e
veçorive dhe trajtimin e mungesave, prandaj rezultati vlen për konfigurimet
e plota të krahasuara. Për renditjen sipas konkurrencës, një ofertues i
regjistruar është kriter i shprehur për përfshirje.

## Përbërja e 235 rasteve të para në 2025

| Renditja | Një ofertues | Përqendrim me ≥2 ofertues | Pa vendim të regjistruar | Kontroll i cilësisë i aktivizuar |
|---|---:|---:|---:|---:|
| Rregullat e publikuara, me vlerën për barazimet | 235 | 0 | 49 | 19 |
| Rregullat pa pikët e dyfishta | 235 | 0 | 55 | 19 |
| Klasifikuesi HGB, me etiketa nga rregullat | 230 | 0 | 26 | 21 |
| Rezultati i kombinuar i publikuar | 65 | 20 | 35 | 30 |
| Vlera e parashikuar | 36 | 6 | 79 | 20 |
| Konkurrenca sipas grupeve | 200 | 35 | 0 | 31 |
| Konkurrenca sipas grupeve me shtesë nga modelet | 200 | 35 | 0 | 60–62 |

Listat e rregullave dhe të konkurrencës kanë 135 raste të përbashkëta. Në
vitin 2024, renditja sipas konkurrencës sjell po ashtu 35 raste përqendrimi
me disa ofertues ndër 235 të parat, krahasuar me asnjë sipas rregullave.
Ulja e pikëve të dyfishta nuk mjafton për të përfshirë përqendrimin në
këtë kufi. Shtesa nga modelet ndryshon rastet dhe rrit numrin e kontrolleve
të cilësisë në listën e 2025, ndërsa numri i dy llojeve të sinjaleve mbetet
i njëjtë. Numrat përshkruajnë përbërjen e listave. Renditja sipas
përsëritjes autoritet–furnizues kishte 925 tenderë të përshtatshëm në 2025
dhe vetëm 11 të përbashkët me 235 të parët sipas rregullave. Renditja sipas
afatit të shkurtër kishte 244 raste të përshtatshme në 2024 dhe 176 në 2025.
Përkatësisht dy raste dhe asnjë kishin afat të regjistruar nën shtatë ditë.

Kur periudha referuese zgjerohet në 2019–2023, lista e konkurrencës mban
218 nga 235 raste në 2024 dhe 221 nga 235 në 2025. Numri i rasteve të
përqendrimit me disa ofertues ndryshon përkatësisht nga 35 në 29 dhe nga
35 në 32. Në provën me veçoritë e plota, mungesa e numrit të ofertuesve
rrit rezultatin në 98,0% të rasteve të kësaj prove shtesë.

## Çfarë mund të vërehet në raste konkrete?

- Tenderi `ocds-uhzcmx-kek-24-1824-1-1-1` ka tre ofertues dhe vlerë të
  parashikuar rreth 12,15 milionë euro. Ka dy lote e dy vendime, me vlerën
  të përqendruar te një furnizues. Ka 0,25 pikë sipas rregullave, ndërsa
  renditet i 53-ti në vitin 2024 sipas konkurrencës në grupe të krahasueshme.
  Këto fusha japin një arsye për të lexuar vendimet dhe lotet.
- Tenderi `ocds-uhzcmx-214-22-13725-1-1-5` kalon pragun e rregullave.
  D+ dokumenton shqetësime për kriteret e kualifikimit dhe diskuton
  arsyetimin e ministrisë për kërkesat e sigurisë. Përqendrimi i ofertave
  dhe përmbajtja e kritereve janë lloje të ndryshme të dhënash.
  [D+, f. 25–28](https://dplus.org/wp-content/uploads/2024/09/03-09-2024_Monitorimi-i-prokurimit-publik-ne-nivel-ministror-dhe-lokal.pdf#page=25)
- Tenderi `ocds-uhzcmx-642-20-1765-5-2-1` ka katër ofertues dhe 0 pikë
  sipas rregullave. D+ dokumenton një ofertë më të lirë të refuzuar dhe
  ngre çështje për vlerësimin. Numri i ofertuesve dhe shuma e vendimit
  në versionin e ruajtur nuk japin çmimin ose statusin e secilës ofertë.
  Lidhja e ofertave, vendimeve dhe loteve, bashkë me arsyet e refuzimit,
  do të mundësonte një tregues që i përgjigjet kësaj çështjeje.
  [D+, f. 20–21](https://dplus.org/wp-content/uploads/2022/01/Monitorimi-i-prokurimit-ne-kater-komuna-ALB.pdf#page=20),
  [Zgjerimi OCDS për ofertat](https://extensions.open-contracting.org/en/extensions/bids/)

Në të gjithë skedarin burimor me 75 710 regjistrime, asnjë regjistrim nuk
përmban hollësitë e ofertave te `bids.details` ose një kontratë te `contracts`.
Rreshtat e ofertuesve në `tender.tenderers` japin vetëm identifikues dhe emër.
Për shqyrtim sipas lotit, versioni
i ardhshëm duhet të lidhë çmimin, operatorin, statusin dhe arsyetimin e ofertës
me njoftimin, vendimin dhe korrigjimet përkatëse. Lidhja duhet të verifikohet
me numrin e prokurimit dhe identifikuesin e lotit.

### Kontrolli me dokumente të pavarura për vitet 2024–2025

Rastet u identifikuan në raporte të Zyrës Kombëtare të Auditimit dhe të D+
përpara se të kontrolloheshin renditjet. Kjo është një përzgjedhje rastesh
me dokumente, përfshirë raporte që përdorën tregues në përzgjedhjen e tyre.
Pozicionet vlejnë brenda vitit të publikimit në të dhënat gold. Viza tregon
se tenderi nuk plotëson kriteret e renditjes përkatëse.

| Tenderi (numri i prokurimit) | Çështja e dokumentuar | Rregullat | Kombinimi i publikuar | Konkurrenca | Përsëritja |
|---|---|---:|---:|---:|---:|
| Sigurimi i objekteve të MINT-it (`204-24-122-2-2-5`) | D+ ngre çështje për arsyetimin e negocimit dhe kriteret e përzgjedhjes së operatorit. [D+, f. 9–11](https://dplus.org/wp-content/uploads/2024/09/03-09-2024_Monitorimi-i-prokurimit-publik-ne-nivel-ministror-dhe-lokal.pdf#page=9) | 1 590 | 2 672 | 1 600 | — |
| Rruga Lugagji–Jabllanicë (`635-24-2732-5-2-1`) | ZKA dokumenton rritje të vlerës dhe mangësi në arsyetim. [ZKA, f. 13–14](https://zka-rks.org/cms/ReportFiles/2026_065a4f88-60e1-46fb-84b3-2a56bfe9911b.pdf#page=13) | 267 | 4 002 | 364 | — |
| Rruga Kishnicë–Bresalc (`205-24-639-5-1-1`) | D+ përshkruan kontestimin e sqarimeve të kualifikimit pas rivlerësimit. [D+, f. 14–16](https://dplus.org/wp-content/uploads/2025/08/Integriteti-ne-Prokurim-Publik_ALB.pdf#page=14) | 4 885 | 162 | — | — |
| Rrugët në Studençan (`624-25-933-5-2-1`) | ZKA evidenton refuzimin e një oferte 14 485 euro më të lirë me arsyetim që e vlerësoi të pamjaftueshëm. [ZKA, f. 19–21](https://zka-rks.org/cms/ReportFiles/2026_065a4f88-60e1-46fb-84b3-2a56bfe9911b.pdf#page=19) | 5 296 | 5 965 | — | 191 |
| Rrugët në Mushtisht (`624-25-3736-5-2-1`) | ZKA evidenton mangësi në planifikim dhe dokumentimin e vlerës së parashikuar. [ZKA, f. 12–14](https://zka-rks.org/cms/ReportFiles/2026_065a4f88-60e1-46fb-84b3-2a56bfe9911b.pdf#page=12) | 5 295 | 8 448 | — | 193 |
| Bulevardi në Gjilan (`651-25-644-5-1-1`) | D+ dokumenton kërkesa kufizuese të evidentuara nga KRPP-ja dhe ndryshime të afatit. [D+, f. 23–25](https://dplus.org/wp-content/uploads/2025/08/Integriteti-ne-Prokurim-Publik_ALB.pdf#page=23) | 3 813 | 276 | — | — |
| Mirëmbajtja e A7/A6 (`205-25-5527-2-1-1`) | ZKA dokumenton mangësi në krahasimin e ofertave. Versioni gold nuk ka vendim për këtë tender. [ZKA](https://zka-rks.org/cms/ReportFiles/2026_d2ee69ea-9711-4fd3-aa5d-623d6aad7a34.pdf#page=18) | 3 815 | 134 | — | — |

Asnjë nga këto raste nuk hyn në listën e pragut 0,50. Rezultati i kombinuar
dhe përsëritja autoritet–furnizues vendosin secili nga dy raste ndër 235 të
parat e vitit përkatës. Në rastin e mirëmbajtjes së autoudhëve, renditja
e lartë nuk mund t’i atribuohet gjetjes së mëvonshme mbi vlerësimin e ofertave.
Edhe për dy rastet në Suharekë, përsëritja e çiftit nuk shpjegon mangësitë e
gjetura nga ZKA-ja. Për krahasimin e ofertave duhen çmimet, lotet, statusi i
pranueshmërisë dhe arsyetimi i vendimit. Për analizën e afateve duhet edhe
historiku i korrigjimeve dhe pezullimeve. [Njoftimi për A7/A6](https://e-prokurimi.rks-gov.net/SPIN_PROD/application/ipn/DocumentManagement/DokumentPodaciFrm.aspx?id=4068186)

Në Studençan, njoftimi B08 shënon shtatë oferta dhe vlerë prej 76 737,50
eurosh për ofertën e përzgjedhur, që përputhet me çmimin më të ulët ndër
ofertat e cilësuara si të përgjegjshme. Oferta më e lirë dhe arsyetimi i
refuzimit dokumentohen në raportin e ZKA-së, ku është përfshirë edhe
kundërshtimi i komunës. Prandaj njoftimi për dhënien e kontratës ndihmon
në verifikimin e vlerës dhe konkurrencës. Hapja e shtojcës B58 nga portali
kërkoi identifikim. Për shqyrtimin e refuzimit duhen dokumentet e
vlerësimit. [B08](https://e-prokurimi.rks-gov.net/SPIN_PROD/APPLICATION/IPN/DocumentManagement/DokumentPodaciFrm.aspx?id=3592254),
[ZKA, f. 19–21 dhe 30–31](https://zka-rks.org/cms/ReportFiles/2026_065a4f88-60e1-46fb-84b3-2a56bfe9911b.pdf#page=19)

## Kampioni paraprak për rregullat dhe konkurrencën

Për krahasimin e barabartë në 2025, kampioni përfshin nga 30 tenderë të
zgjedhur rastësisht nga secili prej katër grupeve. Grupet përmbajnë 135
raste të përbashkëta, 100 vetëm në listën e rregullave, 100 vetëm në listën
sipas konkurrencës dhe 8 721 jashtë të dyja listave. Skedari `reviewer.csv`
përmban OCID-të, lidhjet burimore dhe fushat për shqyrtim. Skedarët
`membership.csv` dhe `study.json` mbahen veçmas deri sa të përfundojë
shqyrtimi. Nga 120 lidhje të kampionit, 108 kanë format të vlefshëm dhe
12 kanë vlera të pavlefshme në burim. Vlefshmëria e formatit nuk tregon
se dokumenti është i qasshëm ose i mjaftueshëm për shqyrtim.

Në një provë paraprake me gjashtë rreshtat e parë, u hapën të gjashtë
faqet e njoftimeve dhe u lexuan të gjashtë njoftimet B08 për dhënien e
kontratës. Te njëri prej tyre, shuma 7,49 euro ishte në fushën e vlerës
totale kundrejt vlerës së parashikuar prej 300 000 eurosh. Njësia duhet
të verifikohet në listën e çmimeve. Një rast ishte parë gjatë kontrollit
teknik, përpara provës paraprake. Arsyetimet e plota të vendimeve duhen
shqyrtuar më tej dhe fushat për vlerësimin e rasteve mbeten të paplotësuara.

Për secilin rast, shqyrtuesi shënon nëse dokumentet mbështesin një çështje
konkrete, bashkë me burimin dhe arsyen. Rastet e paqarta, dokumentet e
paarritshme dhe rastet e pashqyrtuara raportohen veçmas. Shkalla e rasteve
me çështje të mbështetur në secilën listë vlerësohet duke peshuar çdo grup
sipas madhësisë në popullatë. Për dallimin ndërmjet listave, grupi i
përbashkët anulohet. Përdorni intervale pasigurie sipas kampionimit të
shtresuar dhe përsëritni vlerësimin duke trajtuar rastet e pazgjidhura si
kufij të poshtëm dhe të sipërm. Kampioni me 30 raste për grup është pikënisje
për të vlerësuar edhe qasjen në dokumente. [Shang et al.](https://proceedings.mlr.press/v206/shang23a.html),
[Protokolli i shqyrtimit](manual_audit_protocol.md)

## Zbatimi dhe riprodhimi

Paneli jep qasje të pavarur në sinjalet që shtojnë pikë, sinjalet e zgjedhura,
kontrollet e cilësisë dhe përputhjen ndërmjet modeleve. Në detajet e një
tenderi shënohet edhe nëse plotëson pragun fillestar. Prova e ndërfaqes
konfirmon se zgjedhja e sinjalit për afat shumë të shkurtër nxjerr 41 tenderë,
përfshirë tenderë me zero pikë sipas rregullave. Konkurrenca sipas grupeve të
krahasueshme është alternativa e propozuar për shqyrtimin me dokumente.
Rezultatet eksperimentale ruhen veçmas nga skedarët e publikimit.

Komandat ekzekutohen nga rrënja e projektit, pasi të përgatitet mjedisi
dhe të rikthehen të dhënat sipas README-së.

```bash
.venv/bin/python scripts/compare_review_rankings.py --seed 7 --output review-study/seed-7
.venv/bin/python scripts/compare_review_rankings.py --seed 19 --output review-study/seed-19
.venv/bin/python scripts/compare_review_rankings.py \
  --seed 7 --reference-start-year 2019 --output review-study/reference-2019
.venv/bin/python scripts/build_blind_review.py \
  --rankings review-study/seed-7/rankings-2025.csv \
  --baseline published_rules --candidate peer_competition \
  --budget 235 --per-stratum 30 --seed 7 --output review-study/blind-review
```

`summary.json` përmban gjurmët SHA-256 të hyrjeve, numrin e tenderëve sipas
viteve, përbërjen e çdo liste, rezultatet e provave të kontrolluara dhe
renditjet e rasteve të dokumentuara. `rankings-2024.csv` dhe
`rankings-2025.csv` përmbajnë pozicionet për secilin tender. Një pozicion
i zbrazët tregon se tenderi nuk plotëson kriteret për renditjen përkatëse.

## Rivlerësimi i zgjedhjes së modeleve dhe i kombinimit

Versioni i publikuar kombinon One-Class SVM, Isolation Forest, HBOS dhe
kNN. Modelet mbulojnë disa mënyra për të matur pazakontësinë, përkatësisht
kufirin e mësuar, izolimin me pemë, rrallësinë sipas histogrameve dhe
largësinë nga fqinjët. Zgjedhja fillestare përdori përputhjen me rregullat,
qëndrueshmërinë e renditjes dhe ndjeshmërinë ndaj farës. Këto matje
përshkruajnë sjelljen statistikore dhe përputhjen me treguesit e projektit.

Rivlerësimi shton Isolation Forest me parametrat standardë në të dyja
bashkësitë e veçorive dhe pikët e përparësisë së tanishme. Për secilën
bashkësi u provuan të 255 nënbashkësitë jo të zbrazëta të tetë modeleve.
Për çdo nënbashkësi u llogarit mesatarja e pozicioneve të secilit model
brenda vitit, me peshë të barabartë. Kombinimet e kalibruara në periudhën
referuese u krahasuan veçmas. Prova përdor të njëjtat tri përsëritje dhe
kufij prej 50, 100 dhe 235 rastesh për vit.

| Renditja | Bashkësia e veçorive | Raste të përbashkëta ndër 235 të parat në 2025, farat 7 dhe 19 | Jaccard |
|---|---|---:|---:|
| Isolation Forest me parametrat standardë | E plotë | 184 | 0,64 |
| Katër modelet e zgjedhura, kalibrim historik | E plotë | 222 | 0,90 |
| Isolation Forest me parametrat standardë | E pakësuar | 204 | 0,77 |
| Katër modelet e zgjedhura, kalibrim historik | E pakësuar | 227 | 0,93 |
| Katër modelet e zgjedhura, mesatarja e pozicioneve | E plotë | 221 | 0,89 |
| Tetë modelet, mesatarja e pozicioneve | E plotë | 180 | 0,62 |

Qëndrueshmëria është më e lartë për kombinimin e përzgjedhur në këtë provë.
Ndërkohë, dy modele mund të sjellin të njëjtat raste në krye, edhe kur
radhitja e përgjithshme ndryshon. Te rezultatet e publikuara për 2025,
kNN dhe One-Class SVM kanë korrelacion Spearman 0,058, por ndajnë 191
nga 235 tenderët e parë. Isolation Forest dhe HBOS ndajnë 166 raste.
Përputhja e votave duhet të lexohet duke pasur parasysh këtë mbivendosje.

| Renditja | Raste të dokumentuara ndër 235 të parat e vitit, në tri përsëritjet |
|---|---:|
| Kombinimi i publikuar | 2 nga 7 |
| Katër modelet, kalibrim historik me veçoritë e plota | 0–2 nga 7 |
| Isolation Forest standard, veçoritë e plota | 1 nga 7 |
| Katër modelet, kalibrim historik me veçoritë e pakësuara | 2 nga 7 |
| Isolation Forest standard, veçoritë e pakësuara | 2 nga 7 |
| Skajet empirike | 3 nga 7 |
| Përsëritja autoritet–furnizues | 2 nga 7, dy raste të tjera |
| Përparësia sipas afatit, vlerës dhe konkurrencës | 1 nga 7 |

Me veçoritë e pakësuara, modeli i vetëm dhe kombinimi gjejnë të njëjtat
dy raste. Asnjë nga kombinimet me mesatare të pozicioneve nuk gjeti tri
raste në të tria përsëritjet. Kampioni i dokumentuar është i vogël dhe
i përzgjedhur për kontroll të rasteve. Për matjen e saktësisë duhen raste
pozitive dhe negative të gjykuara në mënyrë të pavarur.

Kombinimi me katër modele mbetet pjesë e demonstrimit dhe e studimit të
riprodhueshëm. Për shqyrtim, lista sipas fakteve të vëzhguara mbetet
zgjedhja kryesore. Shqyrtimi i verbër më poshtë krahason kombinimin me
Isolation Forest, me të njëjtat veçori, periudhë reference dhe buxhet
shqyrtimi. [Aggarwal dhe Sathe](https://www.kdd.org/exploration_files/Article4.pdf) ·
[Rayana dhe Akoglu](https://doi.org/10.1145/2890508) ·
[Ma et al.](https://kdd.org/exploration_files/p19-InternalEvaluationOD_Ma2023.pdf)

Pas tri ekzekutimeve të `compare_review_rankings.py` më sipër, komandat
e mëposhtme ruajnë rezultatet sipas nënbashkësisë dhe kampionin e verbër.

```bash
.venv/bin/python scripts/evaluate_model_combinations.py \
  --results review-study --output review-study/combinations
.venv/bin/python scripts/build_blind_review.py \
  --rankings review-study/seed-7/rankings-2025.csv \
  --baseline historical_full_iso_default --candidate historical_full_ensemble \
  --budget 235 --per-stratum 30 --seed 7 --output review-study/blind-model-review
```

## Shqyrtimi i verbër i dokumenteve

Nga 9 056 tenderë të vitit 2025 u shqyrtuan 120 tenderë, nga 30 të zgjedhur
rastësisht prej secilës shtresë. Çdo renditje përzgjodhi 235 tenderë duke
përdorur veçoritë e plota dhe periudhën referuese 2022–2023. Gjatë
shqyrtimit u përdorën numrat e prokurimit dhe burimet publike. Vlerësimet
e asistuara me AI u ruajtën para bashkimit me anëtarësinë në lista.
Disa vendime u kontrolluan edhe nga një shqyrtues i dytë me AI. Nuk pati
verifikim të pavarur nga një ekspert i prokurimit. Renditjet bazohen në
të dhënat e arkivuara dhe mund të përfshijnë njoftime të mëvonshme, ndaj
rezultatet përshkruajnë një kontroll retrospektiv. [Protokolli i shqyrtimit](manual_audit_protocol.md)

Kriteret e provës kërkuan një masë korrigjuese të OSHP-së për tenderin e
saktë, tejkalim të vlerës së parashikuar me të paktën 5% dhe 5 000 euro
kur shumat kishin të njëjtin fushëveprim, ose një afat përfundimtar nën
shtatë ditë në procedurë standarde të hapur. Të 13 rastet e evidentuara
mbështeten në vendime korrigjuese të OSHP-së. Për 13 raste, dokumentet e
lexuara nuk evidentuan çështje sipas këtyre kritereve. Rastet me
dokumente të paarritshme, mospërputhje ose dëshmi të pamjaftueshme
mbetën të pazgjidhura. Numri i vogël i ofertuesve nuk mjaftoi për një
gjetje. Vendimet administrative për shqyrtim të prokurimit nuk
përcaktojnë përgjegjësi penale.

| Shtresa | Gjithsej tenderë | Të shqyrtuar | Me çështje të dokumentuar | Pa çështje të evidentuar | Të pazgjidhur |
|---|---:|---:|---:|---:|---:|
| Në të dyja listat | 144 | 30 | 7 | 2 | 21 |
| Vetëm në Isolation Forest | 91 | 30 | 6 | 1 | 23 |
| Vetëm në kombinimin e katër modeleve | 91 | 30 | 0 | 6 | 24 |
| Jashtë të dyja listave | 8 730 | 30 | 0 | 4 | 26 |
| Gjithsej | 9 056 | 120 | 13 | 13 | 94 |

Gjetjet e verifikuara favorizojnë Isolation Forest në këtë kampion.
Avantazhi i secilës metodë në listën e plotë mbetet i pasigurt për shkak
të 47 rasteve të pazgjidhura në dy shtresat e veçanta. Rastet e
përbashkëta nuk ndikojnë në diferencë. Me kufij të njëkohshëm dhe
konservatorë të besimit prej 95%, të llogaritur nga shpërndarja
hipergjeometrike, dallimi ndërmjet dy listave mund të shkojë nga 90
raste më pak deri në 75 raste më shumë për kombinimin. Matja e
qëndrueshmërisë së renditjes mbetet një rezultat më vete.

Te `IL-25-1028-5-2-1`, vetëm Isolation Forest e renditi tenderin ndër
235 të parët. OSHP-ja anuloi procedurën pasi dokumentoi se kriteret e
formuluara në dosje nuk përmbusheshin nga ofertuesi i rekomanduar dhe
nga ankuesi. Te `621-25-5751-5-2-1`, jashtë të dyja listave, njoftimet
dokumentojnë një ofertë, 38 ditë deri në afatin e korrigjuar dhe
283 773,80 euro për kontratën kundrejt 290 000 eurove të parashikuara.
Këto rrethana nuk plotësuan kriteret e shqyrtuara. [OSHP 2025/0337](https://oshp.rks-gov.net/sq/ProcurementActivities/Download/2cc5400c-9781-f011-b5d5-005056ba09d5) ·
[Njoftimi i korrigjimit](https://e-prokurimi.rks-gov.net/SPIN_PROD/APPLICATION/IPN/DocumentManagement/DokumentPodaciFrm.aspx?id=3723898) ·
[Njoftimi për dhënien e kontratës](https://e-prokurimi.rks-gov.net/SPIN_PROD/APPLICATION/IPN/DocumentManagement/DokumentPodaciFrm.aspx?id=3771674)

`frozen-reviews.csv` ruan vlerësimin, arsyetimin dhe lidhjet për secilin
rast. `reviews-with-membership.csv` shton anëtarësinë në listat e
shqyrtimit. `summary.json` ruan numërimet, kufijtë dhe gjurmët SHA-256.

```bash
.venv/bin/python scripts/evaluate_review_outcomes.py blind \
  --packet review-study/blind-model-review \
  --reviews review-study/reviews/shard-1-adjudicated.csv \
            review-study/reviews/shard-2-adjudicated.csv \
            review-study/reviews/shard-3.csv \
  --output review-study/blind-model-results
```

## Kontrolli me vendime gjyqësore

Kontrolli identifikoi fillimisht rastet në burimet gjyqësore, pastaj i lidhi
me tenderët në versionin e ruajtur. U krahasuan pragu 0,50 i rregullave,
përputhja e publikuar prej së paku tri modelesh, përparësia e tanishme dhe
pozicioni ndër 235 rastet e para të secilit vit sipas rezultatit të
kombinuar. Renditja në këtë kontroll është retrospektive. Ajo përdor
rezultatet e arkivuara, që janë përllogaritur me të dhëna të përmbledhura.

### Dënime të lëna në fuqi nga Gjykata e Apelit

| Tenderi | Sjellja për të cilën gjykata dha dënim | Pozicioni vjetor | Modele që e veçuan |
|---|---|---:|---:|
| `651-21-7329-1-1-1`, materiale zyre në Gjilan | Referencë e rreme për kualifikim. Shkalla e parë jep numrin e saktë të prokurimit. Apeli e la në fuqi dënimin sipas nenit 415. [Shkalla e parë](https://gjilan.gjyqesori-rks.org/wp-content/uploads/verdicts/GJ_PKR_2023-065630_SQ.pdf#page=2) · [Apeli](https://apeli.gjyqesori-rks.org/wp-content/uploads/verdicts/AP_PAKR_2024-051079_SQ.pdf) | 1 937 | 0 |
| `657-20-5829-5-1-1`, rruga Viti–Kërbliq–Kaçanik | Mosdeklarim nën betim i një dënimi paraprak. Njoftimi dhe dokumentet gjyqësore përputhen sipas autoritetit, titullit dhe datës së dorëzimit. [Vendimi i Supremes](https://ad.rks-gov.net/media/VENDIME%20T%C3%8B%20P%C3%8BRZGJEDHURA.pdf#page=129) · [Njoftimi fillestar](https://e-prokurimi.rks-gov.net/SPIN_PROD/APPLICATION/IPN/DocumentManagement/DokumentPodaciFrm.aspx?id=1096254) | 383 | 2 |
| `657-21-1572-5-1-1`, ritenderimi i së njëjtës rrugë | I njëjti rast gjyqësor. Apeli e la në fuqi dënimin dhe Gjykata Supreme e refuzoi kërkesën për mbrojtje të ligjshmërisë. [Vendimi i Supremes](https://ad.rks-gov.net/media/VENDIME%20T%C3%8B%20P%C3%8BRZGJEDHURA.pdf#page=129) · [Njoftimi i ritenderit](https://e-prokurimi.rks-gov.net/SPIN_PROD/APPLICATION/IPN/DocumentManagement/DokumentPodaciFrm.aspx?id=1321115) | 485 | 1 |

Të tre tenderët, të lidhur me dy raste gjyqësore, ishin nën pragun e
rregullave dhe nën pragun e përparësisë së tanishme. Asnjëri nuk hyri ndër
235 rastet e para të vitit ose arriti përputhjen e tri modeleve. Për
Gjilanin kishte tre ofertues të regjistruar. Për rrugën Viti–Kërbliq–Kaçanik
kishte tetë në procedurën fillestare dhe gjashtë në ritenderim. Referenca
e kualifikimit dhe deklarata nën betim mungojnë në hyrjet e modelit. Një
kontroll i këtyre rrethanave do të kërkonte dokumentet e ofertës dhe
verifikimin e referencës ose të deklaratës kundrejt burimit përkatës.

### Kontrollet plotësuese dhe statusi i provave

Në Drelaj (`205-20-3973-5-2-1`), vendimi i shkallës së parë gjeti fajësi
sipas nenit 415 lidhur me referenca të rreme. Gjykata dokumenton edhe një
vendim të prerë të veçantë për deklarim të rremë. Statusi në apel i dënimit
sipas nenit 415 mbetet i paverifikuar. Tenderi renditej i 1 043-ti për
vitin 2020, me zero modele që e veçuan. [Aktgjykimi për Drelajn](https://prishtine.gjyqesori-rks.org/wp-content/uploads/verdicts/PR_PKR_2022-120660_SQ.pdf#page=2)

Në një gjykim tjetër të shkallës së parë, dokumentet e rreme të paraqitura
si referenca lidheshin me tri kontrata të identifikuara sipas autoritetit,
titullit dhe vlerës. `253-20-8316-2-2-1`, `328-21-1204-2-2-1` dhe
`MF201-21-1267-2-2-1` kishin nga zero modele që i veçuan dhe ishin jashtë
235 rasteve të para të viteve përkatëse. Statusi në apel mbetet i
paverifikuar. [Aktgjykimi për tri kontratat](https://prishtine.gjyqesori-rks.org/wp-content/uploads/verdicts/PR_PKR_2022-095200_SQ.pdf#page=2)

Për tenderët në Bibaj dhe Jezerc (`656-19-3136-5-1-1` dhe
`656-19-3386-5-1-1`), D+ identifikon aktgjykimin e shkallës së parë dhe
raportimi për aktgjykimin e apelit thotë se dënimi u la në fuqi. Kopja
zyrtare e apelit mbetet e paverifikuar. Të dy tenderët kishin zero pikë
sipas rregullave. Rezultati i kombinuar i renditi të 80-in dhe të 125-in
në vitin 2019, me katër dhe tri modele që i veçuan. Raste të tilla duhen
mbajtur veçmas nga rastet me dokument zyrtar të apelit. [Raporti i D+, f. 15](https://dplus.org/wp-content/uploads/2025/08/Integriteti-ne-Prokurim-Publik_ALB.pdf#page=15) · [Raportimi për apelin](https://insajderi.org/perfituesi-i-kontratave-te-majme-nen-qeverine-kurti-tentoi-ta-rikualifikonte-vepren-penale-per-mashtrim-me-tendere-por-pa-sukses/)

Këto nëntë tenderë lidhen me pesë raste gjyqësore. Tenderët e të njëjtit
rast ndajnë dëshmi dhe nuk përbëjnë vëzhgime të pavarura. Kontrolli tregon
raste konkrete që mbetën jashtë listave. Për të vlerësuar shkallën e
zbulimit do të duhej një regjistër përfaqësues me vendime të lidhura me
tenderët dhe me status të verifikuar për secilin vendim.

Për raste të ngjashme, hapi i matshëm është lidhja e dokumenteve të
kualifikimit dhe e vendimeve zyrtare me numrin e prokurimit, me datën,
burimin dhe nivelin e verifikimit. Këto raste mund të shërbejnë si prova
të mbulimit të burimeve, ndërsa vlerësimi i mëtejshëm i renditjeve kërkon
një kampion të ri dhe shqyrtim nga ekspertë të prokurimit.

`references.csv` ruan identifikuesit dhe burimet gjyqësore. Tabela
`documented-case-ranks.csv` ruan rezultatet e kontrollit për çdo tender.

```bash
.venv/bin/python scripts/evaluate_review_outcomes.py documented \
  --references review-study/court-cases/references.csv \
  --output review-study/court-case-ranks
```

## Rregullimi i modeleve dhe vlerësimi në raste të reja

Prova krahasoi 76 renditje, përfshirë 48 konfigurime të detektorëve,
pesë klasifikues të mbikëqyrur, kombinime me pesha dhe renditje bazë.
U ndryshuan madhësia e kampionit për pemë, pjesa e veçorive, numri i
pemëve, numri i intervaleve të HBOS dhe numri i fqinjëve të kNN-së.
U provuan edhe dy metoda të reja për projektin. ECOD vlerëson rrallësinë
në skajet e shpërndarjeve empirike. Vlerësimi i dendësisë me bërthamë
gausiane mat sa i rrallë është kombinimi i veçorive. Të dyja metodat
përdorin periudhën referuese për përshtatje. U përdorën tri bashkësi
veçorish, ndër to një pa të dhënat e dhënies së kontratës. Kjo bashkësi
ruan vlerën e parashikuar, lotet, ofertuesit e vëzhguar, afatin e vlefshëm
dhe pozicionin e vlerës brenda kategorisë historike. Afati dhe numri i
ofertuesve në versionin e përmbledhur mund të pasqyrojnë regjistrime të
mëvonshme. [ECOD](https://arxiv.org/abs/2201.00382) ·
[Vlerësimi i dendësisë](https://scikit-learn.org/stable/modules/generated/sklearn.neighbors.KernelDensity.html) ·
[ADBench](https://papers.neurips.cc/paper_files/paper/2022/hash/cf93972b116ca5268827d575f2cc226b-Abstract-Datasets_and_Benchmarks.html)

Për klasifikimin e mbikëqyrur u lidhën 895 tenderë me rezultate të
koduara nga Demokraci Plus dhe të disponueshme para vitit 2024. Përfshihen
610 tenderë me së paku një masë korrigjuese. Lidhja përdor numrin e
saktë të prokurimit dhe datat. Tabela e D+ mbulon kryesisht tenderë nga
vitet 2017–2020. Në provën kohore me 477 tenderë të kontestuar të vitit
2020, regresioni logjistik, përforcimi me gradient dhe Random Forest
arritën precizion mesatar (*average precision*) prej 0,670–0,683,
kundrejt 0,681 që ishte pjesa e rasteve me masë korrigjuese. Sipërfaqja
nën kurbën ROC ishte 0,447–0,479. Veçoritë përjashtuan dhënien e
kontratës, numrin e ofertuesve dhe afatet. [Databaza D+](https://oshp.dplus.org/vendimet) ·
[Gallego et al.](https://pmc.ncbi.nlm.nih.gov/articles/PMC7368425/)

Një provë plotësuese përdori të gjithë tenderët e viteve të mbuluara
nga arkivi, me masat e regjistruara si raste pozitive dhe pjesën tjetër
si raste pa etiketë të verifikuar. Te 6 614 tenderë të vitit 2020,
përforcimi me gradient nxori 55 nga 325 masat e regjistruara ndër 235
të parët. Renditja sipas vlerës së parashikuar nxori 52 dhe regresioni
logjistik 51. Këto matje përshkruajnë gjetjen e dokumenteve të
regjistruara në arkiv dhe varen nga mbulimi i tij.

Kampioni i parë prej 120 tenderësh shërbeu për zgjedhjen e parametrave.
U krahasua numri i gjetjeve të njohura ndër 50, 100 dhe 235 rastet e
para në dy përsëritje, numri i rasteve pa gjetje dhe qëndrueshmëria e
listës. Për listën me 235 raste, kombinimi i zgjedhur përdor 90% të
percentilit të Isolation Forest, të kalibruar me tenderë referues, dhe
10% të percentilit të vlerës së parashikuar brenda vitit. Në kampionin e
zhvillimit ai nxori mesatarisht 12,5 nga 13 raste të njohura, kundrejt
11,5 për Isolation Forest standard. ECOD pa veçoritë e dhënies nxori
7,5 raste të njohura ndër 100 të parat, kundrejt 5,0 për Isolation
Forest standard. Renditjet u përcaktuan para shqyrtimit të ri dhe të
120 tenderët e zhvillimit u hoqën para mbushjes së listave.
[Cawley dhe Talbot](https://jmlr.csail.mit.edu/beta/papers/v11/cawley10a.html)

Në shqyrtimin e ri u kërkuan urdhra korrigjues të publikuar nga OSHP-ja
deri më 11 nëntor 2026, për numrin e saktë të prokurimit. Një urdhër për
anulim, korrigjim ose rivlerësim plotësonte kriterin. Etiketa pozitive
kërkonte një urdhër të lexueshëm pavarësisht statusit të ankesës. Kërkimi pa rezultat
ose vendimi i lexuar pa urdhër korrigjues shënonte mungesë të gjetjes në
burimin e shqyrtuar. PDF-të e palexueshme mbetën të pazgjidhura. Dy
listat e secilës provë kishin të njëjtën madhësi dhe vlerësimet u ruajtën
para bashkimit me anëtarësinë në lista. [Regjistri zyrtar i OSHP-së](https://oshp.rks-gov.net/sq/ProcurementActivities/Search)

| Prova | Tenderë të shqyrtuar vetëm në secilën listë | Urdhra vetëm në Isolation Forest | Urdhra vetëm në alternativë | Të pazgjidhur (Isolation Forest / alternativa) |
|---|---:|---:|---:|---:|
| 2025, kombinimi 90% / 10%, 235 vende | 45 nga 45 | 3 | 7 | 0 / 2 |
| 2024, përsëritja e kombinimit 90% / 10%, 235 vende | 40 nga 40 | 0 | 1 | 3 / 18 |
| 2024, ECOD me veçoritë pa dhënie, 100 vende | 24 nga 34 | 2 | 1 | 3 / 9 |

Kombinimi solli katër urdhra të verifikuar më shumë në listën e vitit
2025. Dy rastet e pazgjidhura mund ta rrisnin diferencën në gjashtë,
brenda dokumenteve të identifikuara. Nga 40 tenderë të zgjedhur rastësisht
mes 190 rasteve të përbashkëta, 14 kishin urdhër të verifikuar. Vlerësimi
i peshuar për gjetjet e dokumentuara në 235 vendet e listës ishte 31,3%
për kombinimin dhe 29,6% për Isolation Forest. Kufijtë konservatorë prej
95% për listat e plota ishin përkatësisht 18,7–47,2% dhe 17,0–44,7%.
Këta kufij janë më të gjerë se pasiguria për dallimin, sepse rastet e
përbashkëta anulohen kur krahasohen listat. Për kombinimin, vlerësimi
i gjetjeve të dokumentuara llogaritet si `(14 / 40 × 190 + 7) / 235`.
Kjo përqindje përshkruan urdhrat korrigjues në listën e përzgjedhur.
Rastet me vendim penal u kontrolluan në një provë të veçantë.
[Kontrolli i plotë i listës](#kontrolli-i-plotë-i-listës-së-vitit-2025)
dha një vlerë të verifikuar prej 20,4%.
Për shembull, vetëm kombinimi përzgjodhi tenderin `616-25-4150-5-1-1`
për ndërtimin e liceut artistik. OSHP urdhëroi korrigjimin e dosjes dhe
zgjatjen e afatit. [Vendimi i OSHP-së 2025/0596](https://oshp.rks-gov.net/sq/ProcurementActivities/Download/1320d174-b284-f011-b5d5-005056ba09d5)

Përsëritja me të njëjtat pesha në 2024 u krye pas rezultatit të 2025-s.
Për 21 tenderë nuk u lexua dispozitivi i një vendimi të lidhur. Brenda
dokumenteve të identifikuara, dallimi i mundshëm shtrihet nga 2 urdhra
më pak deri në 19 urdhra më shumë për kombinimin. Për ECOD në vitin 2024,
intervali konservator i besimit 95% për dallimin në listën e plotë
shtrihet nga 11 raste më pak deri në 17 raste më shumë. Të tri provat
mbuluan 254 tenderë të ndryshëm dhe përdorën shqyrtim të asistuar me AI.

Një kontroll tjetër mbi 24
tenderë të kontestuar të vitit 2025 me vendime zyrtare të lexueshme dhe
jashtë kampioneve nxori dy nga 11 urdhrat me kombinimin dhe një me
Isolation Forest. ECOD dhe vlera e parashikuar gjetën nga tre. Ky
kampion i tenderëve të kontestuar ndihmon në krahasimin e rasteve dhe
ka mbulim të kufizuar të popullatës.

Kontrolli i veçantë gjyqësor ripërshtati detektorët me periudhë
referuese 2016–2018. Kombinimi 90% / 10% la jashtë 235 vendeve të para
të tre tenderët e lidhur me dënimet e lëna në fuqi në apel, në të dyja
përsëritjet. ECOD renditi tenderin fillestar të rrugës Viti–Kërbliq–Kaçanik
në vendet 89 dhe 92. Renditja vetëm sipas vlerës e kishte në vendin 59.
Gjilani dhe ritenderimi i rrugës mbetën jashtë listës së ECOD-it.
Për rastin shtesë `NP Termoskos.sha-20-7632-5-1-1`, gjykata e shkallës së
parë dokumenton përdorimin e dokumenteve të rreme me një ankesë për
prokurim. Statusi në apel mbetet i paverifikuar. [Aktgjykimi i shkallës së parë](https://prishtine.gjyqesori-rks.org/wp-content/uploads/verdicts/PR_PKR_2021-231923_SQ.pdf) ·
[Regjistri i ankesës](https://oshp.rks-gov.net/sq/ProcurementActivities/Search?ProcurementNumber=NP+Termoskos.sha-20-7632-5-1-1)

Pesha 90% / 10% ka përparësi të matur për urdhrat publikë në provën e
vitit 2025. Rezultati është retrospektiv dhe nuk mat zbulimin e
mashtrimit para vendimit. Mungesa e referencave të kualifikimit dhe e
deklaratave nën betim kufizon rastet që modelet mund t’i identifikojnë
nga fushat e përmbledhura. Vlerësimi i ardhshëm në kohë reale kërkon
versionet e dokumenteve të disponueshme në datën e renditjes.

Renditjet, numërimet dhe arsyetimet për secilin tender ruhen me gjurmë
SHA-256 në rezultatet e studimit. Komandat më poshtë riprodhojnë modelet,
zgjedhjen e peshave dhe paketën e shqyrtimit të vitit 2025. Në fund përdoret
skedari me vlerësimet e ruajtura nga shqyrtuesit.

```bash
.venv/bin/python scripts/tune_anomaly_detectors.py \
  --reference-results review-study --output review-study/detector-tuning
.venv/bin/python scripts/tune_review_supervised.py \
  --decisions review-study/oshp-labels/labels.csv --output review-study/supervised-tuning
.venv/bin/python scripts/tune_review_supervised.py \
  --track background --decisions review-study/oshp-labels/labels.csv \
  --output review-study/supervised-background-tuning
.venv/bin/python scripts/tune_review_ranking.py \
  --models review-study/detector-tuning --supervised review-study/supervised-tuning \
  --reviews review-study/blind-model-results/frozen-reviews.csv \
  --output review-study/tuning-combined
.venv/bin/python scripts/build_blind_review.py \
  --rankings review-study/tuning-combined/fresh-rankings-2025.csv \
  --baseline historical_full_iso_default --candidate iso_90_exposure_10 \
  --budget 235 --per-stratum 235 --seed 137 --comparison-only --shared-sample 40 \
  --endpoint official_corrective_action --output review-study/tuning-combined/blind-2025
.venv/bin/python scripts/evaluate_review_outcomes.py blind \
  --packet review-study/tuning-combined/blind-2025 \
  --reviews review-study/tuning-combined/blind-2025/reviewed.csv \
  --output review-study/tuning-combined/blind-2025/results
```

## Kontrolli i pragjeve për të ulur numrin e sinjalizimeve

U provua një kusht i dytë mbi listën me 235 tenderë të kombinimit 90/10.
ECOD, me veçoritë pa të dhënat e dhënies, duhej ta rendiste tenderin
ndër 470 të parët e të njëjtës popullatë. Ky kusht linte 191 tenderë
për shqyrtim dhe shtynte 44. Vlerësimet fillestare shërbyen për
zgjedhjen e kufirit. Më pas u kontrolluan pa parë renditjen të 25 rastet
e pashqyrtuara në grupin që do të shtyhej dhe 25 të zgjedhura rastësisht
nga 125 rastet e pashqyrtuara në grupin që do të mbetej. Dy nga 50 rastet
ishin shfaqur edhe në kontrollin plotësues me ankesa. Të 50 ishin jashtë
kampioneve që shërbyen për zgjedhjen dhe provën e mëparshme të listës.
[Përzgjedhja me prag](https://jmlr.org/papers/v11/el-yaniv10a.html) ·
[Vlerësimi i shtresuar](https://proceedings.mlr.press/v206/shang23a.html)

| Grupi sipas kushtit ECOD | Gjithsej | Urdhër i dokumentuar | Pa urdhër të gjetur | I pazgjidhur | Pa u shqyrtuar |
|---|---:|---:|---:|---:|---:|
| Mbeten për shqyrtim | 191 | 25 | 64 | 2 | 100 |
| Shtyhen për verifikim | 44 | 7 | 33 | 4 | 0 |

Kushti do të shtynte shtatë raste me urdhër të verifikuar. Gjashtë nga
këto u gjetën gjatë kontrollit të ri. Dallimi i vlerësuar i pjesës me
urdhra të dokumentuar është nga 22,1% në 23,6%. Intervali konservator i
besimit prej 95% për dallimin shtrihet nga −1,9 deri në +4,9 pikë
përqindjeje. Ulja e thjeshtë e listës në 210 vende do të shtynte dy nga
32 gjetjet e verifikuara dhe ulja në 200 vende do të shtynte tri. Këto
rezultate nuk mbështesin një prag më të rreptë për renditjen e modeleve.

Një kontroll më vete verifikoi shkaqet e përzgjedhjes në rregullat e
përparësisë, përfshirë afatet e korrigjuara dhe dallimet në bazën e
çmimit. [Verifikimi me njoftime zyrtare](procurement-review-foundation.md#verifikimi-i-arsyeve-për-shqyrtim)

```bash
.venv/bin/python scripts/evaluate_precision_gate.py \
  --packet review-study/precision-study/model-gate \
  --reviews review-study/precision-study/model-gate/reviewed.csv \
  --prior review-study/tuning-combined/blind-2025/frozen-reviews.csv \
  --output review-study/precision-study/model-gate/results
```

## Kontrolli i plotë i listës së vitit 2025

U shqyrtuan 150 tenderët e mbetur nga pjesa e përbashkët e dy listave.
Rezultatet u lidhën me shqyrtimet e mëparshme sipas identifikuesit të
tenderit. Kriteri ishte një urdhër i lexueshëm i OSHP-së për anulim,
korrigjim ose rivlerësim deri më 11 nëntor 2026. Vendimi i panelit u
verifikua për numrin e saktë të prokurimit. Dokumentet e palexueshme u
lanë të pazgjidhura. [Regjistri i OSHP-së](https://oshp.rks-gov.net/sq/ProcurementActivities/Search)

| Pjesa e listës | Gjithsej | Urdhër i verifikuar | Pa urdhër të gjetur | Të pazgjidhur |
|---|---:|---:|---:|---:|
| Në të dyja listat | 190 | 41 | 143 | 6 |
| Vetëm në Isolation Forest | 45 | 3 | 42 | 0 |
| Vetëm në kombinimin 90% / 10% | 45 | 7 | 36 | 2 |

Kombinimi kishte 48 tenderë me urdhër të verifikuar nga 235 (20,4%),
ndërsa Isolation Forest kishte 44 (18,7%). Nëse dokumentet e pazgjidhura do të
përmbanin urdhra të tjerë, kufijtë e sipërm do të ishin përkatësisht
23,8% dhe 21,3%. Diferenca në urdhrat e verifikuar ishte katër. Vlera e
mëparshme prej 31,3% vinte nga kampioni ku u gjetën 14 urdhra ndër 40
raste të përbashkëta. Kontrolli i 150 rasteve të mbetura gjeti 27 urdhra.

### Kufizimet e të dhënave në kohën e parashikimit

Arkivi Bronze përmban 75 710 versione të përmbledhura, nga një për çdo
tender. Te 23 nga 24 tenderët me urdhër të verifikuar në kampionin e
parë, arkivi nuk shënonte dhënie të kontratës. Te tenderët
`220/70010-25-9856-2-2-1` dhe `642-25-10855-2-1-1`, afatet e arkivuara
pasqyronin zgjatje pas vendimeve të OSHP-së. Njoftimet fillestare B05
ruajnë afatet e mëparshme. Për një provë në kohën e publikimit duhen
fushat e atij njoftimi ose një version i ruajtur deri në atë datë.
[Standardi OCDS](https://standard.open-contracting.org/latest/en/schema/merging/) ·
[B05 i tenderit të parë](https://e-prokurimi.rks-gov.net/SPIN_PROD/APPLICATION/IPN/DocumentManagement/DokumentPodaciFrm.aspx?id=3889796) ·
[B05 i tenderit të dytë](https://e-prokurimi.rks-gov.net/SPIN_PROD/APPLICATION/IPN/DocumentManagement/DokumentPodaciFrm.aspx?id=3926922)

### Provë me një model që përdor vetëm fushat e njoftimit

U përshtat një model me përforcim me gradient, duke përdorur vlerën e
parashikuar, llojin e procedurës, kategorinë, lotet dhe kontekstin historik
të prokurimeve. Rezultati nuk përdori të dhëna për dhënien, ofertuesit
ose afatet. Fushat e mbetura vijnë nga arkivi i përmbledhur dhe mund të
kenë pësuar ndryshime nga publikimi fillestar. Kampioni i ri u caktua para
leximit të vendimeve. Të dyja renditjet u kufizuan në të njëjtët 8 637
tenderë të vitit 2025, pas heqjes së rasteve nga zhvillimi dhe kontrollet
e mëparshme të OSHP-së. Secila listë kishte 235 vende.

| Pjesa e listës | Të shqyrtuar | Urdhër i verifikuar | Pa urdhër të gjetur | Të pazgjidhur |
|---|---:|---:|---:|---:|
| Në të dyja listat | 20 nga 48 | 1 | 18 | 1 |
| Vetëm në kombinimin 90% / 10% | 35 nga 187 | 6 | 28 | 1 |
| Vetëm në modelin me përforcim me gradient | 35 nga 187 | 1 | 34 | 0 |

Kampioni favorizoi kombinimin për gjetjen e urdhrave të OSHP-së. Kufijtë
konservatorë prej 95% për diferencën në listat e plota, të llogaritur si
modeli i ri minus kombinimi, shtrihen nga −72 deri në +21 urdhra. Prova
nuk dha bazë për zëvendësimin e kombinimit me modelin e ri.

### Korrigjimi i datave të dhënies

Leximi i datave në Silver dhe gjatë përpunimit ditor tani trajton
formatet ISO 8601 me saktësi të ndryshme. Të dhënat me zonë kohore
shndërrohen në UTC. Për shënimet pa zonë ruhet konventa e mëparshme e
interpretimit në UTC. Korrigjimi riktheu 8 696 data në 62 129 rreshta
të dhënies. Për vitin 2025, numri i tenderëve me datë të dhënies së parë
u rrit nga 343 në 7 140, ndërsa lista e përparësisë sipas rregullave
mbeti me 85 tenderë.

U riprodhua renditja 90% / 10% dhe u ripërshtat me datat e korrigjuara,
duke ruajtur të njëjtin kampion reference dhe të njëjtën madhësi liste.
Nga 235 vendet, 222 mbetën të përbashkëta. Kontrolli i të gjithë 248
tenderëve të dy listave gjeti të paktën një urdhër për 48 tenderë në
listën e mëparshme dhe për 50 në listën me datat e korrigjuara (21,3%).
Shtatë raste të përbashkëta dhe një rast vetëm në listën e mëparshme
mbetën të pazgjidhura. Sipas
dokumenteve të kontrolluara, përmirësimi ishte nga një deri në dy tenderë
me urdhër korrigjues. Data e rikthyer i përket regjistrimit të dhënies në
burimin OCDS dhe mund të ndryshojë nga data e vendimit në njoftimin B08.
Në dy përsëritjet e kontrollit gjyqësor, tri rastet e lidhura me dënimet
e lëna në fuqi në apel ruajtën të njëjtat pozicione, jashtë 235 vendeve.
Për riprodhim, të dhënat para korrigjimit ruhen në `prior-release`,
ndërsa renditjet për të dy versionet dhe vlerësimet e dokumenteve ruhen
te `timestamp-normalization`. Tabelat e krahasimit përmbajnë gjurmët
SHA-256 të hyrjeve.

### Ofertat e përgjegjshme në njoftimin e nënshkrimit

Nxjerrja nga njoftimi B52 ruan veçmas ofertat e pranuara dhe ofertat e
përgjegjshme për grupin e shënuar në dokument. Në ritenderimin
`657-21-1572-5-1-1` u pranuan gjashtë oferta dhe vetëm një ishte e
përgjegjshme. Ky informacion ishte publik në njoftimin e nënshkrimit.
Ai mund të ndihmojë në kontrollin e procesit të vlerësimit të ofertave.
Njoftimi nuk jep arsyet e përjashtimit dhe të dhënat përmbledhëse nuk
përmbajnë deklaratën nën betim që trajton gjykata në këtë rast.
[Njoftimi B52](https://e-prokurimi.rks-gov.net/SPIN_PROD/APPLICATION/IPN/DocumentManagement/DokumentPodaciFrm.aspx?id=1594141)

U verifikuan 75 tenderë nga kontrolli i çmimeve, secili me një lot, një
njoftim B52 dhe një çift numërimesh. Në 10 prej tyre u pranuan së paku tri
oferta dhe vetëm një ishte e përgjegjshme. Në nëntë nga këto raste dhe
në të 65 rastet e tjera nuk u gjet urdhër korrigjues. Një rast mbeti i
pazgjidhur për shkak të dokumentit të palexueshëm. Ky kontroll nuk dha
mbështetje për shtimin e pragut si rregull përparësie.

## Ritrajnimi me rezultate të dokumentuara dhe provë të re

Në raundin e 12 nëntorit 2026 u bashkuan shqyrtimet e mëparshme sipas
identifikuesit të saktë të tenderit dhe llojit të rezultatit. Inventari
përmbante 2 002 tenderë të shqyrtuar më parë. Për zhvillimin u përdorën
546 tenderë të viteve 2024–2025: 75 me urdhër korrigjues të verifikuar
dhe 471 pa urdhër të gjetur. Dyzet e dy raste të pazgjidhura u përjashtuan
nga trajnimi. Mungesa e urdhrit nuk është etiketë që vërteton mungesën e
mashtrimit. Shqyrtimet kishin përzgjedhje të ndryshme sipas renditjeve;
nuk përbëjnë kampion të rastësishëm të të gjithë prokurimit.

U korrigjua identiteti i autoritetit në veçoritë historike. Fusha
`procuring_entity_uid` kishte 19 223 vlera të ndryshme, ndërsa
`procuring_entity_id` kishte 205. Identifikuesi i publikimit e ndante
historikun e të njëjtit autoritet në shumë grupe. Moduli i ri përdor
identifikuesin e qëndrueshëm të autoritetit. Frekuencat, vlerat dhe
rezultatet e njohura historike përdorin vitet para vitit të tenderit;
historiku i dhënies kërkon edhe datë të njohur para kufirit përkatës.

U krahasuan tetë konfigurime me regresion logjistik, tekstin e titullit,
përforcim me gradient dhe CatBoost. Vlerësimi i brendshëm ndau grupet
sipas autoritetit kontraktues. CatBoost me përforcim të renditur,
250 përsëritje, thellësi katër dhe rregullim L2 prej 10 u përzgjodh
para hapjes së rezultateve të testit. Ai përdor edhe 885 tenderë të
mëparshëm me vendime të regjistruara, me peshë 0,25. Dy kundërthënie
në etiketat e të njëjtës ankesë u veçuan. Burimi historik përfshin
përmbledhjet e D+ dhe nuk ka verifikim të ri të secilit PDF.

Konfigurimi i përzgjedhur gjeti 14 rezultate ndër 29 rastet e para në
parashikimet jashtë grupit të trajnimit; renditja e mëparshme gjeti
shtatë. Këto shifra shërbyen për përzgjedhje dhe nuk raportohen si
saktësi e pavarur. Rezultati përfundimtar është mesatarja e dy
përshtatjeve me fara 7 dhe 19. Përzgjedhja e CatBoost mbështetet në
rezultatin e provës, jo në supozimin se një model më i ndërlikuar është
domosdoshmërisht më i mirë. [CatBoost, punimi metodologjik](https://proceedings.neurips.cc/paper/2018/hash/14491b756b3a51daac41c24863285549-Abstract.html)

### Kontrolli i plotë i grupit të vitit 2026

Para leximit të rezultateve u rezervuan të 575 tenderët që arkivi i
përmbledhur i vendos në vitin 2026. Listat dhe modeli u ngrinë me gjurmë
SHA-256. U krye kërkimi zyrtar për secilin tender. Në 19 raste kishte
rreshta në regjistër; dy agjentë të asistentit shqyrtuan veçmas dispozitivin,
identifikuesin dhe datën e dokumentit, pa parë pozicionet në renditje.
Ky kontroll nuk përfaqëson shqyrtim nga ekspertë njerëzorë të pavarur.
U gjetën dhjetë tenderë me urdhër
për anulim, korrigjim ose rivlerësim brenda 180 ditëve nga data e
arkivuar e fillimit. Në 565 të tjerët nuk u gjet urdhër i tillë.
Vendimet që vetëm linin në fuqi procedurën, miratonin pajtimin ose jepnin
vërejtje nuk u numëruan si rezultate pozitive të këtij kriteri.

| Numri i rasteve për shqyrtim | Renditja e mëparshme 90% / 10% | Vetëm vlera | Modeli i ri CatBoost |
|---|---:|---:|---:|
| 15 | 2 / 15 (13,3%) | 0 / 15 (0,0%) | 3 / 15 (20,0%) |
| **30, kufiri kryesor** | **2 / 30 (6,7%)** | **3 / 30 (10,0%)** | **4 / 30 (13,3%)** |
| 60 | 2 / 60 (3,3%) | 5 / 60 (8,3%) | 6 / 60 (10,0%) |

Me 30 vende, modeli i ri përfshiu katër nga dhjetë urdhrat e gjetur në
këtë grup, kundrejt dy nga renditja e mëparshme. Numri i vogël i
rezultateve pozitive kufizon përgjithësimin. Protokolli fillestar përdori
ditët kalendarike UTC; kontrolli shtesë sipas zonës së publikimit
UTC+01:00 dha të njëjtat etiketa dhe rezultate. Disa identifikues i
përkasin procedurave më të vjetra, ndonëse data e përmbledhur është e
vitit 2026; ky është grup sipas arkivit, jo rindërtim i publikimeve
fillestare. Rezultati i mëparshëm 21,3% për listën e 2025 nuk krahasohet
drejtpërdrejt me këtë përqindje, pasi ndryshojnë grupi, kufiri dhe
periudha e ndjekjes.

### Provë konfirmuese me tenderë të papërdorur të vitit 2025

Pas provës së parë modeli mbeti i pandryshuar. Nga 9 056 tenderët e
grupit të vitit 2025 u përjashtuan 685 që ishin përdorur për zhvillim,
trajnim ose shqyrtim të mëparshëm. Nga 8 371 të mbeturit u ngrinë
100 vendet e para të secilës prej tri renditjeve. Bashkimi përmbante
282 tenderë të ndryshëm. U kërkua secili tender në regjistrin zyrtar;
94 kishin dokumente të lidhura, ndërsa 188 kërkime përfunduan pa
rezultat të saktë. Shqyrtimi i dokumenteve u nda ndërmjet tre agjentëve
të asistentit, pa u treguar renditja ose përkatësia në listë.

| Metoda | Urdhra të verifikuar ndër 100 | Raste të pazgjidhura | Përqindja e verifikuar | Kufijtë nga rastet e pazgjidhura |
|---|---:|---:|---:|---:|
| Renditja e mëparshme 90% / 10% | 16 | 0 | 16% | 16–16% |
| Vetëm vlera | 5 | 5 | 5% | 5–10% |
| Modeli i ri CatBoost | 16 | 14 | 16% | 16–30% |

Në bashkimin e listave u verifikuan 34 tenderë me urdhër korrigjues,
229 pa urdhër të gjetur dhe 19 të pazgjidhur. Rastet me dokumente të
padisponueshme nuk u numëruan si rezultate negative. Kufiri 30% për
CatBoost do të kërkonte që të 14 rastet e pazgjidhura të kishin urdhër
korrigjues; ai nuk është vlerësim i pritshëm dhe as interval besimi.
Kufijtë përshkruajnë vetëm paqartësinë nga dokumentet që mungojnë.

Pas kontrollit fillestar u kërkuan kopje alternative për të 20 rastet
e pazgjidhura. Një vendim u rikuperua: `701-25-1774-2-1-5`, i datës
22 maj 2025, me shfuqizim të kontratës së nënshkruar. Dokumenti i plotë
i OSHP-së gjendet në një kopje të publikuar nga Insajderi; numri, data
dhe identiteti përputhen me regjistrin zyrtar. Kopja në serverin e OSHP-së
mbetet e padisponueshme, prandaj nuk mund të krahasohen gjurmët e skedarëve.
Ky rast i përket listës sipas vlerës: rezultati i saj u rrit nga katër
në pesë. Rezultatet para rikuperimit ruhen veçmas; dy renditjet e tjera
nuk ndryshuan. [Kopja e vendimit](https://insajderi.org/wp-content/uploads/2025/07/Vendimi_2025-0230.pdf)

Kjo provë më e madhe **nuk vërteton përmirësim** kundrejt renditjes së
mëparshme: numri i urdhrave të verifikuar është i barabartë. Rezultati
më i mirë i provës së vogël të vitit 2026 nuk mjafton për ta zëvendësuar
automatikisht renditjen në përdorim. Nuk u ndryshuan peshat ose modeli
pas hapjes së këtyre rezultateve. Meqë u shqyrtua vetëm bashkimi i
listave, nuk mund të llogaritet ndjeshmëria ndaj të gjithë urdhrave në
8 371 tenderët e disponueshëm, as ndaj të gjithë mashtrimit në popullatë.

### Kufiri i interpretimit dhe riprodhimi

Kjo është renditje retrospektive për gjetjen e rasteve me urdhra të
dokumentuar. Veçoritë e tenderit përfshijnë gjendjen e dhënies dhe
kohëzgjatjen deri te dhënia; ato mund të pasqyrojnë ndryshime pas
urdhrit korrigjues. Edhe etiketat e zhvillimit u mblodhën deri në nëntor
2026. Ndarja e tenderëve të testit nuk e bën këtë provë parashikim të
kryer në janar 2026. Nuk vlerësohet probabiliteti i mashtrimit dhe
nuk provohet mungesa e shkeljes te rastet pa urdhër të gjetur.

Moduli `procurement_review.ranking` dhe skripti
`scripts/train_review_ranker.py` riprodhojnë modelin. Versioni i
ruajtur është te `data/models/review_ranker`, ndërsa hyrjet me burimet
përkatëse janë te `data/external/review_labels`. Modeli ruhet si
alternativë eksperimentale; politika e rregullave dhe kombinimi
eksplorues në panel mbeten të dallueshëm prej tij.

```bash
python -m pip install -e '.[review-ranking]'
python scripts/train_review_ranker.py \
  --gold data/gold/tender_summary.parquet \
  --awards data/silver/awards.parquet \
  --feature-decisions data/external/review_labels/feature-decisions.csv \
  --auxiliary-decisions data/external/review_labels/auxiliary-decisions.csv \
  --development data/external/review_labels/development-outcomes.csv \
  --score-year 2026 --output /tmp/review-ranker-reproduction
```

Skripti kërkon dosje të re për rezultatet dhe nuk zëvendëson rezultatet
e ruajtura. Në riprodhimin e kontrolluar, të 575 rezultatet numerike dhe
pozicionet përputheshin saktësisht me versionin e ngrirë. Testet mbulojnë
identitetin e autoritetit, kufijtë kohorë, identifikuesit kundërthënës,
rezultatet e pazgjidhura dhe pandryshueshmërinë e grupit të vlerësimit.

Në kontrollin përshkrues të tri procedurave të lidhura me dënimet në
apel, ritenderimi `657-21-1572-5-1-1` u rendit i 177-ti në vitin e vet.
Dy procedurat e tjera mbetën jashtë 235 vendeve. Njëra prej tyre ishte
përfshirë në trajnimin ndihmës. Ky kontroll i vogël retrospektiv nuk
interpretohet si ndjeshmëri ndaj mashtrimit.

## Raundi i ri: konteksti i tregut dhe pjesëmarrja e përsëritur

Më 12 nëntor 2026 u provuan 13 konfigurime shtesë. Qëllimi ishte të
kontrollohej nëse krahasimi me procedura të ngjashme dhe historiku i
pjesëmarrjes përmirësonin përzgjedhjen. Një ofertues i vetëm nuk u trajtua
si provë shkeljeje: u ndërtuan tregues të konkurrencës në procedura të
ngjashme, sipas kategorisë, procedurës, vlerës dhe ngjashmërisë së titullit.
Arkivi nuk përmban CPV ose artikuj të mjaftueshëm për krahasim të plotë
sipas produktit. Treguesit përdorin tre vitet e mëparshme të përfunduara;
statistikat për grupe me më pak se pesë raste mbeten të papërcaktuara.

Në zhvillim u përfshinë 1 384 raste me rezultat të përcaktuar, prej tyre
119 me urdhër korrigjues; 61 raste të pazgjidhura u përjashtuan. U përdorën
edhe 885 etiketa historike me peshë më të ulët. Dy provat e mëparshme tani
ishin të dhëna zhvillimi vetëm për kandidatin e ri. Ato mbeten prova të
pavarura për modelin e mëparshëm, të cilit nuk iu ndryshuan parametrat.
Validimi në zhvillim përdori pesë ndarje sipas autoritetit kontraktues,
me dy përsëritje. Të dhënat ndihmëse të autoritetit të rezervuar gjithashtu
u hoqën nga trajnimi përkatës. Rregulli i përzgjedhjes u përcaktua para
shqyrtimit të testit: më shumë rezultate të sakta në përsëritjen më të
dobët, ndër 18 vendet e para; pastaj precizioni mesatar sipas renditjes.

| Konfigurimi | Urdhra ndër 18, përsëritja më e dobët | Precizioni mesatar i renditjes, mesatarja e përsëritjeve |
|---|---:|---:|
| CatBoost bazë, me të dhënat e zgjeruara të trajnimit | 8 | 0,288 |
| CatBoost me kontekst tregu, thellësia 4 | 8 | 0,325 |
| CatBoost me kontekst tregu, thellësia 6 | 5 | 0,315 |
| Përforcim gradienti me histograme | 4 | 0,268 |
| Regresion logjistik me tregues numerikë | 6 | 0,258 |
| Regresion logjistik me tituj dhe tregues numerikë | 6 | 0,259 |
| CatBoost me tregun, pa veçoritë e dhënies aktuale | **10** | 0,242 |
| Kombinimi treg 75% / anomali 25% | 7 | 0,313 |
| Kombinimi treg 50% / anomali 50% | 5 | 0,279 |
| Kombinimi treg 75% / vlerë 25% | 6 | 0,311 |
| CatBoost me pjesëmarrjen e përsëritur | 7 | 0,335 |
| Regresion logjistik me pjesëmarrjen e përsëritur | 7 | 0,270 |
| Kombinimi pjesëmarrje 75% / anomali 25% | 7 | 0,325 |

Këto janë rezultate për përzgjedhjen e modelit, jo vlerësime të pavarura
të performancës. Tri provat me pjesëmarrjen e përsëritur u deklaruan në
një shtesë protokolli, përpara përshtatjes së tyre dhe përpara mbledhjes
së rezultateve të testit. Të dhënat e paraqitjes së ofertuesve ekzistojnë
në 69 603 prej 75 710 regjistrimeve. Në 75 raste me një lot, të shqyrtuara
më parë, numri përputhej me ofertat e pranuara në njoftimin publik. Ky
kontroll nuk provon plotësinë e të gjithë arkivit, as identitet unik të
biznesit në çdo procedurë.

### Prova e papërdorur dhe rezultati negativ

Nga 9 056 tenderët e vitit të përmbledhur 2025 u përjashtuan 969 raste
që ishin përdorur ose njohur më parë. Nga 8 087 të mbeturit u ngrinë
100 vendet e para të katër renditjeve. U shqyrtuan të 371 tenderët e
bashkimit, me renditjet të fshehura gjatë leximit të dokumenteve. Të
275 kërkimet pa regjistrim të saktë u ruajtën veçmas; 96 raste kërkuan
shqyrtim të dokumenteve. U gjetën 37 urdhra brenda periudhës 180-ditore,
320 raste pa urdhër të gjetur dhe 14 të pazgjidhura.

| Metoda e ngrirë | Urdhra ndër 100 | Pa urdhër të gjetur | Të pazgjidhur | Kufijtë nga dokumentet që mungojnë |
|---|---:|---:|---:|---:|
| CatBoost i mëparshëm, i pandryshuar | **21** | 74 | 5 | 21–26% |
| Renditja fillestare 90% / 10% | 13 | 82 | 5 | 13–18% |
| Sipas vlerës së parashikuar | 3 | 92 | 5 | 3–8% |
| Kandidati i ri me kontekstin e tregut | 6 | 94 | 0 | 6–6% |

Kandidati i zgjedhur në zhvillim dha rezultat dukshëm më të dobët në
provën e papërdorur. **Nuk u përzgjodh për përdorim.** Parametrat nuk u
rregulluan pas hapjes së rezultateve dhe nuk u zgjodh një tjetër prej
13 konfigurimeve duke përdorur këtë test. Krahasimi nuk provon se çdo
model me kontekst tregu është i dobët; ai rrëzon përparësinë e variantit
të provuar. Përzierja e modeleve dhe shtimi i veçorive nuk japin vetvetiu
përmirësim.

CatBoost i mëparshëm gjeti tetë urdhra më shumë se renditja fillestare
në këtë grup. Edhe sikur dokumentet e pazgjidhura të favorizonin plotësisht
renditjen fillestare, diferenca në këtë grup do të ishte të paktën tri
raste. Kjo nuk është garanci për popullatën tjetër ose për parashikime të
ardhshme. Në provën e mëparshme të vitit 2025 numri i urdhrave ishte i
barabartë. Modeli vazhdon të paraqitet si alternativë eksperimentale.

Kontrolli përshkrues pas testit identifikoi një varësi të fortë nga
treguesi i kohës së kaluar në arkiv: ai merrte 43,7% të rëndësisë së
brendshme të modelit. Mediana e kësaj kohe ishte 22 dhe 31 ditë në dy
listat e zhvillimit, kundrejt 238 ditëve në listën e re. Edhe shpërndarja
e vlerave dhe e afateve të ofertimit ndryshonte. Kjo mbështet dyshimin
për ndikim të përzgjedhjes së rasteve dhe të versionit të arkivit, por
nuk provon shkakësi. Ndarja sipas autoritetit nuk i eliminoi këto efekte.
Riprodhimi i pavarur nga kodi i paketuar dha përputhje të plotë për
10 356 × 48 vlera veçorish dhe për të 8 087 rezultatet e renditjet.
Komanda e plotë dhe protokollet janë te
`data/external/review_evaluation/market2025/experiment/README.md`.

Kandidati i ri hoqi veçoritë e dhënies, çmimit dhe fituesit të procedurës
aktuale, por ende përdor të dhëna të përmbledhura dhe një tregues të
kohës së kaluar në arkiv. Prandaj as ky variant nuk përbën verifikim të
parashikimit para vendimit. Përputhja e emrit të një procedure në një
vendim përmbante gabim shkrimi në prefiksin e kompanisë; përputhja u
mbështet edhe nga numri numerik, titulli, autoriteti, ankuesi dhe regjistri.
Rasti ruhet me këtë paqartësi, bashkë me analizën më të rreptë të përputhjes.
Nëse ai trajtohet si i pazgjidhur, renditja fillestare ka 12 urdhra dhe
gjashtë raste të pazgjidhura; përfundimi krahasues nuk ndryshon. Një
kontroll shtesë i kopjeve zyrtare nuk rikuperoi dokumente të reja, ndaj
etiketat e ngrira mbetën të pandryshuara.

Hyrjet, arsyetimet për secilin tender, gjurmët e burimeve, renditjet e
plota dhe rezultatet ruhen te
`data/external/review_evaluation/market2025/`. Rillogaritja e matjeve:

```bash
python scripts/evaluate_review_census.py \
  --cohort data/external/review_evaluation/market2025/cohort.csv \
  --rankings data/external/review_evaluation/market2025/rankings.csv \
  --reviews data/external/review_evaluation/market2025/reviews.csv \
  --freeze data/external/review_evaluation/market2025/freeze.json \
  --output /tmp/vleresimi-i-ri.json
```

### Çfarë treguan dosjet gjyqësore

U shtuan gjashtë grupe rastesh nga dokumente gjyqësore parësore. Tri kanë
vendime dënuese të shkallës së parë, dy kanë vendime liruese dhe një ka
prishje të dënimeve e kthim në rigjykim. Nuk u verifikua vendim
përfundimtar në apel për tri dënimet e shtuara. Ato nuk u bashkuan me
etiketat administrative të OSHP-së dhe nuk u përdorën për rregullimin e
modelit.

| Grupi i rastit | Çfarë mund të mësohet për sistemin |
|---|---|
| Uniformat e policisë, `214-17-2601-1-1-1` | Vendimi dënon zyrtarin për zëvendësim mostrash dhe ndryshim vlerësimi. CatBoost i mëparshëm e rendit 343/3 612; kandidati i ri 2 438/3 612. Të dy mbeten jashtë 235 vendeve të para. Mekanizmi kërkon dokumente vlerësimi dhe prova për mostrat fizike. Shuma 506 216,20 euro është përfitim i synuar, jo pagesë ose dëm i realizuar. [Aktgjykimi](https://prishtine.gjyqesori-rks.org/wp-content/uploads/verdicts/PR_PKR_2019-085768_SQ.pdf) |
| Termokos, `NP Termoskos.sha-20-7632-5-1-1` | Dokumente të falsifikuara të trajnimit u përdorën në ankesë pas diskualifikimit. Rasti ishte në trajnimin ndihmës administrativ, ndaj nuk është test i pavarur. As çmimi, as numri i ofertuesve nuk e verifikojnë vërtetësinë e këtyre dokumenteve. [Aktgjykimi](https://prishtine.gjyqesori-rks.org/wp-content/uploads/verdicts/PR_PKR_2021-231923_SQ.pdf) |
| Sinjalizimi rrugor në Lipjan, `613-18-7113-5-2-1` | Tentativë mashtrimi dhe falsifikim nënshkrimi në dokument punësimi. Pas ankesës u zgjodh një kompani tjetër. Procedura mungon në arkiv: boshllëk mbulimi, jo rezultat negativ i modelit. Përfundimi ndaj ofertuesit fillestar nuk i atribuohet fituesit tjetër. [Aktgjykimi](https://prishtine.gjyqesori-rks.org/wp-content/uploads/verdicts/PR_LI_C_299_2021_SQ.pdf) |
| Rrugët në Obiliq, `OB614-19-2077-5-2-1` | Vendim lirues për zyrtarin; nuk përdoret si mashtrim i provuar ose si provë se çdo aspekt i tenderit ishte i rregullt. [Aktgjykimi](https://prishtine.gjyqesori-rks.org/wp-content/uploads/verdicts/PR_PKR_2022-062192_SQ.pdf) |
| Mirëmbajtja e rrugëve në Viti, procedurat 2019–2020 | Vendim lirues. Njoftimi i procedurës 2020 shënon 22,66 euro si vlerë kontrate dhe 840 000 euro si vlerë të parashikuar të marrëveshjes kornizë. Baza e krahasueshme e çmimit nuk vërtetohet nga njoftimi; raporti ndërmjet shumave nuk provon shpenzim real ose shkelje. Përputhja e procedurës 2019 mbetet e pasigurt. [Aktgjykimi](https://www.gjyqesori-rks.org/wp-content/uploads/verdicts/GJ_PKR_2021-145097_SQ.pdf) |
| Kontrata kornizë në Mitrovicë | Gjykata Supreme prishi dënimet dhe e ktheu çështjen për rigjykim. Numri i procedurës është i redaktuar; nuk caktohet OCID me hamendësim. [Aktgjykimi](https://supreme.gjyqesori-rks.org/wp-content/uploads/verdicts/SUP_PML_2021-222408_SQ.pdf) |

Regjistri, faqet e burimeve, historiku i vendimeve, përputhjet dhe gjurmët
SHA-256 ruhen te `data/external/review_evaluation/legal_cases/`. Renditjet
janë kontroll përshkrues retrospektiv; trajnimi përfshin vite më të vona
se procedurat. Këto pak raste të përzgjedhura nuk japin një përqindje të
besueshme të ndjeshmërisë ndaj mashtrimit.
