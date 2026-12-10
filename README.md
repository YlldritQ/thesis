# Analiza e prokurimit publik në Kosovë

Punim diplome për përpunimin e të dhënave të prokurimit publik, paraqitjen e
tyre në një panel në shqip dhe identifikimin e tenderëve që meritojnë shqyrtim
më të hollësishëm. Projekti lidh një proces të riprodhueshëm të përpunimit të të
dhënave me rregulla të shpjegueshme, krahasim modelesh dhe grafikë ndërveprues.

> **Nisja e shpejtë**
>
> 1. Nisni panelin: `.venv/bin/python -m thesis ui --headless`, pastaj hapni
>    [http://localhost:8501](http://localhost:8501). Instalimi për herë të parë
>    shpjegohet te [Hapja e panelit](#hapja-e-panelit).
> 2. Në **Ballinë**, klikoni **Shiko anomalitë →**. Hapet faqja **Anomalitë**
>    me tre hapa: zgjidhni llojin e sinjalit, zgjidhni një tender nga lista dhe
>    lexoni pse u shënua.
> 3. Për shpjegimin e faqeve lexoni [udhëzuesin e përdorimit](docs/user_guide.md),
>    dhe për kufijtë e leximit [përdorimin e përgjegjshëm](docs/responsible_use.md).

Paneli përdor një **kopje statike të të dhënave**, me rezultatet dhe modelet e
përfshira në këtë repo. Mund ta hapni pa shkarkuar të dhëna të reja dhe pa
i ritrajnuar modelet.

Airflow orkestron përpunimin ditor të burimeve. Studimi përdor versione të
ruajtura për t’i riprodhuar krahasimet e modeleve. Streamlit demonstron si
mund të shfletohen të dhënat, të shpjegohen sinjalet dhe të gjenden rastet
për shqyrtim. [Arkitektura](docs/architecture.md) · [Nisja e Airflow](docs/operations.md#airflow-and-docker)

**Vlerësimet ndihmojnë në përzgjedhjen e rasteve për shqyrtim; ato nuk janë
prova të mashtrimit ose të shkeljeve.** Synimi aktual është gjetja e tenderëve
për të cilët është regjistruar një ankesë në Organin Shqyrtues të Prokurimit
(OSHP), pavarësisht rezultatit të saj.

Demonstrimi përdor **modelin e përditësuar (v2)**: CatBoost me historikun e
operatorëve që kanë ofertuar, ankesat e tyre të mëparshme dhe tenderë të
ngjashëm të mëhershëm. Ai u përzgjodh me vlerësim kohor mbi vitet 2022–2024
sipas një protokolli të ngrirë para trajnimit dhe u konfirmua një herë në
vitin 2025 (9 049 tenderë, 723 me ankesë):

| Lista në 2025 | Analiza fillestare | Modeli i mëparshëm (v1) | Modeli i përditësuar (v2) |
|---|---:|---:|---:|
| Raste të gjetura në 3 009 tenderë | 449 | 630 | **645** |
| Raste të gjetura në 4 023 tenderë | — | 680 | **688** |
| Tenderë të nevojshëm për 680 raste (94,1%) | — | 4 019 | **3 639** |

Një tender i përzgjedhur pa ankesë (pozitiv i rremë) dhe një tender me ankesë
që mbetet jashtë përzgjedhjes (negativ i rremë) numërohen të dy si gabime.
Saktësia është pjesa e tenderëve të klasifikuar saktë: të përzgjedhur me
ankesë (pozitiv i vërtetë, TP) ose të papërzgjedhur pa ankesë. Mbulimi (ang.
recall) është pjesa e tenderëve me ankesë që gjen lista. Termat shpjegohen te
faqja **Fjalori i termave**. Pragjet e matura në 2025:

| Pragu i përzgjedhjes | Të përzgjedhur | Me ankesë (TP) | Pa ankesë (FP) | Jashtë, me ankesë (FN) | Gabime (FP + FN) | Saktësia |
|---|---:|---:|---:|---:|---:|---:|
| Asnjë tender i përzgjedhur | 0 | 0 | 0 | 723 | 723 | 92,0% |
| **Saktësia më e lartë (parazgjedhja)** | 162 | 99 | 63 | 624 | **687** | **92,4%** |
| Të paktën gjysma e listës me ankesë | 431 | 217 | 214 | 506 | 720 | 92,0% |
| Synim mbulimi 80% | 2 187 | 577 | 1 610 | 146 | 1 756 | 80,6% |
| Synim mbulimi 90% | 3 260 | 659 | 2 601 | 64 | 2 665 | 70,5% |
| Synim mbulimi 95% | 4 130 | 689 | 3 441 | 34 | 3 475 | 61,6% |

Vetëm 8% e tenderëve kanë ankesë, prandaj edhe pa asnjë përzgjedhje 92,0% e
tenderëve klasifikohen saktë. Pragu i parazgjedhur në demonstrim është ai me
numrin më të vogël të gabimeve: 61% e tenderëve të tij kanë ankesë, por 624
nga 723 ankesa mbeten jashtë. Pragu me synim mbulimi 95% përzgjedh 4 130
tenderë dhe gjen 689 nga 723 raste (95,3%), por 3 441 nga tenderët e tij janë
pa ankesë. Kush
ndërton mbi këtë model e zgjedh pragun sipas gabimit që i kushton më shumë; të
gjitha shifrat gjenden te
[pragjet e matura](data/models/review_registration_v2_operating_points.json).
Në grupin e vogël të vitit 2026 pragu me synim 95% gjen 18 nga 20 raste me
156 tenderë. Për çdo tender paneli tregon cilat veçori e ngritën ose e ulën
vlerësimin e modelit.

Kufizimet që vlejnë për të gjitha këto shifra:

- Vlerësimi është retrospektiv, mbi të dhëna të përmbledhura; nuk është provë
  me parashikime të bëra para ngjarjes.
- Viti 2025 ishte parë në raundin e modelit v1 para se të konfirmonte modelin
  v2; një grup i ri dhe i paprekur nuk u sigurua.
- Historiku i ofertuesve njihet vetëm pas hapjes së ofertave, ndërsa rreth
  një në tetë ankesa paraqitet më herët.
- Për mbulim 95% duhet ende të shqyrtohen 42–46% e tenderëve.
- Pragu me saktësinë më të lartë u caktua me vitin 2024, por u shtua pasi
  rezultatet e vitit 2025 ishin parë; për të viti 2025 nuk është provë e re.
- Mbulimi dhe saktësia maten kundrejt ankesave të regjistruara, jo kundrejt
  mashtrimit të provuar. Mungesa e ankesës nuk dëshmon se një tender nuk
  meriton shqyrtim.

[Provat, rezultatet dhe kufizimet](docs/review-ranking-experiment.md) ·
[Shpjegimi i vlerësimeve](docs/explainability.md#the-complaint-ranker-v2).
Modeli i demonstrimit lidhet me këtë kopje të të dhënave; përditësimi ditor
i Airflow nuk e ritrajnon dhe nuk publikon automatikisht rezultate të reja të
këtij modeli.

## Pyetjet kërkimore dhe kuptimi i «anomalisë»

1. A mund të kthehen të dhënat e publikuara OCDS në një bazë analitike të
   riprodhueshme dhe të kontrolluar për cilësi?
2. Çfarë renditin si të pazakontë rregullat e dukshme dhe modelet e pambikëqyrura
   kur mungojnë etiketat, dhe çfarë matin në të vërtetë këto renditje?
3. Sa mirë e gjen një model i mbikëqyrur tenderin me ankesë të regjistruar në
   OSHP, i matur me pjesën e tenderëve që duhen shqyrtuar për mbulim 80–95%?
4. A mund të shpjegohet çdo vlerësim që i shfaqet shqyrtuesit përmes veçorive dhe
   përbërësve të emërtuar?

Fjala «anomali» përdoret në kuptim operativ dhe nuk do të thotë parregullsi
e provuar. Çdo shtresë mat diçka tjetër:

| Shtresa | Çfarë do të thotë një vlerë e lartë | Si është vlerësuar |
|---|---|---|
| Rregullat | Plotësohet një kusht i dokumentuar (p.sh. një ofertues në procedurë të hapur) | Pa etiketa; llogaritet me dorë |
| Modelet e anomalive dhe pikët e kombinuara | Tenderi është statistikisht i pazakontë në këtë kopje, kryesisht për nga vlera, lotet dhe fushat që mungojnë | Pa etiketa; qëndrueshmëri; provë me ankesat (shih më poshtë) |
| Gjasa për ankesë nga sinjalet e anomalive | Sinjalet e anomalive që në vitet e mëparshme shoqëroheshin më shpesh me ankesë | Peshat mësohen nga vitet e mëparshme; precizioni mesatar (AP) 0,166 kundrejt 0,073 për formulën e publikuar dhe 0,252 për renditjen vetëm sipas vlerës |
| Modeli që përafron rregullat | Tenderi u ngjan tenderëve të sinjalizuar nga rregullat | Argument rrethor: etiketat rrjedhin nga vetë hyrjet e modelit |
| Modeli i ankesave (v1, v2) | Tenderi u ngjan tenderëve të mëparshëm me ankesë të regjistruar | I jashtëm: regjistri i OSHP-së, vlerësim kohor, një konfirmim në 2025 |

Precizioni mesatar (AP) mat sa lart në listë dalin tenderët me ankesë; vlera e
rastësisë është afër pjesës së tenderëve me ankesë (rreth 0,08). Termat e tjerë
shpjegohen te faqja **Fjalori i termave**.

Provat me ankesat tregojnë se detektorët e pambikëqyrur, kur përdorin vetëm
të dhëna që njihen para dhënies së kontratës, i renditin tenderët me ankesë
pak më mirë se rastësia. Sipas precizionit mesatar (AP), kombinimi i katër
detektorëve nuk e kalon detektorin më të mirë të vetëm, por e kalon detektorin
tipik. Kur pesha e çdo sinjali anomalie mësohet nga ankesat e viteve të
mëparshme, në 5% e parë të vitit 2025 ankesë ka 21% e tenderëve, kundrejt 8%
në të gjithë vitin. Megjithatë, renditja vetëm sipas vlerës së parashikuar gjen
më shumë (35%): ankesat bien te tenderët e mëdhenj me konkurrencë, jo te
tenderët statistikisht të pazakontë. Tenderët me një ofertues rrallë kanë
ankesë, sepse ankesën e paraqet ofertuesi që humb; kjo është pikë e verbër e
ankesës si shenjë.
[Prova me ankesat](docs/review-ranking-experiment.md#anomalitë-e-pambikëqyrura-dhe-ankesat)

Pamja **Një ofertues dhe çmim afër vlerës së parashikuar** paraqet rastet që
ankesat nuk i përfshijnë: procedura të hapura me një ofertues, ku kontrata u
dha me çmim brenda 2% të vlerës së parashikuar. Janë 830 tenderë me vlerë të
parashikuar të paktën 100 000 € (342 milionë € gjithsej), secili me
adresën e njoftimit zyrtar. Në procedurat e hapura për punë çmimi është 99,3%
e vlerës së parashikuar me një ofertues dhe 75,7% me gjashtë ose më shumë.
Rasti nuk provon shkelje dhe nuk tregon çmim të tepruar; tregon ku çmimi nuk u
krahasua me oferta të tjera. Lista është kontrolluar vetëm pjesërisht me
rezultatet e ankesave: vetëm 26 nga 54 tenderët e flamurit «Një ofertues, çmim
afër vlerës së parashikuar» që kanë ankesë kanë rezultat të njohur, prandaj
lista nuk është vlerësuar si listë.
[Një ofertues dhe çmim afër vlerës së parashikuar](docs/review-ranking-experiment.md#një-ofertues-dhe-çmim-afër-vlerës-së-parashikuar)

### A kanë sukses më shpesh ankesat e tenderëve me flamur të kuq?

Kontrolli i 1 dhjetorit 2026, i planifikuar para se të lexohej asnjë rezultat,
krahasoi ndër tenderët me ankesë në OSHP 257 tenderë me flamur të kuq me 256
tenderë pa flamur: ankesat patën sukses te 68% e tenderëve me flamur dhe te 72%
të tenderëve të krahasimit (58 nga 85 kundrejt 60 nga 83 me rezultat të njohur),
pra pa dallim të dukshëm. Rezultati ka kufij të qartë: rezultati i ankesës
dihet vetëm për 85 nga 257 tenderët me flamur (regjistri nuk ka kategori pas
2022 dhe vendimet para mesit të 2025 nuk gjenden më), me këto numra shihen
vetëm dallime rreth 20 pikë përqindjeje, dhe ankesa nuk arrin tenderët pa
ofertues që humbi, prandaj kontrolli nuk thotë asgjë për vlerën e flamujve aty
ku nuk u bë ankesë. Hollësitë janë te `data/models/flag_outcomes/manifest.json`
dhe te [CHANGELOG.md](CHANGELOG.md).

## Çfarë përmban

- **Panel me njëmbëdhjetë faqe në shqip.** Emrat e mëposhtëm janë emrat në
  menynë anësore:
  - **Ballina**: numrat kryesorë dhe butoni **Shiko anomalitë →**.
  - **Anomalitë**: rruga e udhëhequr te një tender me sinjal, në tre hapa
    (lloji i sinjalit, lista, arsyet e sinjalizimit); nëntë flamuj të kuq dhe dy
    sinjale statistikore.
  - **Sinjalet për shqyrtim (në hollësi)**: analiza e hollësishme: pikët sipas
    rregullave, pikët e kombinuara dhe modelet.
  - **Përmbledhja**: ecuria, kategoritë, procedurat dhe konkurrenca, me filtra.
  - **Kërko tenderë**: kërkim dhe të dhënat e një tenderi.
  - **Autoritetet dhe operatorët ekonomikë**: krahasim dhe profile.
  - **Komunat**: hartë dhe krahasim i 38 komunave.
  - **Si funksionon analiza**: hapat, rregullat dhe cilësia e të dhënave.
  - **Vlerësimi i modeleve**: sa mirë e gjen modeli ankesat e regjistruara.
  - **Krahasimi i modeleve**: konfigurimet e krahasuara dhe modelet e
    përzgjedhura.
  - **Fjalori i termave**: shpjegim i termave të prokurimit dhe të mësimit
    makinerik.
- **Të 38 komunat:** hartë dhe krahasim i administratave komunale sipas
  numrit dhe vlerës së tenderëve, konkurrencës, ankesave të regjistruara dhe
  popullsisë së regjistrimit të vitit 2024.
- **Përpunim nga burimi te analiza:** ruajtje e burimit, pastrim, tabela analitike
  dhe kontrolle të cilësisë së të dhënave.
- **Analizë e shpjegueshme:** 15 rregulla të dukshme, prej të cilave katër kanë
  peshë në pikët sipas rregullave; krahasim i 35 konfigurimeve të modeleve dhe
  shpjegim i përbërësve të vlerësimit fillestar për secilin tender. Për modelin
  e ankesave, kontributet SHAP të 62 veçorive në nëntë grupe shfaqen për çdo
  tender të vlerësuar.
- **Vlerësim me burim të jashtëm:** 9 533 ankesa të regjistruara deri më
  11 nëntor 2026, me identifikues dhe prova burimore; 4 685 tenderë unikë
  përputhen me të dhënat. Rastet e papërputhura dhe identitetet e paqarta
  dokumentohen veçmas.
- **Gjurmueshmëri:** skedarët e publikimit lidhin rezultatet me të dhënat,
  kodin, konfigurimin dhe mjedisin që i kanë prodhuar.

## Pamje nga paneli

Faqja **Anomalitë**: lista e tenderëve me sinjale dhe shpjegimi i tenderit të zgjedhur.

![Faqja «Anomalitë» me listën e tenderëve dhe shpjegimin e një tenderi](docs/screenshots/06-shpjegimi-i-tenderit.jpg)

Pamjet janë marrë më 6 dhjetor 2026. Sinjalet e tenderit në pamje janë arsye
për ta lexuar dosjen e tij, jo konstatim shkeljeje.
[Të tetë pamjet dhe përshkrimet e tyre](docs/screenshots/README.md).

## Të dhënat e përfshira

Burimi është [Publikimi 115 i Open Contracting Partnership](https://data.open-contracting.org/en/publication/115),
me të dhëna të Komisionit Rregullativ të Prokurimit Publik (KRPP) në formatin OCDS.

| Treguesi | Kopja e përfshirë |
|---|---:|
| Regjistrime të procedurave të prokurimit | 75 710 |
| Periudha e datave të publikimit | Mars 2016 – mars 2026 |
| Muaj me të dhëna / muaj në interval | 118 / 121 |
| Identifikues të njohur të autoriteteve kontraktuese | 205 |
| Mostra për shqyrtim manual | 150 tenderë, ende pa etiketa të plotësuara |

Ky mbulim nuk dëshmon se janë përfshirë të gjitha prokurimet në Kosovë.
Objektet `award` përfaqësojnë **vendime të regjistruara për dhënien e kontratës**.
Vlerat e shënuara në to nuk dëshmojnë se kontratat janë nënshkruar apo zbatuar,
ose se janë kryer pagesa.
Shifrat e hollësishme dhe kufizimet gjenden te [gjetjet](docs/findings.md)
dhe [metodologjia](docs/methodology.md).

## Hapja e panelit

Nevojiten Git dhe [uv](https://docs.astral.sh/uv/getting-started/installation/).
Repoja është publike dhe mund të klonohet pa llogari në GitHub. Komandat më
poshtë përdorin Python 3.11; `uv` e siguron nëse mungon. Paketa mbështet Python 3.9–3.12.

```bash
git clone https://github.com/YlldritQ/thesis.git
cd thesis
uv sync --frozen --python 3.11
gzip -dk data/raw/kosovo_ocds.jsonl.gz
uv run --no-sync python -m thesis ui --headless
```

Hapni **[http://localhost:8501](http://localhost:8501)**. Ndaleni panelin me
`Ctrl+C`. Për hapjet e ardhshme mjafton komanda e fundit, nga dosja e projektit.

Komanda `gzip` nevojitet vetëm kur `data/raw/kosovo_ocds.jsonl` mungon. Ajo
rikthen saktësisht të dhënat burimore nga arkivi i përfshirë dhe e ruan arkivin.
Skedari i zgjeruar përjashtohet nga Git për shkak të madhësisë.

Nëse projekti është tashmë i instaluar në `.venv`, mund ta nisni drejtpërdrejt:

```bash
.venv/bin/python -m thesis ui --headless
```

Hapja e parë e një faqeje mund të zgjasë deri në rreth 20 sekonda, sepse aplikacioni
kontrollon integritetin e skedarëve dhe i ngarkon të dhënat; hapjet e mëvonshme zgjasin
pak sekonda. Para një prezantimi, hapni një herë secilën faqe.
Për Docker, instalim për zhvillim dhe zgjidhje problemesh, shihni
[udhëzuesin e ekzekutimit dhe mirëmbajtjes](docs/operations.md).

## Si të filloni analizën

1. Në **Ballinë**, klikoni **Shiko anomalitë →**. Faqja **Anomalitë** ju çon
   te një tender me sinjal në tre hapa: zgjidhni llojin e sinjalit, zgjidhni
   një tender nga lista dhe lexoni pse u shënua, me lidhjen te njoftimi zyrtar.
2. Hapni faqen **Përmbledhja** dhe përdorni **Filtro të dhënat** për të zgjedhur
   periudhën, kategorinë ose autoritetin kontraktues që ju intereson. Grafikët dhe treguesit
   përditësohen sipas filtrave. **Hiq filtrat** rikthen të gjithë bashkësinë e të dhënave.
3. Te **Kërko tenderë**, gjeni një tender dhe hapni hollësitë e tij.
4. Te **Sinjalet për shqyrtim (në hollësi)**, pamja e hollësishme, lexoni arsyet e
   sinjalizimit dhe të dhënat që mungojnë para se të interpretoni vlerësimin.
   Pamja e parazgjedhur paraqet procedurat e hapura me një ofertues dhe çmim
   afër vlerës së parashikuar; modeli për rastet me ankesë dhe vlerësimi sipas
   rregullave kanë pamjet e veta.
5. Te **Komunat**, krahasoni 38 administratat komunale dhe hapni një komunë
   më nga afër.
6. Përdorni **Autoritetet dhe operatorët ekonomikë** për krahasime të përmbledhura dhe
   **Fjalori i termave** për kuptimin e termave. Kontrolloni gjithmonë periudhën
   dhe bazën e krahasimit të shënuara në faqe.

[Udhëzuesi i përdorimit](docs/user_guide.md) shpjegon faqet, filtrat dhe mënyrën
e leximit të grafikëve, me shembuj dhe kufizimet përkatëse.
Faqja **Fjalori i termave** shpjegon edhe terminologjinë e mësimit makinerik,
me referenca nga literatura universitare në shqip.

## Si është ndërtuar

```text
Burimi OCDS → bronze → silver → gold / veçoritë e tenderëve
                                            ↓
                                    krahasimi i modeleve
                                            ↓
                          vlerësimi i tenderëve dhe shpjegimi i pikëve
                                            ↓
                                      paneli Streamlit
```

| Dosja ose skedari | Përmbajtja |
|---|---|
| `src/thesis/` | Përpunimi, kontratat e të dhënave, rregullat, modelet dhe komandat |
| `streamlit_app/` | Faqet e panelit, grafikët dhe shpjegimet në shqip |
| `data/` | Burimi i kompresuar, rezultatet, modelet dhe dëshmitë e publikimit |
| `tests/` | Testet e njësive, kontratave, integrimit dhe faqeve |
| `docs/` | Udhëzuesit, metodologjia, arkitektura dhe raportet |
| `notebooks/` | Analiza eksploruese dhe shqyrtimi i cilësisë së të dhënave |
| `airflow_dags/` | Përpunimi ditor i burimeve dhe publikimi i përparësive për shqyrtim |
| `uv.lock` | Varësitë e fiksuara për instalim; përdoret edhe në CI dhe Docker |
| `requirements-lock.txt` | Regjistrimi i mjedisit të përdorur për publikimin e audituar |

Të dhënat dhe modelet kanë skedarë shoqërues që kontrollohen së bashku.
[Udhëzuesi i të dhënave](data/README.md) shpjegon çfarë duhet ruajtur dhe çfarë
mund të rigjenerohet. `make clean` heq vetëm skedarët e përkohshëm të zhvillimit.

## Zhvillimi dhe rindërtimi

[CONTRIBUTING.md](CONTRIBUTING.md) përmban instalimin për zhvillim dhe komandat e
testimit. [Udhëzuesi i ekzekutimit dhe mirëmbajtjes](docs/operations.md) shpjegon
veçmas hapjen e rezultateve ekzistuese dhe krijimin e një publikimi të ri.

**Mos e nisni `pipeline run` vetëm për të hapur panelin.** Kjo komandë kontrollon
burimin në internet dhe mund të shkarkojë të dhëna të reja e të rindërtojë
rezultatet. Rindërtimi i plotë përfshin krahasimin dhe trajnimin e modeleve.
Ndryshimet në kodin e përpunimit ose në varësi kërkojnë një publikim të ri;
kontrollet e riprodhueshmërisë e dallojnë këtë nga shikimi i rezultateve në një
mjedis tjetër të përputhshëm.

## Dokumentacioni

Nisni nga [indeksi i dokumentacionit](docs/README.md). Dokumentet kryesore janë:

- [Udhëzuesi i përdorimit](docs/user_guide.md) — përdorimi dhe interpretimi i panelit.
- [Metodologjia](docs/methodology.md) — burimi, treguesit, modelet dhe kufizimet.
- [Arkitektura](docs/architecture.md) — rrjedha dhe kontratat e publikimit.
- [Shpjegimi i pikëve](docs/explainability.md) — formulat, shpjegimi i modelit të ankesave dhe shembuj të verifikuar.
- [Krahasimi i renditjeve](docs/review-ranking-experiment.md) — protokolli, rezultatet dhe provat pa përmirësim të modelit të ankesave.
- [Udhëzuesi i ekzekutimit dhe mirëmbajtjes](docs/operations.md) — instalimi, rindërtimi dhe problemet e zakonshme.
- [Gjetjet e gjeneruara](docs/findings.md) — shifrat e lidhura me publikimin e përfshirë.
- [Rishikimi i projektit](docs/project_review_2026_09.md) — kontrollet e kryera dhe çështjet e mbetura.
- [Protokolli i shqyrtimit manual](docs/manual_audit_protocol.md) — hapat për vlerësimin e pavarur.
- [Baza e platformës për shqyrtimin e prokurimit](docs/procurement-review-foundation.md) — kriteret, dokumentet dhe përpunimi pa ndërfaqen Streamlit.
- [Përdorimi i përgjegjshëm](docs/responsible_use.md) — interpretimi dhe komunikimi i rezultateve.

## Licenca dhe burimet e të dhënave

Kodi shpërndahet sipas [licencës MIT](LICENSE). Licenca vlen vetëm për kodin.
Të dhënat janë të dhëna publike të institucioneve të Kosovës dhe mbeten nën
kushtet e burimeve të tyre:

| Burimi | Çfarë përdoret | Marrja |
|---|---|---|
| Komisioni Rregullativ i Prokurimit Publik (KRPP), [Publikimi 115 i Open Contracting Partnership](https://data.open-contracting.org/en/publication/115) | Regjistrimet OCDS të procedurave (`data/raw/kosovo_ocds.jsonl.gz`) | Kopje e prillit 2026 |
| KRPP, API-ja publike OCDS (`ocdskrpp.rks-gov.net`) dhe portali e-Prokurimi | Çmimet e ofertave dhe njoftimet për dy prova të kufizuara | 13–14 nëntor 2026 |
| Organi Shqyrtues i Prokurimit (OSHP), [regjistri publik i ankesave](https://oshp.rks-gov.net/sq/ProcurementActivities/Search) | 9 533 ankesa të regjistruara dhe dokumentet e tyre publike | Deri më 11 nëntor 2026 |
| Agjencia e Statistikave të Kosovës (ASK), [Regjistrimi i popullsisë 2024, rezultatet e para përfundimtare](https://askapi.rks-gov.net/Custom/525e04d7-4fcf-406c-81b0-ae57721ab464.pdf) | Popullsia e 38 komunave (`data/external/municipalities/`); ripërdorimi lejohet me shënimin e burimit | 14 nëntor 2026 |
| [geoBoundaries](https://www.geoboundaries.org/api/current/gbOpen/XKX/ADM2/) (gbOpen, XKX ADM2), nga OpenStreetMap © kontribuuesit e OpenStreetMap | Kufijtë e thjeshtuar të 38 komunave për hartën; skedari ruhet i pandryshuar nën licencën e vet (CC BY-SA 2.0 sipas regjistrimit të burimit) | 14 nëntor 2026 |

Për API-në, portalin dhe regjistrin nuk u gjet licencë e shprehur ose kushte
përdorimi. Dy burime të tjera u shqyrtuan dhe nuk u përdorën; arsyet gjenden
te [metodologjia](docs/methodology.md#sources-considered-and-not-used). Të dhënat përdoren për kërkim akademik, me burimin e shënuar, pa
pretendim pronësie. Referencat dokumentohen te [metodologjia](docs/methodology.md).
