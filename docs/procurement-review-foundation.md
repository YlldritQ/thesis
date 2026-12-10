# Baza e platformës për shqyrtimin e prokurimit

*Dokument teknik; nuk nevojitet për përdorimin e panelit.*

Projekti përgatit të dhënat e prokurimit, cakton përparësinë e shqyrtimit dhe
lidh rastin me dëshmitë burimore. Kjo punë kryhet në Python pa ndërfaqe
grafike. Streamlit e demonstron të njëjtën logjikë mbi versionin e ngrirë
të të dhënave të punimit. Një platformë tjetër mund ta përdorë modulin Python,
historikun në SQLite dhe skedarët e rasteve sipas OCID-së.

Renditja e fundit mëson cilët tenderë përputhen me **ankesa formale të
regjistruara në OSHP, pavarësisht përfundimit të tyre**. Kontrolli i
çmimeve dhe afateve ruan shpjegimet e veta sipas rregullave. Regjistrimi
i ankesës, sinjalizimi nga modeli dhe gjetja e një shkeljeje janë të dhëna
të ndryshme që duhet të ruhen me burimin dhe kuptimin përkatës.

## Përbërësit dhe gjurmueshmëria

| Përbërësi | Hyrja | Rezultati |
|---|---|---|
| Shtresat bronze, silver dhe gold | Publikimi OCDS dhe fushat e tij burimore | Tabela të tenderëve dhe vendimeve, me kontrolle të cilësisë dhe prejardhjes |
| `procurement_review.review_registry` | Regjistri zyrtar i ankesave deri në një datë të përcaktuar | Regjistër i plotë i verifikuar me eksportet, URL, kohë marrjeje dhe gjurmë SHA-256 |
| `scripts/prepare_review_registration.py` dhe `procurement_review.review_detection` | Regjistri i verifikuar, tenderët dhe lidhjet e dokumentuara të identitetit | Etiketa, raste të palidhura dhe mbulim i shprehur për vlerësim |
| `procurement_review.registration_ranker` | Veçori të tenderit dhe histori të viteve të mëparshme | Renditje për gjetjen e ankesave të regjistruara, me model dhe pragje të ngrira |
| `procurement_review.registration_history` | Ofertuesit e të dhënave burimore, regjistri i ankesave dhe veçoritë e modelit të mëparshëm | Renditja e përditësuar me historikun e ofertuesve dhe tenderët e ngjashëm; çdo histori përdor vetëm ngjarje para fillimit të tenderit |
| `procurement_review.evaluate_tenders` | Tenderët silver ose gold dhe vendimet silver | Pikët, përbërësit, statusi i përparësisë dhe kodet e arsyeve për çdo tender |
| `procurement_review.refresh` | Dritare datash ose numra prokurimi nga KRPP-ja dhe burimi OCP | Versione të regjistrimeve, kontrolle të burimeve dhe rezultate me gjurmë të metodës në SQLite |
| Skriptet e shqyrtimit të rasteve | OCID, njoftime, API-ja e ofertave dhe burime të pavarura | Regjistër me lidhje, krahasime, boshllëqe dhe shënime për verifikim |

### Renditja sipas ankesave të regjistruara

Kopja e ngrirë deri më 11 nëntor 2026 përmban 9 533 ankesa nga 954 faqe.
Lidhja e ankesave me të dhënat prej 75 710 tenderësh jep 7 535 ankesa të
përputhura saktë dhe shtatë të tjera të verifikuara në PDF zyrtare; ato i
përkasin 4 685 tenderëve unikë me ankesë. Për vlerësimin e 2020–2026 përdoren 57 558 tenderë me
mbulim të përcaktuar, prej të cilëve 3 806 kanë ankesë. Gjashtëmbëdhjetë
identitete të pazgjidhura përjashtohen nga etiketimi. 1 991 ankesa pa
lidhje të verifikuar me të dhënat ruhen për kontroll; nuk numërohen si
gabime të modelit. Mungesat para mbulimit të regjistrit mbeten të panjohura.
[Regjistri i OSHP-së](https://oshp.rks-gov.net/sq/ProcurementActivities/Search) ·
[Mbulimi i publikuar](../data/external/review_evaluation/registration/coverage.json)

**Modeli i përditësuar (v2).** Një raund i dytë, me protokoll të ngrirë për
ngarkesën në mbulim (ang. recall) 80–95%, shtoi historikun e operatorëve që ofertuan
(pjesëmarrjet, fitimet dhe ankesat e tyre të mëparshme), ankesat në tregjet
e tyre dhe tenderë të ngjashëm të mëhershëm. Në 2025, me të njëjtat lista
prej 2 289, 3 179 dhe 4 023 tenderësh, modeli i përditësuar gjen **585, 652
dhe 688 raste kundrejt 570, 640 dhe 680**; për të njëjtat raste i duhen
8–10% më pak sinjalizime (3 639 për 680 raste, kur modelit të mëparshëm i
duhen të paktën 4 019). Precizioni mesatar (AP) rritet nga 0,378 në 0,416. Viti 2025 ishte parë
më herët, ndaj ky është konfirmim dhe jo provë e paprekur. Për mbulim 95%
duhet ende shqyrtuar 42–46% e tenderëve: rastet e mbetura kërkojnë
dokumentet e tenderit, që të dhënat nuk i përmbajnë. Demonstrimi përdor modelin
e përditësuar dhe shfaq për çdo tender veçoritë që e ngritën ose e ulën
vlerësimin. Modeli i mëparshëm (v1), i përshkruar më poshtë, ruhet për
krahasim.
[Metoda dhe rezultatet](review-ranking-experiment.md#modeli-i-përditësuar-më-pak-sinjalizime-për-të-njëjtin-mbulim)

**Modeli i mëparshëm (v1).** Protokolli i raundit të parë krahasoi 20
konfigurime të përcaktuara para trajnimit, me 2020–2023 për trajnim dhe
2024 për përzgjedhje. Fituesi ishte CatBoost
me thellësi 6, 450 iteracione, pa pesha shtesë për klasat dhe me mesataren
e dy përshtatjeve. Konfigurimi u ritrajnua mbi 2020–2024 dhe rezultatet
e 2025–2026 u ngrinë para leximit të etiketave të testit. Nuk u shtuan
kombinime ose rregullime pas këtij kontrolli. Historiku i ankesave
përdor vetëm tenderë më të hershëm dhe ankesa të paraqitura para fillimit
të vitit të tenderit; ankesa aktuale dhe të dhënat e dhënies nuk janë hyrje.

Në 2025 ka 9 049 tenderë të përshtatshëm dhe 723 me ankesë. Me të njëjtën
listë prej 3 009 rastesh, modeli v1 gjen **630 tenderë me ankesë kundrejt
449** të kombinimit fillestar; modeli i përditësuar gjen 645. Pragu i caktuar për mbulim 95% në zhvillim jep
**680 nga 723 raste** në test, me **4 023 sinjalizime**: mbulim 94,05%,
precizion ndaj regjistrit 16,90% dhe ngarkesë 44,46%. Një listë e kufizuar
në 5% gjen 207 tenderë me ankesë ndër 453 raste, me precizion 45,70% dhe mbulim
28,63%. Këto shifra e bëjnë të dukshëm kompromisin midis ngarkesës dhe
rasteve të humbura; 94,05% nuk është saktësi e zbulimit të mashtrimit.

Kontrolli i pjesshëm i 2026 ka 575 tenderë dhe 20 me ankesë. I njëjti prag
i modelit v1 gjen 15 nga 20 me 143 sinjalizime. Renditja vetëm sipas vlerës ka AP
0,1699, më të lartë se 0,1286 e modelit. Fushat e përmbledhura mund të jenë
ndryshuar pas ankesës, dhe disa raste të 2025 ishin parë në studime të
mëparshme të projektit. Kjo është provë retrospektive e një objektivi
të përcaktuar; nuk vërteton epërsi për çdo vit ose parashikim në kohë reale.
[Metoda, krahasimet dhe kufizimet](review-ranking-experiment.md#modeli-i-mëparshëm-regjistrimi-i-një-ankese-formale)

Etiketa zero tregon mungesë përputhjeje në regjistrin e përcaktuar, jo
vërtetim të rregullsisë. Ankesat vetëm te autoriteti kontraktues, auditimet
dhe hetimet penale nuk mbulohen plotësisht nga ky burim. Numri i ofertuesve
mund të pasqyrojë edhe mundësinë që dikush të ankohet: modeli mëson
regjistrimin e ankesës dhe nuk zëvendëson leximin e dokumenteve.

Tri raste të humbura u kontrolluan pas ngrirjes së modelit. Në tenderin
e transformatorit `210-25-8078-1-2-1`, një ofertues, afati i zakonshëm
dhe dhënia nën parashikim bashkëjetojnë me një ankesë për kërkesë të
pretenduar kufizuese të përvojës. Te `205-25-6248-5-2-1` kundërshtohen
kualifikimet e stafit; te `320-25-6642-1-3-6` specifikimet dhe vlerësimi
i ofertave, pavarësisht gjashtë ofertuesve. Këto janë pretendime të
ankuesve, jo konstatime shkeljeje. Mekanizmat e pretenduar kërkojnë
dokumente që nuk përfaqësohen në veçoritë e tanishme.
[Ankesa 940/25](https://oshp.rks-gov.net/sq/ProcurementActivities/Download/5e49a673-4898-f011-b5d6-005056ba09d5#page=4) ·
[Ankesa 901/25](https://oshp.rks-gov.net/sq/ProcurementActivities/Download/9474e6f5-0092-f011-b5d6-005056ba09d5#page=4) ·
[Ankesa 817/25](https://oshp.rks-gov.net/sq/ProcurementActivities/Download/ff16c1fc-1183-f011-b5d5-005056ba09d5#page=6)

Të dhënat dhe provat publikohen te
`data/external/review_evaluation/registration/`; modeli, manifesti dhe
rezultatet te `data/models/review_registration/`.
`scripts/train_registration_ranker.py` riprodhon konfigurimin e zgjedhur
në një dosje të re dhe kontrollon gjurmët e të dhënave e të përzgjedhjes.
Demonstrimi me modelin e ngrirë jep rezultate për 75 679 tenderë me vit
të njohur; 31 mbeten të pavlerësuar. Regjistrimet jashtë periudhës së
vlerësimit dhe identitetet e pasigurta ruajnë statuset e tyre. Ky publikim
i modelit është i versionuar; DAG-u ditor më poshtë përshkruan marrjen e
burimeve dhe zbatimin e rregullave, jo ritrajnim automatik të këtij modeli.
[Komandat e riprodhimit](review-ranking-experiment.md#riprodhimi-i-vlerësimit-aktual)

### Rezultatet e kontrollit sipas rregullave

Funksioni `evaluate_tenders` ruan radhën dhe indeksin e tenderëve hyrës.
`screen_status` kthen `review`, `routine_screen`, `source_check` ose
`no_trigger`. `screen_reasons` mban kodet e shpjegimit. `recorded_award_eur`,
`comparable_award_ratio` dhe `observed_open_days` lejojnë kontroll të
veçantë të vlerave dhe afateve. Rezultati i aplikacionit mund të riprodhohet
me të njëjtat hyrje dhe parametra.

```python
import pandas as pd

from procurement_review import ReviewPolicy, evaluate_tenders

tenders = pd.read_parquet("data/silver/tenders.parquet")
awards = pd.read_parquet("data/silver/awards.parquet")
review = tenders[["ocid"]].join(evaluate_tenders(tenders, awards, policy=ReviewPolicy()))
```

## Si caktohet përparësia sipas rregullave

| Kriteri | Pikët | Kushti |
|---|---:|---|
| Një ofertues i regjistruar | 0,00 | Numri i ofertuesve ruhet si kontekst për konkurrencën. |
| Tejkalim material i vlerës së krahasueshme | 0,50 | Vlera e regjistruar sipas vendimeve tejkalon parashikimin me më shumë se 5% dhe 100 €. |
| Afat shumë i shkurtër | 0,50 | Procedurë e hapur standarde me më pak se shtatë ditë të regjistruara dhe referencë të përcaktueshme. |
| Afat i verifikuar nën referencën e përshpejtuar | 0,50 | Njoftimi zyrtar i përputhur konfirmon kohëzgjatjen deri në afatin përfundimtar. |
| Afat dukshëm nën referencën e përshpejtuar | 0,40 | Procedurë e hapur standarde me diferencë më të madhe se një ditë nga referenca, jashtë grupit nën shtatë ditë. |
| Përqendrim i vlerës me disa ofertues | 0,25 | Të paktën dy ofertues, disa lote të krahasueshme dhe të paktën 95% e vlerës së vendimeve për dhënien e kontratës te një operator ekonomik, kur vlera e parashikuar është të paktën 100 000 €. |

Pragu i përparësisë është 0,50. Vlera e lartë shërben edhe për të renditur
rastet me pikë të barabarta. Tenderi me një ofertues merr përparësi të ulët
kur vlera e krahasueshme e vendimeve nuk e tejkalon parashikimin dhe afati i
regjistruar arrin referencën e zakonshme. Numri i ofertuesve nuk përcakton
numrin e operatorëve ekonomikë të aftë për ta kryer kontratën. Verifikimi i tregut do
të kërkonte të dhëna për objektin, zonën dhe kapacitetin e operatorëve ekonomikë.

Krahasimi monetar përdor vlera pozitive në € dhe mbulim të plotë të loteve
të lidhura në mënyrë të njëkuptimshme. Secili vendim numërohet një herë edhe
kur ka disa anëtarë të grupit të operatorëve. Shumat jashtë intervalit 0,50–4,00
të vlerës së parashikuar dhe rastet me lote të palidhura kalojnë në
verifikim. Te procedurat në kuadër të kontratave publike kornizë, një shumë
mbi parashikimin kërkon edhe verifikimin e bazës së çmimit. Kur njoftimi
zyrtar jep një shumë të krahasueshme për versionin e saktë, përdoret
ajo shumë. Vlera e vendimit për dhënie nuk tregon sa është paguar.

Referencat për procedurat e hapura janë 20 ose 40 ditë për afatin e
zakonshëm dhe 10 ose 15 për afatin e përshpejtuar. Klasifikimi përdor
kategorinë dhe vlerën e parashikuar. Kufijtë për vlerë të madhe janë
125 000 € për furnizime dhe shërbime dhe 500 000 € për punë.
Afati i zbatueshëm varet nga publikimi, ndryshimet, përjashtimet dhe rregullat
e numërimit të ditëve. Për procedurën e negociuar pa publikimin e njoftimit të kontratës verifikohet
baza e përjashtimit. Kohëzgjatja e saj trajtohet veçmas nga afati i hapur.
[Ligji i konsoliduar, nenet 19 dhe 44–47](https://e-prokurimi.rks-gov.net/Home/Documents/Legislation/Ligjet/eng/PPL%20consolidated.pdf) ·
[Udhëzuesi i KRPP-së](https://e-prokurimi.rks-gov.net/HOME/Documents/Legislation/Rregulloret/eng/GUIDELINE%20No.%20002_2024%20FOR%20PUBLIC%20PROCUREMENT.pdf)

## Shqyrtimi i 235 rasteve të listës fillestare

Të 235 tenderët kanë një ofertues të regjistruar në versionin e punimit.
Për secilin u kontrolluan vlera, lotet, afati dhe qasja te burimet
e pavarura. Këto janë rezultatet e politikës paraprake mbi versionin
e ngrirë.

| Përzgjedhja | Tenderë | Arsyeja |
|---|---:|---|
| Me përparësi për shqyrtim | 8 | Tejkalim material i vlerës së krahasueshme |
| Me përparësi të ulët | 51 | Një ofertues, vlerë e krahasueshme brenda parashikimit dhe afat në ose mbi referencën e zakonshme |
| Për verifikim në burim | 176 | Afat, fushëveprim, vendim ose rrethana të procedurës që duhen kontrolluar |

Kontrollet e kombinuara japin 50 raste me përparësi të ulët të mbështetur
nga burimet e qasshme, 11 mospërputhje ndërmjet njoftimeve dhe versionit
të punimit, shtatë raste për shqyrtim të treguesve, dy raste me gjetje të
dokumentuara nga D+ ose nga Zyra Kombëtare e Auditimit (ZKA) dhe 165 raste me të dhëna të pamjaftueshme
për një përfundim. Gjetja e ZKA-së për një autoritet kontraktues lidhet me zbatimin dhe me një
ndryshim të vonshëm të kontratës. Përcaktimi i përparësisë sipas vlerës
është vëzhgim tjetër. Rastet me përparësi të ulët nuk përdoren si etiketa
negative për trajnim.

Me kufi kohor pa tolerancë dolën 15 raste me përparësi. Shtatë kishin
kohëzgjatje nga 14,41 deri në 14,53 ditë. Në njërin prej tyre, tenderin
`00220-23-4198-1-1-1`, korrigjimi B54 e zgjati afatin nga 22 në 29 maj,
ndërsa versioni i ngrirë ende ruante 22 majin. Toleranca prej një dite
i mban rastet pranë kufirit për verifikim të burimit. Ajo nuk e ndryshon
afatin e zbatueshëm. [Njoftimi B54](https://e-prokurimi.rks-gov.net/SPIN_PROD/APPLICATION/IPN/DocumentManagement/DokumentPodaciFrm.aspx?id=2468896)

Për 210 tenderë u përputh njoftimi B05 me numrin e prokurimit. Të 25 lidhjet
pa identifikues dokumenti i përkasin procedurës së negociuar pa publikimin e njoftimit të kontratës.
U verifikuan 196 lidhje B08 dhe 89 lidhje B54. U lexua njoftimi i fundit
B08 për 191 tenderë, me 455 rreshta sipas loteve. Për 98 tenderë, hapja
e shtojcës së vendimit B58 kërkoi identifikim. Për këtë arsye, qasja te një
njoftim nuk mjafton për të përfunduar shqyrtimin e një vendimi.

Kontrolli i dytë përfshiu 15 rastet e përzgjedhjes para tolerancës kohore.
Për gjashtë nga tetë rastet me përparësi aktuale, njoftimet publike
konfirmuan dallimin mes parashikimit dhe vlerës së dhënies. Dy rastet e
tjera janë procedura të negociuara me lidhje pa identifikues dokumenti.
Tre njoftime për anulim vërtetuan dy anulime lotesh dhe një anulim të
plotë. Ndarja sipas loteve është e nevojshme për krahasimin monetar.

Në 11 raste, B08 përmbante njoftim për dhënien e kontratës, ndërsa versioni
i punimit nuk kishte vendim. Për tenderin me një lot `207-23-5283-2-1-1`,
B08 regjistron dy oferta dhe 7 890 000 € si vlerë të dhënies. Versioni
i punimit regjistron një ofertues. Kjo mospërputhje kërkon pajtim të
burimeve përpara se të përdoret si sinjal i konkurrencës.
[Njoftimi B08](https://e-prokurimi.rks-gov.net/SPIN_PROD/APPLICATION/IPN/DocumentManagement/DokumentPodaciFrm.aspx?id=3123497)

Kërkesat në API për ofertat dhe vendimet u plotësuan për të 235 rastet.
Në rreshtat e kthyer, çdo tender kishte një ofertues të identifikueshëm.
Për 194 tenderë nuk u vërejt një çmim më i ulët nga një ofertues tjetër
në rreshtat e krahasueshëm. Për 41 rastet e tjera krahasimi mbeti i
papërcaktueshëm. Në 33 prej tyre API-ja nuk ktheu vendim. Njoftimi B08
me dy oferta në rastin e mësipërm tregon se numri i identiteteve në API
dhe numri i ofertave në njoftim mund të ndryshojnë. [API-ja e KRPP-së](https://ocdskrpp.rks-gov.net/Help)

API-ja zyrtare `Bid` për tenderin `624-25-933-5-2-1` të një autoriteti kontraktues dha shtatë çmime
të dorëzuara. Çmimi më i ulët ishte 62 252,90 € kundrejt vlerës së dhënë
prej 76 737,50 €. Diferenca prej 14 484,60 € përputhet me shumën
e rrumbullakosur të raportit të ZKA-së. Fushat e statusit të ofertave në
përgjigje ishin të zbrazëta. Njoftimi B08 jep kufijtë e çmimeve të ofertave
të cilësuara si të përgjegjshme. Për të kuptuar refuzimin nevojitet
arsyetimi i vlerësimit. [KRPP Bid](https://ocdskrpp.rks-gov.net/krppAPI/Bid?tenderNumber=624-25-933-5-2-1) ·
[KRPP Award](https://ocdskrpp.rks-gov.net/krppAPI/Award?tenderNumber=624-25-933-5-2-1) ·
[ZKA](https://zka-rks.org/cms/ReportFiles/2026_065a4f88-60e1-46fb-84b3-2a56bfe9911b.pdf#page=19)

Në provën paraprake mbi 75 710 tenderë, kriteret me prag 0,50 përzgjodhën
1 507 raste. Pa pikët e një ofertuesi mbetën 1 341. Me peshë 0,20 dolën
sërish 1 507. Të tria variantet mbajnë tetë raste të listës fillestare.
Pragu 0,55 me peshën 0,10 jep 600 raste. Numri i rasteve tregon
ngarkesën e shqyrtimit. Matja e saktësisë kërkon gjykime të pavarura për
raste të përzgjedhura dhe të papërzgjedhura.

Vetëm një nga shtatë rastet e dokumentuara të viteve 2024–2025 në
eksperimentin e mëparshëm kalon pragun sipas kritereve të reja.
Ky rast ka tejkalim të krahasueshëm prej 31 900,25 €.
Çështje si kriteret kufizuese, refuzimi i ofertës më të lirë dhe zbatimi
i kontratës kërkojnë dëshmi të tjera. Rezultatet e njoftimeve dhe të API-së
duhet të ruhen veç nga gjykimi përfundimtar për rastin. Për një model të
mbikëqyrur duhen gjykime të pavarura në një kampion të shtresuar, ndarje
kronologjike dhe krahasim me të njëjtin numër rastesh për shqyrtim.
[Rastet e dokumentuara](review-ranking-experiment.md) · [Protokolli](manual_audit_protocol.md)

Skriptet e kontrollit ruajnë përgjigjet e përzgjedhura, gjurmët dhe arsyet
e mospërputhjeve. Hapat e mëposhtëm prodhojnë regjistrin e 235 rasteve.
Shënimet e leximit të dytë mund të shtohen me `--notes` kur janë në
dispozicion.

```bash
.venv/bin/python scripts/check_flagged_tender_documents.py --output audit/notices --stage notices
.venv/bin/python scripts/check_flagged_tender_documents.py --output audit/notices --stage linked
.venv/bin/python scripts/check_flagged_tender_documents.py --output audit/notices --stage bodies
.venv/bin/python scripts/check_flagged_tender_documents.py --output audit/notices --stage evidence
.venv/bin/python scripts/check_flagged_official_bids.py --output audit/bids
.venv/bin/python scripts/audit_legacy_review_queue.py \
  --notices audit/notices/cases.csv --bids audit/bids/summary.csv --output audit/legacy-review
```

## Verifikimi i arsyeve për shqyrtim

Në një kampion të shtresuar prej 48 tenderësh të përzgjedhur për shqyrtim
në vitin 2025 u kontrollua arsyeja që e kishte futur secilin tender në
listë. Vlerësuesit lexuan njoftimet pa parë se cilit grup i përkiste
tenderi. Nga 38 tregues monetarë, 18 u mbështetën në njoftimet publike,
dy u hodhën poshtë nga burimi dhe për 18 baza e krahasimit mbeti e
paqarta. Nga 10 tregues për afat, tetë u konfirmuan me periudha prej
shtatë ose tetë ditësh. Për dy tenderë, B54 zgjati afatin në dhjetë
ditë dhe e hoqi arsyen fillestare për përparësi. Numërimet vlejnë për
kampionin dhe për arsyet e kontrolluara.

- Te `KRMC-25-4602-1-2-1`, B52 regjistron 148 446,57 € në fushën e
  përgjithshme, por seksioni V shpjegon se kontrata ka çmime për njësi
  dhe tavan realizimi 58 500 €, sa parashikimi. Krahasimi përdor
  tavanin e shprehur në njoftim. [Njoftimi B52](https://e-prokurimi.rks-gov.net/SPIN_PROD/APPLICATION/IPN/DocumentManagement/DokumentPodaciFrm.aspx?id=3743153) ·
  [Interpretimi i KRPP-së për nenin 54.15](https://e-prokurimi.rks-gov.net/HOME/ClanakItemNew.aspx?id=544)
- Te `208 Udheheqesi-25-5021-1-2-1`, të dhënat japin 35 388,20 €.
  Njoftimet e dhënies dhe të nënshkrimit japin 29 990 €, kundrejt
  parashikimit prej 30 000 €. Krahasimi përdor vlerën e dhënies të
  publikuar në njoftimet e përputhura. [Njoftimi B52](https://e-prokurimi.rks-gov.net/SPIN_PROD/APPLICATION/IPN/DocumentManagement/DokumentPodaciFrm.aspx?id=3745397)
- Te `208/97400-25-10015-1-2-1` dhe `645-25-5697-1-2-1`, njoftimet
  B54 e zgjatën afatin fillestar prej tetë ditësh në dhjetë ditë.
  [Njoftimi i nëntorit](https://e-prokurimi.rks-gov.net/SPIN_PROD/APPLICATION/IPN/DocumentManagement/DokumentPodaciFrm.aspx?id=3891549) ·
  [Njoftimi i korrikut](https://e-prokurimi.rks-gov.net/SPIN_PROD/APPLICATION/IPN/DocumentManagement/DokumentPodaciFrm.aspx?id=3684192)

Kontrollet e verifikuara ruhen në `verified_sources.py`. Zbatimi
kërkon përputhje të OCID-së, identifikuesit të versionit dhe vlerave ose
datave të arkivuara që u kontrolluan. Paneli tregon njoftimin burimor
pranë shpjegimit. Për versionet e reja, vlerat e reja vlerësohen sipas
rregullave të zakonshme derisa të verifikohen. Gjurmët e politikës
përfshijnë edhe skedarin e burimeve.

Në provën e parë pas rishikimit, politika përzgjodhi 1 280 nga 75 710 tenderë, kundrejt
1 507 me politikën paraprake. Në vitin 2025 lista kalon nga 127 në 110.
Katër arsyet e hedhura poshtë dalin nga lista dhe tetë afatet e shkurtra
të verifikuara mbeten. Në të gjitha të dhënat ulen 158 përparësi të
mbështetura vetëm në afatin e shkurtër të paverifikuar dhe një ofertues,
62 raste ku lloji i procedurës kërkon sqarimin e bazës së çmimit, pesë
kontrata publike kornizë të konfirmuara nga formulari B05 dhe dy
mospërputhje monetare të verifikuara. Ulja prej 227 rasteve mat
ngarkesën e listës. Për katër raste dokumentet hodhën poshtë arsyen
konkrete të përzgjedhjes. Tetë nga 14 raste në grupin e tejkalimeve të
vogla u mbështetën në njoftime, ndaj pragu monetar ruan kufirin aktual.

### Kontrolli i rasteve të mbetura për vitin 2025

Më 12 nëntor 2026 u kontrolluan 79 tenderët e mbetur me përparësi për
shqyrtim dhe pa vlerësim të mëparshëm. Të gjitha rastet kishin marrë
përparësi për shkak të një tejkalimi monetar. Në 41 raste njoftimet
mbështetën krahasimin dhe në tri e hodhën poshtë. Në 22 raste u konfirmua
kontrata publike kornizë dhe baza e çmimit mbeti për verifikim. Në 13 rastet
e tjera B52 konfirmoi shumat e regjistruara, me dëshmi të pamjaftueshme
për një krahasim të plotë të fushëveprimit. Kërkimi publik sipas numrit
të prokurimit riktheu 16 njoftimet e nënshkrimit që mungonin në lidhjet
e të dhënave. [Kërkimi i njoftimeve publike](https://e-prokurimi.rks-gov.net/SPIN_PROD/application/ipn/PreglediFrm.aspx?method=ReducedObjavljeniDokumenti)

Te `329-25-170-2-2-1`, njoftimi i nënshkrimit shënon tavanin
21 870 € për 12 muaj, përfshirë tatimet. Kjo shumë është 4,52% mbi
parashikimin 20 925 € dhe mbetet nën pragun e shqyrtimit. Në dy
raste të tjera, njoftimet B54 e ngritën vlerën e parashikuar para
nënshkrimit. Te `635-25-5831-5-2-1`, vlera 33 906,47 € krahasohet me
36 879,85 €. Te `208/90500-25-8748-1-2-1`, vlera 47 500 € krahasohet
me 52 000 €. [Njoftimi B52](https://e-prokurimi.rks-gov.net/SPIN_PROD/APPLICATION/IPN/DocumentManagement/DokumentPodaciFrm.aspx?id=3480442) ·
[Korrigjimi i tenderit 635-25-5831-5-2-1](https://e-prokurimi.rks-gov.net/SPIN_PROD/APPLICATION/IPN/DocumentManagement/DokumentPodaciFrm.aspx?id=3719991) ·
[Korrigjimi i tenderit 208/90500-25-8748-1-2-1](https://e-prokurimi.rks-gov.net/SPIN_PROD/APPLICATION/IPN/DocumentManagement/DokumentPodaciFrm.aspx?id=3843428)

Tri rastet e korrigjuara dolën nga lista e përparësisë. Të 22 rastet me
bazë çmimi të papërcaktuar kaluan për verifikim në burim. Lista kaloi
nga 110 në 85 tenderë për vitin 2025 dhe nga 1 280 në 1 255 për të gjitha
të dhënat. Kontrolli lidhet me versionet e arkivuara dhe me arsyen
konkrete të përzgjedhjes.

## Përpunimi ditor dhe ruajtja e versioneve

DAG-u `kosovo_procurement_pipeline` në Airflow orkestron këtë punë çdo ditë
në orën 07:30 sipas orës lokale. Dy degët kontrollojnë veçmas API-në e KRPP-së
dhe arkivin OCP. Kur ndryshon arkivi, Airflow ndërton shtresat bronze, silver,
gold dhe publikon përparësitë në hapa të dallueshëm. Kur arkivi vendor
i verifikuar është i njëjtë dhe politika ka ndryshuar, Airflow ripublikon
përparësitë nga shtresa gold. Versionet e arkivuara të KRPP-së vlerësohen
me politikën e tanishme edhe kur kërkesa e ditës dështon.
[Nisja dhe kontrolli i ekzekutimit](operations.md#airflow-and-docker)

Publikimi OCP 115 vazhdonte të jepte të njëjtin arkiv gjatë kontrollit të
11 nëntorit 2026. Identifikuesi HTTP, data e ndryshimit dhe gjurma SHA-256
përputheshin me të dhënat e punimit. KRPP-ja dha regjistrime më të reja
në API-në e drejtpërdrejtë. U ruajtën dhe u vlerësuan 43 OCID të ndryshme
nga dy dritare të afatit dhe një kërkim i saktë. U regjistruan edhe kërkesa
me ndërprerje në burim. [OCP 115](https://data.open-contracting.org/en/publication/115) ·
[API-ja e KRPP-së](https://ocdskrpp.rks-gov.net/Help)

```bash
.venv/bin/python -m procurement_review.refresh \
  --store ../thesis-review-study/corroboration/krpp-evidence.sqlite3 \
  --mirror-data ../thesis-review-study/corroboration/ocp-mirror
```

Shembulli i ruan të dhënat në një dosje jashtë repos, që nuk vjen me klonimin;
mund të zëvendësohet me çdo dosje të qëndrueshme (jo `/tmp`).

Komanda më sipër shërben për riprodhim lokal dhe diagnostikim. Orari i
përditshëm përcaktohet në DAG-un Airflow.

Pa përzgjedhje të posaçme, programi kërkon afatet e djeshme, të sotme dhe
të nesërme sipas orës lokale. KRPP-ja shpesh përgjigjet pas gjysmë minute
ose më shumë, prandaj programi pret çdo herë deri në 90 sekonda që KRPP-ja
të dërgojë të dhëna. Një kërkesë që dështon para ose gjatë transmetimit (pa
lidhje, skadim i kohës së pritjes, ndërprerje e transferimit) ose me gabim
të serverit bëhet edhe një herë brenda të njëjtit ekzekutim, pas një pauze
prej 20 sekondash. Kërkesa nuk përsëritet kur përgjigjja ka mbërritur, por
është refuzim, nuk mund të lexohet ose nuk i kalon kontrollet. Ekzekutimi i
përditshëm dështon vetëm kur në fund mungon dritarja e djeshme, e sotme ose
e nesërme. Pas tyre, çdo ekzekutim provon deri në dy dritare më të vjetra
nga dy javët e fundit që ende nuk janë vëzhguar, qoftë sepse kërkesa ka
dështuar, qoftë sepse nuk është bërë fare. Ato ndërrohen me radhë, prandaj
nuk provohen çdo ditë të njëjtat, dhe nuk ndikojnë në rezultat; dritaret që
mungojnë ende shënohen te fusha `unobserved_older` e rezultatit. Përpjekjet
e dyta dhe dritaret më të vjetra nisin vetëm kur një kërkesë që i shfrytëzon
plotësisht kufijtë e pritjes mund të përfundojë brenda 15 minutave të para.
Kur Airflow e përsërit ekzekutimin, një dritare e vëzhguar brenda orës së
fundit nuk kërkohet sërish. Një dritare ose një numër prokurimi i kërkuar me
`--deadline` ose `--tender-number` kërkohet gjithmonë dhe duhet të vëzhgohet
që ekzekutimi të mos dështojë. Dritaret filtrojnë datën e afatit,
prandaj publikimet dhe ndryshimet që lidhen me një afat më të hershëm
kërkojnë kontroll të posaçëm me `--deadline` ose `--tender-number`.
Kur identifikuesit HTTP të arkivit OCP ndryshojnë, arkivi përpunohet
në një dosje të veçantë dhe kontrollohet para shënimit të versionit si i
verifikuar. Shtresat bronze, silver dhe gold ndërtohen me komandat e
projektit. Pikët e përparësisë shkruhen në `review-priorities.csv` me
gjurmët e skedarëve dhe të politikës në `review-priorities.json`.

| Tabela SQLite | Përmbajtja |
|---|---|
| `source_check` | Data e kontrollit, URL-ja, kërkesa, rezultati, numri i rreshtave dhe gjurma e përgjigjes kur dihet |
| `release_version` | Përmbajtja e versionit, OCID, gjurma SHA-256 dhe kontrolli i parë ku u vërejt |
| `observed_in` | Lidhja nga çdo kontroll te versionet që dha |
| `screening` | Rezultati për një version dhe gjurma e politikës e e normalizimit |

Kërkesat e përsëritura ruajnë lidhjet e vëzhgimit dhe shmangin kopjet e
të njëjtit version. Përgjigjet bosh dhe kërkesat e pasuksesshme marrin
statuse të veçanta. Me `--rescreen-only`, politika e tanishme zbatohet
mbi versionet e arkivuara pa kërkuar sërish të dhënat nga burimi.
Për shembull, API-ja jep tenderin
`TK-26-8752-1-3-6`, ndërsa kërkesa për vendimin e tij ishte bosh edhe
pasi portali tregonte njoftimin për nënshkrimin e kontratës. Për këtë arsye
një fushë bosh duhet interpretuar sipas burimit dhe kohës së marrjes.
[Regjistrimi në API](https://ocdskrpp.rks-gov.net/krppAPI/TenderRelease?tenderNumber=TK-26-8752-1-3-6)

## Kontrolli i vendimeve të diskualifikimit

Moduli `procurement_review.exclusions` ofron një kontroll shtesë që mund të
thirret nga shërbimet e përpunimit. Ai lidh pjesëmarrjen e dokumentuar në
një procedurë me një vendim të aprovuar për diskualifikim. Kërkon data të
verifikuara dhe që inicimi i procedurës e ngjarja e dokumentuar të jenë
brenda periudhës së diskualifikimit. Përputhja sipas emrit të plotë të
normalizuar prodhon `source_check`; përputhja e identifikuesve të biznesit
brenda të njëjtit sistem identifikimi prodhon `review`. Edhe në këtë rast
duhet shqyrtuar zbatueshmëria dhe vendimet e mëvonshme. Rezultati nuk
konstaton mashtrim ose shkelje të provuar.

Kërkesat e refuzuara ose në pritje, datat e paverifikuara dhe pezullimet
e njohura nuk prodhojnë përputhje. Për disa versione të të njëjtit vendim
përdoret versioni i fundit i vëzhguar; një pezullim i mëvonshëm e pengon
përdorimin e aprovimit të vjetër. Moduli ruan të dy burimet dhe arsyen e
përputhjes. Ai është funksion i veçantë i shtresës së përpunimit: politika
ekzistuese, renditja numerike, paneli demonstrues dhe përpunimi ditor nuk
janë ndryshuar për ta përdorur automatikisht.

Kontrolli fillestar i regjistrit të OSHP-së dhe i të dhënave gjeti 14 procedura
me përputhje sipas emrit dhe mbivendosje të datave. Tri lidhen me të njëjtin
operator ekonomik (këtu «operatori ekonomik A»), i cili figuron në regjistrin e
diskualifikimeve të OSHP-së, dhe u shqyrtuan më tej; 11 të tjerat mbeten të
paverifikuara.
[Regjistri i filtruar për aprovimin e operatorit ekonomik A](https://oshp.rks-gov.net/sq/Reports/ArchiveBlackList?BlackListStatusId=139c9e26-242a-e911-823b-f6b5cbfdb739&EconomicOperatorId=2399)
shënon periudhën 19 qershor 2025–18 shkurt 2026. Raporti i D+ përshkruan
tri kontratat dhe njofton se dy u ndërprenë pas njoftimit të autoriteteve
kontraktuese, ndërsa e treta kishte përfunduar.
[Raporti i D+, f. 24](https://dplus.org/wp-content/uploads/2026/08/PRB_Monitoring_Report_ALBANIAN.pdf#page=24)

| Procedura | Verifikimi dhe rezultati i kontrollit shtesë |
|---|---|
| `NPL.ST.AUT-25-8846-2-3-6` | B52 shënon inicimin më 25 shtator dhe nënshkrimin më 27 tetor 2025: `source_check` sipas emrit. [Njoftimi B52](https://e-prokurimi.rks-gov.net/SPIN_PROD/APPLICATION/IPN/DocumentManagement/DokumentPodaciFrm.aspx?id=3877927) |
| `618-25-10833-2-2-1` | B52 shënon inicimin më 27 nëntor dhe nënshkrimin më 19 dhjetor 2025: `source_check` sipas emrit. B10 konfirmon anulimin më 22 janar 2026 dhe përmend periudhën e diskualifikimit e vendimin 221-1/25. [B52](https://e-prokurimi.rks-gov.net/SPIN_PROD/APPLICATION/IPN/DocumentManagement/DokumentPodaciFrm.aspx?id=3954243) · [B10](https://e-prokurimi.rks-gov.net/SPIN_PROD/APPLICATION/IPN/DocumentManagement/DokumentPodaciFrm.aspx?id=3978967) |
| `613-25-7867-2-3-6` | Mbetet jashtë përputhjes automatike: B52 ka datë nënshkrimi para njoftimit fillestar dhe nuk jep datën e inicimit. B08 konfirmon dhënien më 17 shtator 2025 dhe vlerën 4 740 €; raporti i D+ shënon 4 749 €. Mospërputhjet ruhen për verifikim. [Njoftimi B08 në faqen e autoritetit kontraktues](https://lipjan.rks-gov.net/wp-content/uploads/2025/10/Akomodimi-ne-vend-turistik-per-banoret-dhe-stafin-e-shtepise-me-baze-ne-komunitet.pdf) · [B52](https://e-prokurimi.rks-gov.net/SPIN_PROD/APPLICATION/IPN/DocumentManagement/DokumentPodaciFrm.aspx?id=3837985) |

Tri procedurat përfaqësojnë një grup rastesh të lidhura me të njëjtin
operator ekonomik dhe me të njëjtin vendim, jo tri vëzhgime të pavarura. Kontrolli shtesë jep dy
përputhje retrospektive, me identitet ende për verifikim. Politika
ekzistuese jep `no_trigger` për dy autoritete kontraktuese dhe
`source_check` për një të tretë. Këto gjetje nuk ndryshojnë matjen e saktësisë
së renditjes numerike.

Përdorimi i ndërfaqes, pas ndërtimit të objekteve nga burime të verifikuara:

```python
from datetime import datetime

from procurement_review.exclusions import (
    ExclusionDecision,
    ProcurementParticipation,
    exclusion_candidates,
)


def kontrollo_diskualifikimet(
    pjesemarrjet: list[ProcurementParticipation],
    vendimet: list[ExclusionDecision],
    momenti: datetime,
):
    return exclusion_candidates(pjesemarrjet, vendimet, as_of=momenti)
```

Parametri `as_of` kërkon që të dy burimet të jenë vëzhguar realisht deri
në momentin e vlerësimit. Burimet e këtij kontrolli u morën në nëntor
2026, prandaj dy përputhjet nuk mund të paraqiten si parashikime të kryera
në vitin 2025. Një vlerësim përpara rezultatit kërkon ruajtjen e burimeve
dhe të versioneve në kohën e përpunimit, përfshirë vendimet e ndryshuara
ose të pezulluara. Shembujt dhe riprodhimi ruhen te
`../thesis-review-study/model-validation/source-research-2026-11-12/`
(dosje jashtë repos; nuk gjendet pas klonimit).

## Ofertat, arsyet e refuzimit dhe dokumentet e vlerësimit

Moduli `procurement_review.bids` vlerëson fakte të dokumentuara për një
procedurë, një lot dhe të njëjtin raund të vlerësimit. Për një ofertë më
të lirë kërkon identitet të dallueshëm të ofertuesit, monedhë dhe bazë
çmimi të krahasueshme. Shuma për njësi, shuma e kontratës dhe buxheti i
kontratës publike kornizë nuk krahasohen si të ishin e njëjta gjë.

Një ofertë më e lirë me status të panjohur jep vetëm kërkesë për verifikim.
Për përparësi shqyrtimi kërkohen dëshmi për kualifikimin e ofertuesit,
vendimin aktiv, kriterin «tenderi i përgjegjshëm me çmimin më të ulët» dhe rendin kohor të ofertimit
e të dhënies. Refuzimi i një oferte më të lirë nuk interpretohet
automatikisht si i pajustifikuar. Edhe modeli ku vetëm fituesi mbetet i
kualifikuar kërkon listën e plotë dhe të verifikuar të ofertave.
[OCP, treguesit R035–R037](https://www.open-contracting.org/wp-content/uploads/2024/12/OCP2024-RedFlagProcurement.pdf#page=58)

Çdo fakt lidhet me burimin, gjurmën SHA-256 të përmbajtjes dhe kohën kur
është marrë. Parametri `as_of` përdor vetëm dëshmi të vëzhguara deri në
atë moment. Një vendim gjyqësor i lexuar më vonë nuk mund të paraqitet
si informacion që modeli e kishte para dhënies së kontratës. Versionet
kundërthënëse dhe të dhënat e pamjaftueshme japin arsye të shprehura për
mosvlerësim, jo një pohim se tenderi është i rregullt.

Airflow ka hapin `capture_bid_records` pas marrjes së regjistrimeve të
KRPP-së. Ai kontrollon deri në 50 procedura të ruajtura për ekzekutim,
sepse ofertat dhe vendimet mund të publikohen pas afatit për dorëzimin e ofertave.
Hapi mund të ekzekutohet edhe kur burimi i regjistrimeve ka dështuar.
Programi pret deri në 30 sekonda për të dhënat e çdo kërkese; kërkesa që
dështon para ose gjatë transmetimit ose me gabim të serverit bëhet edhe një
herë pas të tjerave, me kufi pritjeje deri në 60 sekonda. Pasi të kalojnë 18
minuta nga nisja e hapit, nuk nis asnjë kërkesë e re, ndërsa kërkesat që nuk
kanë nisur nuk regjistrohen. Meqë kërkesat pa përgjigje kthehen në
ekzekutimin e radhës, hapi dështon vetëm kur mungon më shumë se gjysma e
përgjigjeve të kërkuara, kur njëra nga dy pikat e API-së (`Bid` ose `Award`)
nuk jep asnjë përgjigje, kur qasja është e mohuar ose kur ka pasur punë, por
nuk ka mundur të nisë asnjë kërkesë. Kontrolli i posaçëm me numra të caktuar
prokurimi dështon nëse mungon qoftë edhe një përgjigje.
Përgjigjet e `Bid` dhe `Award` ruhen në të njëjtën bazë SQLite, bashkë
me historikun e kërkesave. Përgjigjja bosh, gabimi i burimit dhe qasja
e mohuar mbeten statuse të ndryshme. Asnjëri nuk nënkupton zero oferta.
Paketat në `bid-cases/` përmbajnë përgjigjet e sakta dhe çështjet që duhen
verifikuar; ato nuk përmbajnë etiketa automatike të mashtrimit.

```bash
.venv/bin/python -m procurement_review.bid_capture \
  --store ~/.thesis-review/krpp-evidence.sqlite3 \
  --tender-number '624-25-933-5-2-1' \
  --export-dir /tmp/paketa-e-ofertave
```

Dosja e eksportit duhet të jetë e re. Për shqyrtimin e fakteve të
verifikuara përdoret `procurement_review.bids.assess_bid_evidence`.
Identifikuesit numerikë ose GUID të statusit nuk marrin kuptim juridik
pa dokumentim të burimit.

Pas dokumentimit të fakteve, ndërfaqja e komandës kontrollon edhe gjurmët
e skedarëve burimorë të referuar nga JSON-i:

```bash
.venv/bin/python -m procurement_review.bids \
  --case /tmp/rasti-i-shqyrtuar.json \
  --as-of 2026-11-12T15:00:00Z \
  --output /tmp/vleresimi-i-ofertave.json
```

Rezultati ruan gjurmën e hyrjes dhe të kodit. Skedari i daljes duhet të
jetë i ri; vlerësimi nuk ndryshon automatikisht përparësitë e publikuara.

Një shembull real i riprodhueshëm ruhet te
`data/external/review_evaluation/legal_cases/bid-example/`. Njoftimi B52
i procedurës `657-20-2096-5-1-1` shënon shtatë oferta dhe katër të
përgjegjshme, por nuk identifikon ofertuesit e tjerë ose bazën e plotë të
çmimeve. Shuma 840 000 € është vlerë e parashikuar, jo ofertë. Shembulli
ruan këto fakte dhe përfundon `unresolved`, pa gjetje automatike. Për ta
riprodhuar, përdorni `reviewed-case.json` të kësaj dosjeje dhe momentin
`2026-11-12T14:00:00Z` në komandën më sipër.

Në provën e burimeve më 12 nëntor 2026, 11 nga 12 njoftimet fillestare
të përzgjedhura dhe PDF-të përkatëse ishin të qasshme; një regjistrim
nuk kishte lidhje të përdorshme. Shtatë shkarkime të listuara B58 kërkuan
identifikim, ndërsa katër nuk kishin kontroll shkarkimi. API-ja nuk ktheu
përgjigje brenda afatit në kërkesat e provës. Këto janë kufizime të
vëzhguara gjatë këtij kontrolli, jo pohime për disponueshmërinë e burimit
në çdo kohë. Nuk u nxor përfundim për kualifikimin e ofertuesve nga këto
boshllëqe dhe nuk u anashkalua identifikimi në portal.
