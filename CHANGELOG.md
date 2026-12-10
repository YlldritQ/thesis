# Changelog

All notable changes to this project. Format follows
[Keep a Changelog](https://keepachangelog.com/en/1.1.0/), versioning
follows [SemVer](https://semver.org/spec/v2.0.0.html).

## [Unreleased]

The package version remains 1.3.0. The data, benchmark and model generation in
the working tree was rebuilt on 12 November 2026 (release
`run-20261112T132331-55c383b4`), so several counts differ from the July
generation: `ensemble_score >= 0.5` 24,690 → 25,065, `high_confidence`
2,453 → 2,388, ensemble-only records 24,455 → 24,830. `docs/findings.md` is
regenerated from that release; hand-typed figures in `docs/methodology.md`
were recomputed on 14 November. A version number for this generation has not
been assigned yet.

### Marrja e përditshme nga KRPP-ja kur burimi është i ngadaltë — 10 dhjetor 2026

- Arsyeja: nga 11 nëntori deri më 8 dhjetor 2026 dështuan 107 nga 175 kërkesat
  për regjistrimet e KRPP-së, 100 prej tyre sepse të dhënat nuk erdhën brenda
  35 sekondave, dhe 1 137 nga 3 944 kërkesat për oferta dhe vendime, të gjitha
  sepse të dhënat nuk erdhën brenda 12 sekondave. Në shkarkimin e ofertave në
  nëntor, me kufi 60 sekonda, përpjekja e radhës mori përgjigje për 614 nga 617
  kërkesat e dështuara. Dështimet janë kalimtare, prandaj shumica e
  ekzekutimeve të përditshme përfundonin me gabim pa pasur ndërprerje të
  vërtetë të burimit.
- `procurement_review.refresh`: një kërkesë pret deri në 90 sekonda për të
  dhënat (më parë 35). Kërkesa që dështon para ose gjatë transmetimit ose me
  gabim të serverit bëhet edhe një herë brenda të njëjtit ekzekutim, pas 20
  sekondash; ajo nuk përsëritet kur përgjigjja ka mbërritur, por është refuzim,
  nuk mund të lexohet ose nuk i kalon kontrollet. Dritarja e djeshme, e sotme
  dhe e nesërme kërkohen të parat, bashkë me përpjekjet e tyre të dyta, dhe
  ekzekutimi i përditshëm dështon vetëm kur njëra prej tyre mungon në fund.
  Deri në dy dritare më të vjetra nga dy javët e fundit që ende nuk janë
  vëzhguar, qoftë sepse kërkesa ka dështuar, qoftë sepse nuk është bërë fare,
  provohen me radhë, pa ndikuar në rezultat; ato që mungojnë ende shënohen te
  fusha `unobserved_older`. Përpjekjet e dyta dhe dritaret më të vjetra nisin
  vetëm kur një kërkesë që i shfrytëzon plotësisht kufijtë e pritjes mund të
  përfundojë brenda 15 minutave të para (opsionet `--read-timeout` dhe
  `--time-budget`). Kur Airflow e përsërit ekzekutimin, një dritare e vëzhguar
  brenda orës së fundit nuk kërkohet sërish. Dritaret dhe numrat e prokurimit
  të kërkuar me `--deadline` ose `--tender-number` kërkohen gjithmonë dhe duhet
  të vëzhgohen.
- `procurement_review.bid_capture`: një kërkesë pret deri në 30 sekonda (më
  parë 12); ajo që dështon para ose gjatë transmetimit ose me gabim të serverit
  bëhet edhe një herë pas të tjerave, me pritje deri në 60 sekonda. Lista e
  punës ndiqet sipas radhës së saj edhe kur koha mbaron: pas 18 minutash nuk
  nis asnjë kërkesë e re dhe kërkesat që nuk kanë nisur nuk regjistrohen
  (opsioni `--time-budget`). Me `--pending`, ekzekutimi dështon vetëm kur
  mungon më shumë se gjysma e përgjigjeve të kërkuara, kur `Bid` ose `Award`
  nuk jep asnjë përgjigje, kur qasja është e mohuar ose kur ka pasur punë, por
  nuk ka mundur të nisë asnjë kërkesë; me `--tender-number` ekzekutimi dështon,
  si më parë, nëse mungon qoftë edhe një përgjigje. Rezultati i printuar ka
  fushën `summary`.
- Një regjistrim që e kalon kontrollin e paketës, por e ndërpret vlerësimin,
  ruhet tani si kërkesë e dështuar dhe nuk e ndal më ekzekutimin para dritareve
  të tjera.
- Çdo kërkesë e bërë regjistrohet si më parë, edhe përpjekja e dytë. DAG-u i
  Airflow-it nuk ndryshoi. Ekzekutimi i parë pas këtij ndryshimi i vlerëson
  sërish versionet e ruajtura (572 versione në më pak se 2 sekonda, e provuar
  në një kopje të bazës), sepse gjurma e `refresh.py` është pjesë e gjurmës së
  politikës.
- Kontrolli: 651 teste kalojnë në mjedisin vendor, 15 prej tyre të reja për
  këto dy programe; 69 gabime të futura me qëllim në kod u kapën të gjitha nga
  testet; `thesis pipeline validate-releases` kalon. Testet punojnë pa rrjet:
  për këtë ndryshim nuk u dërgua asnjë kërkesë te KRPP-ja, prandaj sjellja me
  serverin e vërtetë shihet në ekzekutimet e ardhshme.

### Publikimi në GitHub — 10 dhjetor 2026

- Dy skedarët e auditimit `registration/audit/alias-document-results.json`
  dhe `alias-document-results-with-ocr.json` u shtuan në repo pa të dhënat e
  kontaktit: numri i telefonit, adresa elektronike, adresa dhe emri i
  përfaqësuesit, të cituara nga dy formularë ankese, janë zëvendësuar me
  `[redacted]`. Emri i operatorit ekonomik ankues, të cilin e publikon
  regjistri i OSHP-së, është ruajtur. U përditësuan vlerat SHA-256 në
  `artifact-manifest.json`, shënimi për burimet dhe të dhënat personale dhe
  pjesa «Privatësia» te `docs/responsible_use.md`.
- CI: hapi «verify lockfile» tani e krahason `uv.lock` me `pyproject.toml` pa
  varësinë opsionale `review-ranking` (CatBoost), e cila nuk gjendet në
  `uv.lock`; çdo varësi tjetër duhet të përputhet si më parë. Kështu
  kontrollet automatike kalojnë pa e ndryshuar `uv.lock`, që është pjesë e
  gjurmës së zbatimit të publikimeve. Çështja e hapur e shënuar më poshtë
  mbyllet plotësisht vetëm me një rindërtim të publikimeve me `uv.lock` të
  përditësuar. Testet nuk e kërkojnë CatBoost-in: të 636 testet kalojnë edhe
  pa të.
- CI: dy teste që e rindërtojnë një rezultat të publikuar kalonin në
  kompjuterin ku u prodhuan rezultatet (procesor Apple) dhe dështonin në
  makinat e GitHub-it (Linux, procesorë Intel dhe AMD), njësoj me Python 3.10,
  3.11 dhe 3.12. Shkaku është lloji i procesorit, jo versionet e
  bibliotekave. Te tabela e tenderëve e anomalive (`tenders.csv`, 8 524
  rreshta dhe 58 kolona) ndryshojnë pesë qeliza, vetëm në shifrën e fundit:
  lexuesi i shpejtë i numrave i `pandas` e rrumbullakon atë shifër ndryshe në
  procesorë të ndryshëm. Te pikët e tetë detektorëve, gjashtë familje
  rindërtohen njësoj (ndryshimi nën `1e-14`), ndërsa `lof` dhe `ee`
  (EllipticEnvelope) ndryshojnë deri në 0,0008 në shkallën 0–1, me korrelacion
  të renditjes së paku 0,9995 dhe me së paku 450 nga 452 tenderët e 5%-shit
  të parë të njëjtë. Testet tani e krahasojnë tabelën qelizë për qelizë
  (teksti duhet të jetë i njëjtë; një numër mund të ndryshojë deri në `1e-12`
  relativisht) dhe kërkojnë që gjashtë familjet të përputhen deri në `1e-9`,
  ndërsa `lof` dhe `ee` brenda 0,005 dhe me korrelacion të renditjes së paku
  0,995. Me këtë tolerancë testi ende dështon kur `lof` përdor 99 fqinjë në
  vend të 100, kur `ee` mban 95% të variancës në vend të 99% ose kur nga
  historia hiqet një vit; për `ee`, një vlerë tjetër fillestare e rastësisë
  (seed) jep ndryshim të së njëjtës madhësi si procesori tjetër. Rezultatet e
  publikuara nuk ndryshuan.

### Gjuha sipas përdorimit në Kosovë dhe përgatitja për prezantim — 6 dhjetor 2026

- Terminologjia e panelit (11 faqe), e README-së dhe e dokumenteve në shqip u
  përputh me tekstet zyrtare dhe akademike të Kosovës: Ligji 04/L-042 për
  Prokurimin Publik, Rregullorja e KRPP-së 001/2022, udhëzuesit e KRPP-së dhe
  botime të universiteteve dhe të BQK-së. Përdoren, ndër të tjera: operator
  ekonomik, autoritet kontraktues, ofertë dhe ofertues, ofertë jo-normalisht e
  ulët, kontratë publike kornizë, kuotim i çmimeve, procedurë e negociuar pa
  publikimin e njoftimit të kontratës, afati për dorëzimin e ofertave dhe
  vendim për dhënien e kontratës; në statistikë: saktësia, precizioni,
  mbulimi (ang. recall), precizioni mesatar (AP), interval besueshmërie dhe
  pikë përqindjeje. Burimet dhe konventat e shkrimit janë te faqja «Fjalori i
  termave», skeda «Burimet dhe konventat».
- Çdo vlerësim ka një emër të vetëm: «pikët» për rregullat, kombinimin dhe
  përparësinë e analizës fillestare, «vlerësimi i modelit» për modelin e
  ankesave dhe «Gjasa për ankesë nga sinjalet e anomalive» për listën e
  peshuar të anomalive.
- Viti 2025 përshkruhet kudo si vit jashtë trajnimit, por jo si test i
  paprekur: rezultatet e tij ishin parë para se të caktoheshin pragjet.
- «Kërko tenderë»: kartela e tenderit tregon flamujt e kuq dhe sinjalet
  statistikore të atij tenderi, me burimet e tyre, dhe rreshti i statusit nën
  titull përputhet me ta. Statusi i listës «Me përparësi për shqyrtim»
  tregohet te pjesa e rregullave të analizës fillestare.
- «Sinjalet për shqyrtim (në hollësi)»: zgjedhësi i tenderit ndjek listën e
  zgjedhur dhe tregon vitin në raport me trajnimin; renditja me emra e
  operatorëve ekonomikë te rastet me një ofertues u hoq; tabelat teknike janë
  në shqip.
- «Si funksionon analiza» ka skedën e re «Flamujt e kuq dhe sinjalet».
  «Vlerësimi i modeleve» fillon me kutinë «Në një shikim» dhe me
  përkufizimet e masave; rregulla e përputhjes ndërmjet modeleve lexohet nga
  raporti. «Krahasimi i modeleve» i paraqet emrat e modeleve dhe tabelat në
  shqip.
- Pamja: etiketat e gjata të menysë nuk priten më; kreu i faqes nuk e mbulon
  titullin e vogël; vlerat dhe shënimet e treguesve shfaqen të plota; numrat
  nuk ndahen në fund të rreshtit; kartat e Ballinës kanë lartësi të njëjtë
  dhe butonin në fund; etiketat e grafikut të kontributeve nuk mbivendosen.
  Tabelat i shkruajnë numrat si në tekst (75 710; 42 772,63), pavarësisht
  nga gjuha e shfletuesit, dhe shumat shkruhen të plota ose me centë; muaji
  dhe viti shkruhen 03.2016. Treguesi «Afati për dorëzimin e ofertave»
  shkruhet me një shifër dhjetore te «Anomalitë», «Kërko tenderë» dhe
  «Sinjalet për shqyrtim (në hollësi)» (p.sh. 24,5 ditë), që i njëjti
  tender të ketë të njëjtën vlerë në çdo faqe. Në formatin e Streamlit-it
  mbeten vetëm dy tabelat me të gjithë operatorët ekonomikë (9 940 rreshta)
  dhe shiritat e pikëve.
- `streamlit_app/.streamlit/config.toml`: menyja e parazgjedhur e Streamlit-it
  fshihet që në ngarkim dhe paneli hapet me pamjen e çelët.
- Shpejtësia: kontrolli i plotë i zinxhirit të publikimeve bëhej në çdo
  ringarkim të faqes dhe zgjaste rreth 4,6 sekonda. Tani bëhet në leximin e
  parë dhe sërish sapo ndryshon madhësia ose koha e ndryshimit të ndonjë
  skedari te dosja e të dhënave, te kodi i paketës ose te skedarët e
  varësive; ndërkohë përdoret rezultati i kontrollit të fundit. Një klikim
  te «Autoritetet dhe operatorët ekonomikë» zgjat rreth 1 sekondë në vend të
  5,5 sekondave (`_release_token` te `streamlit_app/_bootstrap.py`, me test
  të ri). Në matjen e 6 dhjetorit, hapja e parë e një faqeje pas nisjes së
  panelit zgjati nga 1 deri në 17 sekonda, kurse çdo hapje e mëvonshme nga
  1 deri në 3 sekonda.
- Dokumentet: udhëzuesi i përdoruesit, përdorimi i përgjegjshëm dhe README
  përdorin emrat e ndërfaqes ashtu siç shfaqen në panel;
  `docs/procurement-review-foundation.md` i përmend operatorët ekonomikë me
  etiketa neutrale. Te `docs/screenshots/` janë tetë pamje të reja të
  panelit, të renditura sipas rrjedhës së prezantimit.
- Burimet e flamujve të kuq çojnë te versionet në shqip të Ligjit për
  Prokurimin Publik, të Rregullores së KRPP-së (versioni i konsoliduar) dhe
  të Udhëzuesit të KRPP-së, me emërtimet e tyre zyrtare. Për këtë u
  ndryshuan vetëm tekstet dhe lidhjet e burimeve te
  `data/models/anomaly_overview/manifest.json`; tabela e tenderëve
  (`tenders.csv`) është e njëjtë bajt për bajt dhe numrat e listave nuk
  ndryshuan.
- Kontrolli: 636 teste kalojnë, `thesis pipeline validate-releases` kalon
  dhe të 11 faqet hapen pa gabim në panelin e sapo nisur. Të dhënat,
  modelet dhe rezultatet e publikuara nuk u prekën.

### A kanë sukses më shpesh ankesat e tenderëve me flamur? — 1 dhjetor 2026

- Kontroll i ri, i planifikuar para se të lexohej asnjë rezultat
  (`data/external/review_evaluation/flag_outcomes/plan.json` dhe tri shtesa
  me datë): ndër tenderët me ankesë në OSHP, krahasohen 257 tenderë me
  flamur të kuq (pa vendimin e vonuar, që vjen pas ankesës) me 256 tenderë
  pa flamur të përputhur sipas vitit dhe vlerës, dhe 133 tenderë të krahasimit
  të ofertave ku nuk fitoi oferta shumë më e shtrenjtë.
- Rezultati i ankesës merret nga kategoria e vendimit të Panelit Shqyrtues në
  regjistrin e OSHP-së (5 709 rreshta, të gjitha kategoritë përputhen me
  numrat që raporton regjistri) dhe nga vendimet PDF, 396 të lexuara
  automatikisht dhe 113 të lexuara verbërisht nga asistentë (54 nga 59 të
  kontrolluara përputhen saktësisht). Regjistri nuk ka kategori për ankesat e
  viteve 2023–2025, dhe serveri i OSHP-së nuk i ka më vendimet para qershorit
  2025; për ankesat e vendosura në atë periudhë rezultati nuk dihet.
- Ankesat kishin sukses te 68% e tenderëve me flamur dhe te 72% e tenderëve
  të krahasimit (58 nga 85 kundrejt 60 nga 83 me rezultat të njohur); vetëm te
  tenderët me vendim për dhënie, 68% kundrejt 62%. Ankesat që ndryshuan
  procedurën (anulim, rivlerësim, ritenderim): 38% kundrejt 45%. Asnjë
  dallim nuk është statistikisht i dallueshëm; me këto numra mund të shihen
  vetëm dallime rreth 20 pikë përqindjeje.
- Te «Fitoi oferta shumë më e shtrenjtë», 77% kundrejt 59% (24 nga 31 kundrejt
  16 nga 27), por në 22 nga 24 raste vendimi i suksesshëm erdhi para
  vendimit për dhënie në arkiv, pra oferta e shtrenjtë fitoi shpesh pas
  rivlerësimit.
- Skriptet: `plan_flag_outcomes.py`, `capture_oshp_decision_types.py`,
  `capture_oshp_decisions.py`, `read_oshp_decisions.py`,
  `read_oshp_remedies.py` dhe `build_flag_outcomes.py`; rezultati te
  `data/models/flag_outcomes/`.

### Flamujt e kuq sipas rregullave të publikuara — 30 nëntor 2026

- Faqja **Anomalitë** dhe Ballina kanë tani nëntë flamuj të kuq dhe dy
  sinjale statistikore. Çdo flamur i kuq kontrollon një fakt të regjistruar
  sipas një rregulli të publikuar dhe e tregon burimin me lidhje: Ligji
  04/L-042 për Prokurimin Publik, Rregullorja e KRPP-së 001/2022 dhe
  udhëzuesi i KRPP-së, Komisioni Evropian, OLAF, Banka Botërore, OECD, Open
  Contracting Partnership, Këshilli i Evropës (PECK II) dhe D+. Burimet u
  gjetën dhe u verifikuan te dokumentet origjinale: 69 rregulla, 57 të
  konfirmuara saktësisht dhe 12 me korrigjime të faqes ose të fushëveprimit.
- Flamuj të rinj: afat më i shkurtër se gjysma e minimumit ligjor (65),
  kontratë të paktën 30% dhe 10 000 € mbi vlerën e parashikuar (152),
  kontratë e madhe pa thirrje publike (472), vendim shumë i vonuar (2 330),
  tenderë të dhënë me tituj të ngjashëm pak nën pragun ligjor (86 tenderë në
  39 grupe), çmime identike në oferta (102) dhe një operator me mbi 40% të
  vlerës vjetore të kontratave të autoritetit, edhe pa kontratën e tij më të
  madhe (183). Rregullat dhe pragjet janë te
  `src/procurement_review/red_flags.py` dhe te manifesti i tabelës.
- «Afat i shkurtër» (658) dhe «Çmim mbi vlerën e parashikuar» (1 205) u
  zëvendësuan me flamujt e mësipërm, të mbështetur te ligji dhe me prag më
  të qartë. Shqyrtimi i 50 tenderëve nga perspektiva e një përdoruesi gjeti
  se rastet e vjetra ishin kryesisht dallime të vogla.
- Te «Fitoi oferta shumë më e shtrenjtë» shfaqen testi i KRPP-së për
  ofertën jashtëzakonisht të ulët dhe ofertat e tjera më të lira që nuk u
  zgjodhën: në 132 nga 311 tenderë oferta më e lirë nuk e arrinte pragun, në
  110 e arrinte dhe në 69 u krahasuan më pak se tri oferta. Shtesa
  `addendum-2026-11-30.json` e përshkruan; lista nuk ndryshoi.
- Te vendimi i vonuar shfaqen ankesat e regjistruara në OSHP (në 1 181 nga
  2 330 raste ka të paktën një), dhe lista fillon me vonesat pa ankesë.
- Kontrolli i pavarur me katër agjentë rinumëroi çdo flamur nga të dhënat
  dhe shqyrtoi rastet e para të çdo liste. Pas tij u ndryshuan: grupet nën
  prag numërojnë vetëm tenderët e dhënë dhe nuk krahasojnë emrin e
  autoritetit në titull, përqendrimi duhet të mbetet edhe pa kontratën më të
  madhe, vonesa nuk matet kur afati mbaron para se të fillojë, afati i
  shkurtër renditet sipas vlerës.
- Gjithsej 8 524 tenderë kanë të paktën një sinjal dhe 6 024 të paktën një
  flamur të kuq. Te tenderi i zgjedhur shfaqen edhe sa ditë pas afatit u mor
  vendimi dhe ankesat në OSHP. Për 804 tenderë arkivi jep një lidhje te
  njoftimi zyrtar pa numër dokumenti, e cila hap një faqe bosh; këto lidhje
  hiqen dhe faqja e thotë kur arkivi nuk ka lidhje.

### Sinjali i gjashtë: fitoi oferta shumë më e shtrenjtë — 28 nëntor 2026

- Sinjal i ri **Fitoi oferta shumë më e shtrenjtë** në faqen **Anomalitë** dhe
  në Ballinë: tenderë ku oferta fituese ishte të paktën 20% dhe të paktën
  20 000 euro më e shtrenjtë se oferta më e lirë. Pragu u caktua para
  shkarkimit, te `data/external/review_evaluation/lowest_bid/plan.json`;
  korrigjimet e metodës janë te `addendum-2026-11-27.json`.
- Ofertat u shkarkuan nga KRPP-ja për 4 078 tenderë të viteve 2023–2026 me
  vlerë të parashikuar të paktën 100 000 euro dhe me dy ose më shumë ofertues
  (27–28 nëntor 2026; të gjithë kanë përgjigje). 2 543 u krahasuan, 625 prej
  tyre lot për lot; në 1 178 nuk fitoi oferta më e lirë dhe 311 i kalojnë të
  dy pragjet. Nuk krahasohen tenderët pa vendim (744), me çmime të
  papërputhshme (377), me kriterin «tenderi ekonomikisht më i favorshëm» (304),
  me një ofertë të vetme me çmim (94) dhe me lote ose vendime që nuk përputhen
  (16). `scripts/capture_lowest_bid_bids.py` shkarkon ofertat dhe
  `scripts/build_lowest_bid_review.py` ndërton `data/models/lowest_bid_review/`.
- Për çdo rast shfaqen oferta fituese, oferta më e lirë dhe e dyta, vendi i
  fituesit sipas çmimit, oferta më e lirë si përqindje e vlerës së
  parashikuar dhe sa tenderë të autoritetit ka fituar i njëjti operator. Kur
  oferta më e lirë ishte shumë e ulët, faqja paralajmëron se mund të jetë
  refuzuar me të drejtë. Asnjë ofertues nuk emërtohet.
- Tabela `data/models/anomaly_overview/tenders.csv` ka tani 7 901 tenderë me
  të paktën një sinjal (më parë 7 732); 169 kanë vetëm sinjalin e ri.
- Kontroll shtesë, jashtë planit
  (`scripts/evaluate_lowest_bid_complaints.py`,
  `data/models/lowest_bid_review/complaints.json`): ankesë e regjistruar në
  OSHP kishin 14% e tenderëve ku fitoi oferta më e lirë (197 nga 1 364), 29%
  e atyre ku fitoi një ofertë më e shtrenjtë nën pragje (251 nga 864) dhe 43%
  e tenderëve të listës (133 nga 311). Ndërmjet tenderëve me vlerësim të
  ngjashëm të modelit të ankesave, raporti i gjasave është 2,0 (interval 95%:
  1,5–2,8), duke përfshirë vitet 2023–2024 me të cilat modeli është trajnuar;
  për vitin 2025, që modeli nuk e ka parë gjatë trajnimit, 1,8 (0,99–2,9),
  me interval që përfshin 1. Ankesa bëhet pas vendimit dhe mund ta paraqesë
  ofertuesi më i lirë që humbi; lidhja nuk vërteton shkelje.

### Faqja Anomalitë: nga hapja te tenderi në tre hapa — 27 nëntor 2026

- Faqe e re **Anomalitë**, e dyta në meny: zgjidhet lloji i sinjalit, zgjidhet
  një tender nga lista dhe lexohet pse u shënua. Shpjegimi shfaqet pranë
  listës dhe tregon shifrat e vetë tenderit, çfarë duhet kontrolluar, çfarë
  nuk tregon sinjali dhe lidhjen te njoftimi zyrtar.
- Çdo listë renditet nga sinjali më i fortë (tejkalimi në euro, afati më i
  shkurtër, vlerësimi i modelit ose vlera e parashikuar). Kërkimi i gjen
  emrat edhe kur shkruhen pa «ë» dhe «ç».
- **Ballina** fillon me butonin **Shiko anomalitë →**, numrin e tenderëve me
  sinjale dhe pesë llojet e sinjaleve, secili me listën e vet. Statistikat e
  bashkësisë së të dhënave vijnë më poshtë.
- Tabelë e re `data/models/anomaly_overview/tenders.csv`: një rresht për çdo
  tender me të paktën një sinjal (7 732 nga 75 710), me pesë sinjalet, faktet
  mbi të cilat mbështeten dhe lidhjen te njoftimi zyrtar. Asgjë nuk trajnohet
  dhe asnjë vlerësim nuk rillogaritet; sinjalet mblidhen nga lista me një
  ofertues (2 669), rregullat e shqyrtimit për çmimin (1 205) dhe afatin
  (658), pragu me saktësinë më të lartë i modelit të ankesave (1 380) dhe
  përputhja ndërmjet modeleve të pambikëqyrura (2 388). 559 tenderë kanë dy
  ose më shumë sinjale. `scripts/build_anomaly_overview.py` e ndërton.
- Sinjali i afatit përfshin vetëm afatet më shumë se një ditë nën afatin e
  referencës për procedurat e përshpejtuara. 1 053 procedura me dallim deri
  në një ditë (p.sh. 9,5 ditë kundrejt 10) nuk shënohen, sipas kufirit që
  përdorin vetë rregullat e shqyrtimit.
- Në meny, pamja e hollësishme quhet **Sinjalet për shqyrtim (hollësi)** dhe
  vjen menjëherë pas faqes së re; në krye ka lidhjen për te **Anomalitë**.
  Kur hapet për një tender të zgjedhur në një faqe tjetër, tregon ku gjendet
  analiza e tij.
- Vetëm lista e modelit të ankesave është matur me një rezultat të jashtëm;
  sinjalet e tjera janë fakte të regjistruara ose renditje statistikore.
  Rezultati i matur (99 nga 162 tenderë të përzgjedhur me ankesë) i përket
  vitit 2025; për vitet e mëparshme lista përfshin tenderë nga të cilët
  modeli ka mësuar.

### Rastet me një ofertues — 27 nëntor 2026

- Pamje e re **Një ofertues dhe çmim afër vlerës së parashikuar** te Sinjalet
  për shqyrtim: procedura të hapura me një ofertues, me kontratë të dhënë
  brenda 2% të vlerës së parashikuar. Fakte të regjistruara, pa model dhe pa
  etiketa; çdo rast ka adresën e njoftimit zyrtar, pjesën e procedurave me një
  ofertues te autoriteti dhe numrin e rasteve të listës me të njëjtin fitues.
- Kjo pamje është tani parazgjedhja e faqes; modeli i ankesave, me pragun e
  tij me saktësinë më të lartë, mbetet pamje më vete.
- 830 tenderë me vlerë të parashikuar së paku 100 000 euro (342 milionë euro
  gjithsej). Listat e tjera nuk i shfaqnin: modeli i ankesave përmbante 3 prej
  tyre dhe lista me përparësi 1.
- Tabela e çmimit sipas numrit të ofertuesve (punë): 99,3% e vlerës së
  parashikuar me një ofertues, 75,7% me gjashtë ose më shumë; dallimi mbetet
  brenda çdo brezi vlerash, periudhe dhe brenda 46 nga 46 autoriteteve.
- Për 40 rastet më të mëdha (111 milionë euro vlerë e parashikuar) ofertat
  zyrtare të KRPP-së tregojnë saktësisht një ofertues
  (`scripts/check_competition_official_bids.py`).
- Lista nuk provon shkelje dhe nuk është vlerësuar me rezultate të jashtme.
  `scripts/build_competition_review.py` e ndërton te
  `data/models/competition_review/`.

### Anomalitë e provuara me ankesat — 26 nëntor 2026

- Prova e re me plan të ngrirë (`data/external/review_evaluation/anomaly_signals/`):
  tetë detektorët ritrajnohen vit pas viti vetëm me vitet e mëparshme dhe vetëm
  me fusha që njihen para dhënies. Pa fushat pas dhënies ata janë afër
  rastësisë (AP 0,05–0,09). Sipas AP, ensembli i katër detektorëve nuk e kalon
  detektorin më të mirë të vetëm (−0,016), por në 5% e parë është përpara tij
  dhe është mbi detektorin tipik.
- Pamje e re **Gjasa për ankesë nga sinjalet e anomalive** te Sinjalet për
  shqyrtim: peshat e sinjaleve mësohen nga ankesat e viteve të mëparshme (AP
  0,166 kundrejt 0,073), me anomalitë që ka secili tender si arsye. Skedarët për demonstrim janë te
  `data/models/anomaly_signals/`; kolona `top_reasons` jep tri sinjalet që e
  ngritën vlerësimin. Renditja vetëm sipas vlerës së parashikuar mbetet më e
  mirë (AP 0,252); krahasimi është shtuar pas planit dhe shënohet si i tillë.
- **Vlerësimi i modeleve** tregon provën dhe shpeshtësinë e ankesave sipas
  rregullit. Tenderët me një ofertues kanë rrallë ankesë; peshat e rregullave,
  ensembli i publikuar dhe lista e parazgjedhur nuk ndryshuan.

### Saktësia e modelit të ankesave — 26 nëntor 2026

- Pragu i parazgjedhur te **Sinjalet për shqyrtim** është tani ai me numrin
  më të vogël të gabimeve, ku tenderi i përzgjedhur pa ankesë (FP) dhe tenderi
  me ankesë jashtë përzgjedhjes (FN) numërohen të dy si gabime. Në 2025 ai
  përzgjedh 162 tenderë (99 me ankesë, 63 pa ankesë; 624 ankesa jashtë) me
  saktësi 92,4% kundrejt 92,0% pa asnjë përzgjedhje; pragu i mëparshëm i
  parazgjedhur (synim 95%) kishte 3 441 tenderë pa ankesë dhe saktësi 61,6%.
  Lista e parazgjedhur bie nga 32 825 në 1 380 tenderë. Pragjet 80–95% dhe
  një prag i ndërmjetëm mbeten të zgjedhshëm.
- **Vlerësimi i modeleve** hapet me tabelën e katër rezultateve (TP, FP, FN,
  TN), gabimet dhe saktësinë për çdo prag, krahas mungesës së përzgjedhjes.
  Faqja **Komunat** përdor të njëjtin prag të parazgjedhur për pjesën e
  tenderëve të përzgjedhur nga modeli.
- Pragjet u caktuan me rezultatet e vitit 2024 dhe u bartën pa ndryshim; u
  shtuan pasi viti 2025 ishte parë, prandaj për to viti 2025 nuk është
  provë e re. Modeli, renditja dhe skedarët e ngrirë nuk ndryshuan.
  `scripts/evaluate_registration_operating_points.py` i rillogarit nga
  `data/external/review_evaluation/registration_v2_accuracy/`;
  shifrat për demonstrim janë te
  `data/models/review_registration_v2_operating_points.json`.

### Komunat — 14 nëntor 2026

- Faqe e re **Komunat**: hartë dhe krahasim i 38 administratave komunale (29 526
  tenderë, 39,0% e arkivit) sipas numrit dhe vlerës së tenderëve, pjesës së
  procedurave të hapura me një ofertues, ankesave të regjistruara në OSHP,
  përzgjedhjes sipas modelit të ankesave dhe popullsisë; përqindjet kanë
  interval 95% (Wilson). `procurement_review.municipalities` përmban listën
  e fiksuar të emrave; vetëm administrata komunale i atribuohet komunës.
- Popullsia e 38 komunave nga Regjistrimi 2024 i ASK-së
  (`data/external/municipalities/`), me burimin, hash-in e publikimit dhe
  kontrollin e shumave. Kufijtë e komunave për hartën vijnë nga
  geoBoundaries (nga OpenStreetMap), të ruajtur të pandryshuar nën licencën
  e vet dhe me atribuimin e kërkuar në faqe. Burimet e tjera të propozimit (Prokurimi i Hapur,
  Instituti GAP) u shqyrtuan dhe nuk u përdorën; arsyet janë te metodologjia.

### Shpjegimi i modelit të ankesave dhe rishikimi për dorëzim — 14 nëntor 2026

- `procurement_review.registration_explain` dhe
  `scripts/explain_registration_history.py`: kontributet TreeSHAP të modelit
  të përditësuar (v2) për të 75 679 tenderët e vlerësuar, të lidhura me
  hash-et e modelit dhe të rezultateve. Paneli i shfaq për çdo tender te
  **Sinjalet për shqyrtim**; faqja **Si funksionon analiza** tregon ndikimin
  e nëntë grupeve të veçorive.
- Rishikim i pavarur i gatishmërisë për dorëzim: README, metodologjia,
  udhëzuesi i përdorimit dhe përdorimi i përgjegjshëm përshkruajnë tani
  modelin v2 si aktual dhe v1 si bazë krahasimi; u shtuan pyetjet kërkimore,
  përkufizimi operativ i «anomalisë», kufizimet pranë rezultateve, burimet e
  të dhënave dhe referencat për metodat e vlerësimit.
- Prova: `confirmation-scores-all-years.csv` (skedari i ngrirë që emërton
  ngrirja e konfirmimit) dhe `reproduction-check.json` u shtuan te provat e
  v2; ritrajnimi me kodin e repos riprodhon saktësisht 57 558 rezultatet.
- Dy prova me të dhëna të reja (çmimet e ofertave dhe përmbajtja e
  njoftimeve), me dizajn të çiftuar dhe rregull vendimi të ngrirë para
  mbledhjes; modeli mbetet i pandryshuar.
- Çështje e hapur: `pyproject.toml` përmban varësinë opsionale
  `review-ranking` (CatBoost), por `uv.lock` nuk e përmban, ndaj `uv lock
  --check` në CI dështon. `uv.lock` është pjesë e gjurmës së zbatimit të
  publikimeve; përditësimi i tij i bën të pavlefshme publikimet ekzistuese
  dhe kërkon një rindërtim të plotë. Nuk u ndryshua në këtë raund.

### Renditja e përditësuar sipas ankesave — 12 nëntor 2026

- Protokoll i ri i ngrirë: përzgjedhje sipas ngarkesës në mbulim 80–95%, me
  vlerësim kohor të njëpasnjëshëm (2022–2024) dhe një konfirmim në 2025.
- `procurement_review.registration_history`: historiku i ofertuesve, ankesat
  në tregjet e tyre dhe tenderë të ngjashëm të mëhershëm, me rregull të
  vetëm për kohën kur një ngjarje bëhet e njohur.
- Në 2025, për të njëjtat raste të gjetura duhen 8–10% më pak sinjalizime
  (3 639 për 680 raste, kur modelit të mëparshëm i duhen së paku 4 019);
  AP 0,416 kundrejt 0,378.
- Afati i regjistruar kufizohet në 45 ditë: para janarit 2023 ai përfshin
  zgjatje pas kontestit.
- Demonstrimi përdor modelin e përditësuar (v2); modeli i mëparshëm (v1) dhe
  provat e tij ruhen të pandryshuara. Ritrajnimi nuk kryhet automatikisht nga Airflow.

### Rishikimi gjuhësor i panelit — 5 nëntor 2026

- U rishikuan formulimet në të gjitha faqet për shqipe standarde dhe përdorim
  të natyrshëm të termave, duke u mbështetur edhe në literaturën universitare
  në shqip për informatikën dhe mësimin makinerik.
- U shqipëruan përshkrimet e të 15 rregullave dhe emërtimet në grafikët e
  shpjegimit të pikëve; u përditësuan fjalori i termave dhe udhëzuesi i përdorimit.
- U rifreskuan pamjet e panelit dhe materialet e përgatitura për emailin.
  Ndryshimet gjuhësore nuk ndryshojnë të dhënat, modelet apo pikët e publikuara.

### Përgatitja për shqyrtim — 4 nëntor 2026

- Kërkimi i tenderëve hap shpjegimin e pikëve për tenderin e përzgjedhur;
  një test mbulon kalimin ndërmjet faqeve.
- U shtuan katër pamje të panelit në shqip, përshkrimet për prezantim dhe
  dy pamje në README.
- U përshtatën udhëzimet për repon publike dhe nisjen e panelit pa pyetjen
  fillestare të Streamlit për emailin.

### Final review — 22 October 2026

- Dashboard: dates are shown and grouped in the source's published `+01:00`
  offset instead of UTC (most publication dates previously appeared one day
  early); the review page now ranks by the rule score by default, since the
  ensemble's 0.5 cut is only its 67th percentile; Albanian number formatting,
  page names, labels and remaining English UI text made consistent.
- Methodology: added purpose and contributions, related work and a full
  reference list; described the rule/ensemble relationship as nested rather
  than disagreeing; documented what the unsupervised detectors pick up, the
  sensitivity of the model election, and known issues that need a new
  publication (rule overlap in `WINNER_TAKES_ALL_LARGE`, UTC date bucketing,
  same-title award de-duplication).
- Corrected citation details, stale CSV and lineage references in the ADRs,
  page and document names across the Albanian docs, and the copyright holder.
- EDA notebook: reads the bundled `.jsonl.gz` when the expanded file is
  missing, and its takeaways section is filled in with verified figures.
- Date regressions cover local month/year boundaries, the fixed summer offset,
  missing dates, filtering and aggregation without changing scores or instants.
  Corrected the methodology's date-shift counts and annual-rate comparison.

### Changed

- Reorganized documentation around setup, dashboard use, development,
  methodology, explainability, and the bundled data's retention requirements.
- Removed superseded review drafts, prototype DQ reports, and historical
  lineage copies; current publication artifacts and sidecars are preserved.
  Earlier review material remains available in Git history.
- Moved the EDA notebook generator to `scripts/build_notebook.py`.
- Made `make clean` remove development caches only and removed `clean_all`;
  routine cleanup now preserves data, models, review work, and the environment.
- Documented opening the existing dashboard without retraining or checking
  for newer source data.
- Fixed the findings-report drift check on fresh Git checkouts: only its
  validated input-file timestamp may differ; all numerical content and input
  hashes must still match the committed report exactly.

## [1.3.0] — 2026-07-18 — Review R3 semantic and generation integrity

### Changed

- Corrected official procedure-code semantics, preserved unavailable bidder
  counts as missing, retained source supplier identities, and made award
  de-duplication identity-aware.
- Added transparent supplier-identity coverage and HHI sensitivity scenarios;
  these remain descriptive concentrations, not relevant-market findings.
- Bound Bronze and Silver publications, benchmark checkpoints, DQ evidence,
  models, scored tables, and reports to hash-validated release generations.
- Added strict JSON serialization, portable lineage, implementation/configuration
  fingerprints, recursive upstream validation, and an audited environment lock.
- Reframed model metrics as agreement with rule-derived proxy labels and
  snapshot-relative stability diagnostics, never external or temporal validation.
- Made the manual-review queue label-preserving and URL-audited; no human label
  or unavailable source evidence is inferred.

### Verification

- The original R3 review and remediation reports are preserved in Git history.
  For current checks and limitations, see [the project review](docs/project_review_2026_09.md)
  and [the generated findings](docs/findings.md).

## [1.2.0] — 2026-07-18 — Review R2 defensibility and pipeline safety

### Changed

- Added a source-detail procedure taxonomy that separates standard-open,
  price-quotation, minimum-value, negotiated, framework-mini-tender, and
  unknown records. Single-bidder reporting now separates procedure subtype,
  award state, value band, and year; no EU-equivalence claim is made.
- Made generic and standard-open single-bidder indicators mutually exclusive.
  Data-quality/operational diagnostics remain visible but carry zero composite
  weight; the score is explicitly an author-selected review priority, not a
  calibrated probability.
- Withdrew the prior OSHP external-validation result. The cached source has no
  outcome, case/date, tender identifier, or exact outcome-to-procurement link,
  so supplier-name overlap is no longer expanded into tender labels.
- Reworked supplier summaries and concentration views around a documented
  business-ID-else-normalized-name fallback key, isolated unidentified value, and added
  business-ID-only sensitivity plus row/value coverage. No national or broad-
  category HHI is interpreted as a relevant market.
- Split immutable `gold/tender_features.parquet` from the scored
  `gold/tender_summary.parquet`; gold and ML now have one canonical writer each.
  Benchmark/ML fingerprints include feature values, label placement, and a
  protocol version, and stale champions fail closed.
- Preserved missingness indicators during model preprocessing; corrected KNN
  self-membership using the fitted reference index; removed duplicate benchmark
  configurations and isolated quick/full result sets.
- Added unknown-date monthly reconciliation, no-award display semantics,
  atomic artifact publication, pre-publication DQ gates, decompressed-content
  bronze update detection, and scheduled remote update checks.
- Reframed all UI/docs/model reports as a static retrospective heuristic review
  queue with an exploratory snapshot-relative ML ranking. Stored notebook
  claims are either regenerated or prominently marked historical/superseded.
- Aligned the hand-written architecture/ADR specifications with the immutable
  `tender_features` → benchmark → ML-scored `tender_summary` chain, and aligned
  package metadata with release version 1.2.0.
- Added a deterministic, provenance-bound four-quadrant manual-audit queue and
  protocol. The generated sample is explicitly unlabelled until human review.

### Verification

- Added regression coverage for taxonomy, rule exclusivity, missing award
  semantics, identity-sensitive concentration, monthly reconciliation, stale
  benchmark guards, atomic writers, bronze validation, and Streamlit caveats.

## [1.1.0] — Benchmark rigoroz shumë-modelësh + UI në shqip

### Shtuar
- **4 familje të reja detektorësh** (`anomaly/detectors.py`): gabimi i
  rindërtimit PCA, Gaussian Mixture, distanca KNN, HBOS — plus fabrika
  `build_scorer(family, params)` për të 8 familjet.
- **Motori i benchmark-ut** (`anomaly/benchmark.py`): rrjeta
  hiperparametrash për 8 familje të pambikëqyrura + 4 klasifikues të
  mbikëqyrur (~440 trajnime); AUC proxy me dy pragje, Precision@500,
  stabilitet bootstrap (Jaccard i bashkësive top-5 %), konsistencë
  seed-esh, **validim jashtë-kohor** (trajno ≤ 2023, testo ≥ 2024),
  Brier + ECE. Checkpoint/resume përmes `results.jsonl`
  (vetë-riparues, me gjurmë të dhënash me hash vlerash).
- **Zgjedhje modeli e drejtuar nga benchmark-u**: `champions.json`
  konsumohet nga `pipeline/ml.py`; ansambli përbëhet nga familjet top-K
  të zgjedhura me formulën e përbërë
  `0.45×AUC(0.7) + 0.35×stabiliteti + 0.20×konsistenca`.
- **Kolona të reja pikësh në gold**: `pca_score`, `gmm_score`,
  `knn_score`, `hbos_score`; vota e pajtimit tani me kuantile rangu
  (skalë-invariante) në vend të pragut absolut 0.7.
- **`pipeline check-updates`**: kontroll për rekorde të reja të
  tenderëve me shkarkim paralel dhe swap atomik (bronze-i ekzistues
  nuk preket kurrë nga një shkarkim i dështuar).
- **Faqe e re Streamlit "Krahasimi i Modeleve"** (shqip) me leaderboard,
  grafikun saktësi↔stabilitet, rënien CV→OOT dhe kampionët.
- **UI tërësisht në shqip** + `docs/responsible_use.md` në shqip.

### Rregulluar (nga rishikimi adversarial 3-lentësh para trajnimit)
- LOF vlerësohej in-sample me `novelty=True` (përdorim i ndaluar nga
  sklearn) — tani përdoren pikët e pa-anshme `negative_outlier_factor_`
  të ruajtura në fit.
- KNN me nën-mostër: rreshtat jashtë bashkësisë referencë merrnin
  distancën e fqinjit (k+1) në vend të k — tani zgjedhje kolone për
  rresht sipas vetë-përputhjes.
- `learning_rate` i kampionit HGB binte në heshtje (hardcoded 0.08) dhe
  procedura e trajnimit në benchmark (pa pesha) ndryshonte nga ajo e
  vendosjes (me pesha të balancuara) — të dyja të bashkërenduara.
- Raporti i validimit vlerësonte hiperparametrat default në vend të
  kampionit të vendosur.
- `results.jsonl`: lexim tolerant ndaj rreshtave të cunguar + mbrojtje
  newline në append (vetë-riparim pas ndërprerjeve).
- Freskia e DAG-ut ankorohej gabimisht (gold rishkruhet nga ml) — tani
  ankorë `GOLD_MONTHLY`, që e shkruan vetëm gold.
- `--only` me emër të gabuar detyre tani ngre gabim në vend që të
  ekzekutojë asgjë në heshtje.
- Quick-mode i benchmark-ut shkruan në `*.quick.*` dhe nuk mund të
  rrëmbejë zgjedhjen kanonike të modelit.

## [1.0.0] — Senior-DE reform

### Added
- **`pyproject.toml`** as the single source of truth for dependencies and
  tool configuration (replacing `requirements.txt`, which is now derived).
- **`src/thesis/`** restructured into subpackages: `config`, `logging`,
  `lineage`, `paths`, `domain` (contracts + features + schemas), `io`
  (readers + writers), `dq` (framework + suites), `anomaly` (rules,
  models, comparison, ensemble, validation, explanations), `pipeline`
  (bronze, silver, gold, ml, dag).
- **Pydantic Settings** (`thesis.config.Settings`) — every parameter is
  overridable via environment variables.
- **Structured logging** with `structlog` + run-id context, console and
  JSON formats.
- **Lineage sidecars** — every Parquet output gets a
  `<file>.lineage.json` recording inputs, hashes, schema fingerprint,
  git SHA, build duration, run id.
- **Multi-model anomaly ensemble**: Isolation Forest, Local Outlier
  Factor, Elliptic Envelope, One-Class SVM (subsample-fitted),
  HistGradientBoosting (supervised on weak rule labels for SHAP only).
- **Contextual comparison score** — z-scores within procuring entity,
  category, method.
- **Validation framework** — k-fold CV, stability bootstrap,
  inter-model Spearman agreement, calibration / ECE.
- **Typer CLI** — `thesis pipeline run`, `thesis pipeline status`,
  `thesis dq run`, `thesis info`, `thesis ui`.
- **Internal DAG runner** with freshness checks (skip-if-fresh, force).
- **Airflow DAG** in `airflow_dags/kosovo_procurement.py` — same CLI
  used locally, `BashOperator` wrappers for prod.
- **Pandera DataFrame schemas** alongside Pydantic row contracts.
- **DQ expectation framework** (`thesis.dq.framework`) with per-table
  suites; outputs JSON + Markdown to `data/dq/`.
- **Streamlit Validation page** showing CV, stability, agreement,
  calibration evidence.
- **Caveat banner** — every page reminds users that anomaly ≠ fraud.
- **Docker** — multi-stage `Dockerfile`, `docker-compose.yml` for
  local dev, non-root user, healthcheck.
- **CI** — `.github/workflows/ci.yml` with ruff, mypy, pytest matrix,
  Docker build, integration smoke test.
- **Pre-commit** — trailing whitespace, ruff (lint + format), mypy.
- **Five ADRs** under `docs/adr/`.
- **Operations runbook** `docs/operations.md` and **Responsible-use**
  document `docs/responsible_use.md`.

### Removed
- Top-level scripts `fetch_data.py`, `build_silver.py`, `build_gold.py`,
  `train_models.py`, `dq_profile.py`, `dq_silver.py`, `profile_data.py`,
  `build_dq_notebook.py` — all functionality lives in the CLI.

## [0.1.0] — Bachelor thesis prototype

### Added
- Bronze→silver→gold pipeline (Parquet medallion architecture).
- 11 rule-based detectors + Isolation Forest + HistGradientBoosting/SHAP.
- Streamlit demo with Home / Overview / Explore / Anomalies / Entities
  / Methodology pages.
- Two notebooks for EDA and DQ.
- 19 unit + Streamlit-page tests.
- README, architecture, methodology, findings docs.
