# Udhëzuesi i përdorimit

Paneli ndihmon në shqyrtimin e të dhënave të publikuara të prokurimit në Kosovë:
çfarë parashihet të blihet, kush merr pjesë dhe cilët tenderë kërkojnë verifikim.
Është pjesë e një punimi diplome, jo shërbim zyrtar i institucioneve. Analiza
përdor një version të ruajtur të të dhënave, pa përditësim automatik.

**Anomalia ≠ mashtrim.** Një sinjal është arsye për të shqyrtuar dokumentet,
jo përfundim se ka ndodhur shkelje. Lexoni edhe
[përdorimin e përgjegjshëm](responsible_use.md).

Për instalimin dhe nisjen e panelit, shihni [README-n kryesor](../README.md).

## Si të gjeni një tender me sinjal, në tre hapa

Në **Ballinë**, klikoni **Shiko anomalitë →**, ose hapni faqen **Anomalitë**
nga menyja anësore. Faqja ka tre hapa:

1. **Zgjidhni llojin e sinjalit.** Ka nëntë flamuj të kuq dhe dy sinjale
   statistikore, secili me numrin e tenderëve. Flamujt e kuq kontrollojnë një
   fakt të regjistruar sipas një rregulli të publikuar nga ligji, KRPP-ja ose
   një organizatë ndërkombëtare (shihni tabelën më poshtë). Sinjalet
   statistikore, «Gjasë e lartë për ankesë (model)» dhe «I pazakontë sipas
   modeleve të pambikëqyrura» (mësimi makinerik pa etiketa), nuk kanë rregull të
   publikuar. Pranë zgjedhjes shfaqet shpjegimi: çfarë është sinjali, pse ka
   rëndësi, çfarë duhet kontrolluar, çfarë nuk tregon dhe burimi i rregullit.
   **Të gjitha sinjalet** i paraqet bashkë, me tenderët me më shumë flamuj të
   kuq në krye.
2. **Zgjidhni një tender nga lista.** Lista përmban të gjithë tenderët e
   sinjalit të zgjedhur dhe renditet sipas faktit të vet: p.sh. dallimi më i
   madh nga oferta më e lirë, afati më i shkurtër, tejkalimi më i madh në €,
   grupi më i madh i tenderëve nën prag ose vlera e parashikuar më e lartë.
   Pranë titullit shfaqen shifrat e sinjalit. Mund ta ngushtoni me vitin, me vlerën e
   parashikuar ose me një fjalë nga titulli a emri i autoritetit kontraktues; kërkimi i
   gjen emrat edhe kur shkruhen pa «ë» dhe «ç». Klikoni kutinë në fillim të
   rreshtit për ta zgjedhur tenderin. **Shkarko listën (CSV)** e ruan të
   plotë, edhe kur tabela shfaq vetëm 300 rreshtat e parë.
3. **Lexoni pse u shënua.** Shpjegimi shfaqet pranë listës. Për tenderin e
   zgjedhur tregohen vlera e parashikuar, vlera sipas vendimit për dhënien e kontratës,
   numri i ofertuesve, afati për dorëzimin e ofertave dhe sa ditë pas afatit u
   mor vendimi. Për
   secilin sinjal jepen shifrat e vetë tenderit, çfarë duhet kontrolluar në
   dosje, çfarë nuk tregon sinjali dhe burimi i rregullit, me lidhje.
   **Hap njoftimin zyrtar ↗** çon te njoftimi në platformën e prokurimit
   elektronik, ku gjendet edhe historia e procedurës dhe vendimi i
   autoritetit kontraktues; kur të dhënat nuk kanë lidhje, faqja e thotë këtë. **Hap analizën
   e hollësishme të tenderit →** çon te **Sinjalet për shqyrtim (në hollësi)**.

Sinjali është arsye për ta lexuar dosjen e tenderit, jo konstatim shkeljeje.
Lista e modelit të ankesave është matur me një rezultat të jashtëm (ankesat
e regjistruara në Organin Shqyrtues të Prokurimit, OSHP). Për flamujt e kuq ka
vetëm një kontroll të kufizuar, i kryer më 1 dhjetor 2026: ndër tenderët me
ankesë, ankesat e tenderëve me flamur patën sukses po aq shpesh sa ato të
tenderëve të krahasuar pa flamur (68% kundrejt 72%, pa dallim të dukshëm).
Rezultati i ankesës dihet vetëm për 85 nga 257 tenderët me flamur, dhe ankesa
nuk arrin tenderët pa ofertues që humbi; kontrolli nuk thotë asgjë për
flamujt aty ku nuk u bë ankesë. Tabela nga e cila lexon faqja gjendet te
`data/models/anomaly_overview/tenders.csv`: një rresht për çdo tender me të
paktën një sinjal (8 524 tenderë, prej tyre 6 024 me të paktën një flamur të
kuq), me sinjalet, faktet dhe lidhjen te njoftimi zyrtar. Burimet dhe pragjet
e secilit flamur janë edhe te `manifest.json` në të njëjtën dosje.

### Flamujt e kuq dhe rregullat ku mbështeten

| Flamuri i kuq | Rregulli | Burimi | Tenderë |
|---|---|---|---:|
| Fitoi oferta shumë më e shtrenjtë | Oferta fituese të paktën 20% dhe 20 000 € mbi më të lirën, te kriteri «tenderi i përgjegjshëm me çmimin më të ulët»; pranë tregohet testi i KRPP-së për ofertën jo-normalisht të ulët | [Rregullorja e KRPP-së 001/2022](https://e-prokurimi.rks-gov.net/HOME/Documents/Legislation/SecondaryLegislation/eng/A01%20Regulation%20No.001_2022%20on%20Public%20Procurement.pdf), neni 41.3, dhe [udhëzuesi i KRPP-së](https://e-prokurimi.rks-gov.net/HOME/Documents/Legislation/Rregulloret/eng/GUIDELINE%20No.%20002_2024%20FOR%20PUBLIC%20PROCUREMENT.pdf), seksioni 11.1; [Banka Botërore (2010)](https://openknowledge.worldbank.org/server/api/core/bitstreams/932903d3-dcb1-5daa-9bbf-bd97c6973476/content), tabela 2; [Banka Botërore (2016)](https://thedocs.worldbank.org/en/doc/780841478724671583-0290022017/original/ProcurementGuidanceidentificationandtreatmentofAbnormallyLowBidsandProposals.pdf) | 311 |
| Afat shumë i shkurtër për oferta | Më pak se gjysma e afatit më të shkurtër ligjor për dorëzimin e ofertave: 10 ditë (15 për vlerë të madhe) për procedurën e hapur, 5 për kuotimin e çmimeve; vetëm kur ka ofertë ose vendim për dhënien e kontratës | [Ligji 04/L-042](https://e-prokurimi.rks-gov.net/Home/Documents/Legislation/Ligjet/eng/PPL%20consolidated.pdf), nenet 36.3, 44 dhe 46; [Komisioni Evropian (2013)](https://ec.europa.eu/regional_policy/sources/cocof/2013/cocof_13_9527_annexe_en.pdf); [OCP (2024)](https://www.open-contracting.org/wp-content/uploads/2024/12/OCP2024-RedFlagProcurement-1.pdf), R003 | 65 |
| Kontratë shumë mbi vlerën e parashikuar | Të paktën 30% dhe 10 000 € mbi vlerën e parashikuar, kur vlerat janë të krahasueshme | [Banka Botërore (2010)](https://openknowledge.worldbank.org/server/api/core/bitstreams/932903d3-dcb1-5daa-9bbf-bd97c6973476/content), tabela 2 (dallim prej 30% ndërmjet vlerës së parashikuar dhe ofertës fituese); Ligji 04/L-042, neni 62.2.1; OCP (2024), R031 | 152 |
| Kontratë e madhe pa thirrje publike | Procedurë e negociuar pa publikimin e njoftimit të kontratës për vlerë të madhe (125 000 €, ose 500 000 € për punë) | Ligji 04/L-042, neni 35; [PECK II (2017)](https://www.eeas.europa.eu/sites/default/files/20170503_corruption_risk_assessment_in_public_procurement.pdf); [Single Market Scoreboard](https://single-market-scoreboard.ec.europa.eu/node/264_en) | 472 |
| Vendim shumë i vonuar për dhënien e kontratës | Vendimi pas kufirit Q3 + 1,5 × IQR të llojit të procedurës (119 ditë për procedurën e hapur), për vlerë të paktën 10 000 €; faqja tregon edhe ankesat e regjistruara në OSHP | OCP (2024), R062; Single Market Scoreboard (mbi 120 ditë); Rregullorja e KRPP-së, neni 30 | 2 330 |
| Një ofertues, çmim afër vlerës së parashikuar | Procedurë e hapur, një ofertues, çmimi brenda 2% të vlerës së parashikuar | OCP (2024), R018; PECK II (2017); [D+ Red Flags](https://redflags.dplus.org/about/en) | 2 669 |
| Tenderë të ngjashëm pak nën pragun ligjor | Dy ose më shumë tenderë të dhënë të autoritetit kontraktues, me tituj të ngjashëm, brenda 90 ditëve, secili deri në 2% nën 10 000 €, 125 000 € ose 500 000 € | Ligji 04/L-042, nenet 16.4, 17.6, 18.5 dhe 19; OCP (2024), R011; [OLAF (2017)](https://sfc.ec.europa.eu/system/files/documents/sfc-files/fraud-public-procurement-final-20122017-ares20176254403.pdf) | 86 (39 grupe) |
| Oferta me çmim identik | Dy ose më shumë ofertues me të njëjtin çmim, të paktën 10 000 €, për të njëjtin lot | [OCP Cardinal R028](https://cardinal.readthedocs.io/en/latest/cli/indicators/R/028.html); [OECD (2009)](https://uohs.gov.cz/download/Sekce_VZ/Metodiky/Bid_rigging_guidelines_OECD_en.pdf) | 102 |
| Një operator ekonomik me pjesën më të madhe të kontratave | Fituesi mori mbi 40% të vlerës vjetore të kontratave të autoritetit kontraktues, edhe pa kontratën e tij më të madhe (të paktën 5 tenderë të autoritetit, 2 të fituesit) | OCP (2024), R040 (40% është pragu shembull i tij); OLAF (2017) | 183 |

Sinjalet statistikore: «Gjasë e lartë për ankesë (model)» — 1 380 tenderë;
«I pazakontë sipas modeleve të pambikëqyrura» — 2 388 tenderë. Flamuri «Një
ofertues, çmim afër vlerës së parashikuar» ka 2 669 tenderë; prej tyre 830 kanë
vlerë të parashikuar të paktën 100 000 €, siç tregon pamja e parazgjedhur te
**Sinjalet për shqyrtim (në hollësi)**. Sinjali «I pazakontë sipas modeleve të
pambikëqyrura» përdor katër modele të përzgjedhura (të paktën tre duhet ta
rendisin tenderin ndër 5% më të pazakontët); lista «Gjasa për ankesë nga
sinjalet e anomalive» përdor tetë detektorë dhe rregulla të njohura para
dhënies së kontratës.

Disa zgjedhje nuk i jep burimi dhe janë shpjeguar te faqja: ligji e numëron
afatin nga dita e dërgimit të njoftimit, kurse të dhënat nga dita e
publikimit, prandaj afati shënohet vetëm nën gjysmën e minimumit; afatet më
të shkurtra se një ditë nuk shënohen, sepse zakonisht janë gabim i datës;
ngjashmëria e tenderëve vlerësohet nga fjalët e titullit, pa emrin e
autoritetit dhe fjalët e përgjithshme, sepse të dhënat nuk kanë kodet e artikujve;
shuma minimale 10 000 € është zgjedhje e projektit, e barabartë me pragun e
vlerës së mesme të nenit 19, të cilin ligji nuk e kërkon për këtë qëllim; te
përqendrimi pjesa duhet të mbetet mbi 40% edhe pa kontratën më të madhe të
fituesit, që një kontratë e vetme të mos e bëjë fituesin dominues. Vonesa e
vendimit nuk matet te procedurat pa afat të publikuar për dorëzimin e ofertave. Banka
Botërore (2010) është punim kërkimor i saj, D+ dhe OCP janë organizata, jo
autoritete shtetërore.

### Kur fiton oferta shumë më e shtrenjtë

Shumica e tenderëve në të dhëna (74 304 nga 75 710) jepen me kriterin «tenderi
i përgjegjshëm me çmimin më të ulët»: fiton oferta më e lirë që i plotëson
kushtet. Kur fiton një ofertë më e shtrenjtë, ofertat më të lira nuk janë
zgjedhur, p.sh. sepse janë refuzuar në vlerësim. Refuzimi mund të jetë i
ligjshëm, p.sh. për dokumente që mungojnë ose për çmim jo-normalisht të
ulët. Raporti i vlerësimit duhet ta shpjegojë arsyen; sinjali shënon rastet
ku ia vlen ta lexoni, p.sh. kur oferta më e lirë duket se i plotësonte
kushtet. Tenderët e tjerë (1 406) jepen me kriterin «tenderi ekonomikisht më i
favorshëm», ku një ofertë më e shtrenjtë mund të fitojë me të drejtë; ata nuk
shënohen.

Sinjali shënon tenderët në të cilët oferta fituese ishte **të paktën 20% dhe
të paktën 20 000 €** më e shtrenjtë se oferta më e lirë. Dallimet më të
vogla nuk shënohen, sepse mund të vijnë nga skualifikime të zakonshme. Pragu u
caktua para shkarkimit të ofertave dhe është ruajtur te
`data/external/review_evaluation/lowest_bid/plan.json`; korrigjimet e mëvonshme
të metodës janë te `addendum-2026-11-27.json` në të njëjtën dosje, kurse
`addendum-2026-11-30.json` shton testin e KRPP-së dhe çmimet identike pa e
ndryshuar listën.

- **Burimi:** ofertat e publikuara nga KRPP-ja, të shkarkuara tender për
  tender, dhe fituesi sipas vendimit për dhënien e kontratës në të dhëna. Mbulohen tenderët e viteve
  2023–2026 me vlerë të parashikuar të paktën 100 000 € dhe me dy ose më
  shumë ofertues. Tenderët me disa lote krahasohen lot për lot; tenderi
  shfaqet me lotin që ka dallimin më të madh.
- **Numrat:** nga 4 078 tenderë, 2 543 u krahasuan. Në 1 178 prej tyre nuk
  fitoi oferta më e lirë dhe në 311 dallimi i kalonte të dy pragjet. Të tjerët
  nuk u krahasuan: 744 nuk kanë ende vendim për dhënien e kontratës në të dhëna, 377 kanë çmime të
  papërputhshme, 304 jepen me kriterin «tenderi ekonomikisht më i favorshëm»,
  94 kanë vetëm një ofertë me çmim dhe 16 kanë lote ose vendime që nuk
  përputhen me ofertat.
- **Ankesat (kontroll shtesë, jashtë planit):** te tenderët e krahasuar,
  ankesë e regjistruar në OSHP kishin 14% e atyre ku fitoi oferta më e lirë
  (197 nga 1 364), 29% e atyre ku fitoi një ofertë më e shtrenjtë nën pragje
  (251 nga 864) dhe 43% e tenderëve të listës (133 nga 311). Tri grupet
  shumojnë 2 539, jo 2 543: katër tenderë të krahasuar nuk kanë etiketë të
  ankesës (nuk hyjnë në regjistrin e ankesave). Dallimi mbetet
  edhe kur krahasohen tenderë me vlerësim të ngjashëm të modelit të ankesave:
  raporti i gjasave (ang. odds ratio) për ankesë te tenderët e listës është 2,0
  (interval besueshmërie 95%: 1,5–2,8). Ky krahasim përfshin edhe vitet 2023 dhe 2024, me të cilat modeli
  është trajnuar. Për vitin 2025, të cilin modeli nuk e ka parë gjatë
  trajnimit, raporti është 1,8, por intervali i besueshmërisë (0,99–2,9) përfshin 1, pra nuk
  e përjashton mungesën e dallimit. Ankesa bëhet pas vendimit dhe mund ta
  paraqesë ofertuesi më i lirë që humbi; kush e paraqiti nuk matet këtu.
  Lidhja tregon se këta tenderë kontestohen më shpesh, jo se është shkelur
  ndonjë rregull. Rezultati
  gjendet te `data/models/lowest_bid_review/complaints.json`.
- **Çfarë shfaqet:** oferta fituese, oferta më e lirë, dallimi në € dhe në
  përqindje, vendi i ofertës fituese sipas çmimit dhe oferta më e lirë si
  përqindje e vlerës së parashikuar. Shfaqet edhe sa nga tenderët me fitues
  të autoritetit kontraktues i ka fituar i njëjti operator ekonomik; fitoret e
  përsëritura mund të jenë të zakonshme te autoritetet kontraktuese të mëdha. Asnjë
  ofertues nuk emërtohet në listë.
- **Testi i KRPP-së për ofertën jo-normalisht të ulët:** sipas
  Rregullores 001/2022 (neni 41.3), me të paktën tri oferta, një ofertë
  quhet jo-normalisht e ulët kur është mbi 30% nën mesataren e ofertave
  dhe mbi 10% nën ofertën e dytë. Sipas shembullit të udhëzuesit të KRPP-së
  (seksioni 11.1) kjo llogaritet si mesatarja e pjesëtuar me 1,3 dhe oferta
  e dytë e pjesëtuar me 1,1. Faqja e zbaton këtë test te oferta më e lirë
  dhe tregon pragjet. Në 132 nga 311
  tenderët e listës oferta më e lirë nuk e arrinte këtë prag, prandaj
  refuzimi i saj për shkak të çmimit nuk mbështetet nga testi; në 110 e
  arrinte, dhe autoriteti mund ta ketë refuzuar me të drejtë; në 69 u
  krahasuan më pak se tri oferta. Rregullorja e zbaton testin te ofertat e
  pranueshme, të cilat nuk publikohen, prandaj përdoren të gjitha ofertat e
  krahasuara. Kur testi nuk zbatohet, faqja përdor udhëzimin e Bankës
  Botërore (2016): një ofertë 20% ose më shumë nën vlerën e parashikuar duhet
  sqaruar me ofertuesin.
- **Çfarë duhet kontrolluar:** raporti i vlerësimit të ofertave: pse nuk u
  zgjodhën ofertat më të lira dhe a i plotësonin ato kushtet e dosjes.
- **Çfarë nuk dihet:** të dhënat nuk kanë adresat e operatorëve ekonomikë, prandaj nuk
  mund të tregohet nëse fituesi është nga e njëjta komunë me autoritetin kontraktues.
  Shumat janë çmimet e ofertave të publikuara; korrigjimet gjatë vlerësimit
  dhe pagesat nuk dihen. Tenderët që nuk mund të krahasohen (pa vendim, me
  disa vendime për dhënien e kontratës për të njëjtin lot, me një ofertë të vetme me çmim ose me çmime
  të papërputhshme) nuk kanë këtë sinjal; mungesa e tij nuk do të thotë se
  fitoi oferta më e lirë.

## Faqet e panelit

Tabela më poshtë përdor emërtimet e menysë anësore.

| Faqja | Për çfarë shërben |
|---|---|
| **Ballina** | Fillon me butonin **Shiko anomalitë →**, numrin e tenderëve me sinjale dhe llojet e sinjaleve. Më poshtë paraqet numrin e tenderëve dhe autoriteteve kontraktuese, vlerën e parashikuar, tenderët me vendim për dhënien e kontratës dhe ecurinë mujore. Përfshin të gjithë bashkësinë e të dhënave. |
| **Anomalitë** | Rruga më e shkurtër te një tender me sinjal, në tre hapa: lloji i sinjalit, lista e tenderëve dhe arsyet e sinjalizimit, me lidhjen te njoftimi zyrtar. |
| **Përmbledhja** | Krahason ecurinë, kategoritë, procedurat, konkurrencën dhe shpërndarjen e vlerave sipas filtrave. Lejon shkarkimin e tenderëve të përzgjedhur në CSV. |
| **Kërko tenderë** | Kërkon sipas titullit, autoritetit kontraktues, operatorit ekonomik ose identifikuesit. Paraqet të dhënat e një tenderi, sinjalet dhe operatorët ekonomikë sipas vendimeve për dhënien e kontratës. |
| **Sinjalet për shqyrtim (në hollësi)** | Pamja e hollësishme e sinjaleve; në tekst quhet **Sinjalet për shqyrtim**. Hapet me procedurat e hapura me një ofertues dhe çmim afër vlerës së parashikuar; rendit tenderët edhe sipas modelit të ankesave dhe tregon çfarë e ngriti ose e uli vlerësimin e secilit. Shpjegon edhe sinjalet sipas rregullave dhe ofron lista sipas pragut, llojit të sinjalit ose përputhjes ndërmjet modeleve. |
| **Komunat** | Paraqet në hartë dhe krahason 38 administratat komunale sipas numrit dhe vlerës së tenderëve, pjesës së procedurave të hapura me një ofertues, ankesave të regjistruara, përzgjedhjes sipas modelit të ankesave dhe popullsisë së vitit 2024. Përqindjet kanë interval besueshmërie 95%. Përfshin vetëm tenderët ku autoriteti kontraktues është vetë komuna. |
| **Autoritetet dhe operatorët ekonomikë** | Krahason aktivitetin dhe paraqet profile të veçanta, për të gjithë periudhën. Shpjegon edhe përqendrimin e vlerës te operatorët ekonomikë dhe kufizimet e identifikimit të tyre. |
| **Si funksionon analiza** | Shpjegon hapat, rregullat dhe cilësinë e të dhënave. Dokumentacioni teknik hapet sipas nevojës. |
| **Vlerësimi i modeleve** | Tregon për çdo prag sa tenderë klasifikohen saktë: të përzgjedhur me ankesë dhe pa ankesë, ankesa jashtë përzgjedhjes dhe saktësia, krahas mungesës së përzgjedhjes. Tregon edhe sa tenderë me ankesë të regjistruar gjen modeli i ankesave dhe sa tenderë duhen shqyrtuar për këtë. Krahason edhe përzgjedhjen sipas rregullave me pikët e kombinuara dhe qëndrueshmërinë e tyre. |
| **Krahasimi i modeleve** | Tregon konfigurimet e krahasuara, modelet e përzgjedhura dhe mënyrën e përzgjedhjes. Rezultatet janë matje të brendshme, jo saktësi zbulimi të mashtrimit. |
| **Fjalori i termave** | Shpjegon termat e prokurimit dhe të mësimit makinerik, treguesit, ngjyrat dhe sinjalet. Ofron kërkim sipas termit, shembuj interpretimi dhe referenca për terminologjinë shqipe. |

## Për një analizë më të hollësishme

Hapat më poshtë përdorin faqet e tjera të panelit, për një shqyrtim më të gjerë
se tre hapat e faqes **Anomalitë**.

1. **Shihni Ballinën.** Kontrolloni periudhën dhe burimin. Hapni shpjegimin
   për mbulimin e të dhënave përpara se të interpretoni ecurinë mujore.
2. **Filtroni të dhënat në Përmbledhje.** Te **Filtro të dhënat**, zgjidhni,
   për shembull, një autoritet kontraktues dhe një vit. Krahasoni numrin dhe vlerat e tenderëve.
   Te **Konkurrenca**, shqyrtoni së bashku përqindjen e tenderëve me një ofertues
   dhe mbulimin e të dhënave për ofertuesit.
3. **Gjeni një rast te Kërko tenderë.** Shkruani një titull, emër ose numër
   tenderi; pastaj përdorni **Zgjidh nga rezultatet**. Lexoni vlerat, afatin për dorëzimin e ofertave
   dhe pjesën **Sinjalet sipas rregullave fillestare**. Tabela dhe përzgjedhësi paraqesin
   deri në 500 rezultate; ngushtoni kërkimin nëse lista është më e gjatë.
   Hapni **Vlerësimi i tenderit dhe krahasimi i vlerave** dhe zgjidhni
   **Shpjego pikët e këtij tenderi →** për të parë llogaritjen te
   **Sinjalet për shqyrtim**.
4. **Kuptoni sinjalin.** Te **Sinjalet për shqyrtim**, zgjidhni një nga
   tenderët e renditur ose vendosni OCID-in e rastit. Lexoni shpjegimin
   përpara se të interpretoni pikët. Llogaritjet teknike gjenden në seksionet
   që zgjerohen me klikim.
5. **Kontrolloni dokumentet burimore.** Mbani shënim OCID-in, filtrat dhe
   arsyen e shqyrtimit. Verifikoni njoftimet, lotet dhe vendimet në burimin
   përkatës. Nëse dëshironi vlerësim të strukturuar për punimin, ndiqni
   [protokollin e shqyrtimit manual](manual_audit_protocol.md).

Te **Listat për shqyrtim**, në faqen **Sinjalet për shqyrtim**, pamja e
parazgjedhur është **Një ofertues dhe çmim afër vlerës së parashikuar**. Ajo
paraqet procedurat e hapura në të cilat ofertoi vetëm një operator ekonomik
dhe kontrata u dha me çmim brenda 2% të vlerës së parashikuar. Zgjidhni vlerën
minimale (parazgjedhja është 100 000 €). Për çdo rast shfaqen çmimi
kundrejt vlerës së parashikuar, afati për dorëzimin e ofertave, pjesa e procedurave me një
ofertues te autoriteti, numri i rasteve të listës me të njëjtin fitues dhe
adresa e njoftimit zyrtar. Rasti nuk provon shkelje dhe nuk tregon çmim të
tepruar; për shqyrtim duhen parë kërkesat e kualifikimit dhe afati në dosjen e
tenderit. Ankesat nuk i përfshijnë këto raste, sepse ankesën e paraqet
ofertuesi që humb. Flamuri është përfshirë në kontrollin e kufizuar të 1 dhjetorit 2026 (shihni më lart), por vetëm 26 nga 54 tenderët e tij me ankesë kanë rezultat të njohur, prandaj lista nuk është vlerësuar si listë.

Pamja **Sipas modelit të ankesave** rendit tenderët sipas ngjashmërisë me
tenderët e mëparshëm që kanë pasur ankesë të regjistruar në OSHP. Pragu i
parazgjedhur është ai me **saktësinë më të lartë**: lista më e shkurtër, me
numrin më të vogël të gabimeve gjithsej (tenderë të përzgjedhur pa ankesë dhe
tenderë me ankesë jashtë përzgjedhjes). Pragjet me synim mbulimi (80%, 90% ose
95%) gjejnë më shumë ankesa, por përfshijnë shumë tenderë pa ankesë. Nën
përzgjedhës shfaqet rezultati i matur në vitin 2025 për pragun e zgjedhur;
krahasimi i plotë gjendet te **Vlerësimi i modeleve**. Për tenderin e
zgjedhur, pjesa **Çfarë e ngriti ose e uli vlerësimin e modelit?** tregon
veçoritë me ndikimin më të madh. Vlerësimi parashikon ankesë të regjistruar,
jo shkelje; një tender jashtë pragut nuk është vërtetuar i rregullt.

Pamja **Gjasa për ankesë nga sinjalet e anomalive** rendit tenderët sipas
sinjaleve të anomalive (tetë detektorë, dallimi nga tenderët e krahasueshëm
dhe rregullat që njihen para dhënies), me peshat që u mësuan nga ankesat e
viteve të mëparshme. Lista përfshin 5% e parë të tenderëve të çdo viti nga
2020. Te tenderi i zgjedhur, pjesa **Cilat sinjale e ngritën ose e ulën këtë
vlerësim?** tregon anomalitë që ka tenderi dhe peshën e secilit sinjal.
Rregullat për një ofertues marrin peshë negative, sepse ankesat vijnë nga
ofertuesit që humbin; për tenderët me një ofertues përdorni pamjet sipas
rregullave. Renditja vetëm sipas vlerës së parashikuar gjen më shumë ankesa;
kjo pamje vlen për arsyet e shpjegueshme që jep për çdo tender.

Pamja **Me përparësi për shqyrtim** shfaq tenderët që arrijnë pragun
e përparësisë sipas afatit, vlerave të krahasueshme dhe konkurrencës. Një
ofertues i regjistruar nuk shton pikë; numri i ofertuesve ruhet vetëm si
kontekst për konkurrencën. Kur vlera e krahasueshme është brenda
parashikimit dhe afati arrin referencën e zakonshme, tenderi shfaqet te
**Me përparësi të ulët**. Te **Për verifikim në burim** gjenden rastet që
kërkojnë sqarim të afatit, vlerës ose rrethanave të procedurës.
Te **Sipas pikëve të analizës fillestare** mund të riprodhohet lista e vjetër
me pragun 0,50 sipas rregullave. Pamjet e sinjaleve individuale dhe përputhjes
ndërmjet modeleve kanë kriteret e tyre. [Baza e shqyrtimit](procurement-review-foundation.md)

## Filtrat dhe shkarkimi

Filtrat e përbashkët gjenden te **Filtro të dhënat**, në faqet **Përmbledhja**,
**Kërko tenderë**, **Sinjalet për shqyrtim (në hollësi)** dhe **Komunat**. Faqja
**Anomalitë** ka filtrat e veta (viti, vlera e parashikuar, fjala kyçe). Mund të
zgjidhni vitin e publikimit, kategorinë, metodën sipas burimit, autoritetin
kontraktues dhe kufijtë e vlerës së parashikuar në €.

- Një fushë pa përzgjedhje përfshin të gjitha vlerat; **Hiq filtrat**
  heq filtrat e përbashkët. Teksti i kërkimit dhe zgjedhjet e veçanta të
  secilës faqe menaxhohen më vete.
- **E papërcaktuar** përfshin të dhënat pa klasifikim ose pa vit të njohur.
  Kur vendosni kufij në €, tenderët pa vlerë të parashikuar përjashtohen.
- **Ballina** dhe **Autoritetet dhe operatorët ekonomikë** paraqesin të gjithë bashkësinë;
  filtrat e faqeve të tjera nuk i kufizojnë këto përmbledhje.
- Kërkimi i drejtpërdrejtë me OCID e gjen tenderin në të gjithë bashkësinë,
  edhe kur ai nuk i plotëson filtrat e listës.

Te **Përmbledhja**, hapni **Shkarko të dhënat e filtruara**.
CSV-ja përfshin të gjithë tenderët që përputhen me filtrat, jo vetëm rreshtat
që duken në ekran. Emrat teknikë të kolonave ruhen për ripërdorim në analizë.

## Si të lexoni shifrat

| Treguesi | Kuptimi |
|---|---|
| **Vlera e parashikuar** | Vlera që autoriteti kontraktues ka parashikuar për tenderin. Nuk është shpenzim i kryer. |
| **Vlera sipas vendimeve për dhënien e kontratës** | Shuma e vlerave të shënuara në vendimet për dhënien e kontratës. Këto vendime nuk dëshmojnë se kontrata është nënshkruar apo zbatuar, ose se janë kryer pagesa. |
| **Me vetëm një ofertues** | Te **Përmbledhja**, përqindja llogaritet vetëm ndër tenderët me numër të publikuar ofertuesish. Mungesat përjashtohen nga baza e përqindjes. |
| **Mediana** | Vlera në mes të listës së renditur; ndikohet më pak nga disa tenderë me vlera shumë të mëdha. |
| **Pikët sipas rregullave** | Përmbledhje nga 0 në 1 e sinjaleve që shtojnë pikë, me pesha të përcaktuara nga autori. Kontrollet e cilësisë nuk shtojnë pikë. |
| **Pikët e kombinuara** | Përmbledhin renditjet e modeleve, rregullat dhe krahasimin me tenderë të ngjashëm. Shërbejnë për renditje brenda bashkësisë së analizuar. |
| **Përputhja ndërmjet modeleve** | Pamje te **Sinjalet për shqyrtim (në hollësi)**. Në versionin e përfshirë, shfaq tenderët që të paktën 3 nga 4 modelet i rendisin ndër 5% më të pazakontët. Modelet përdorin pjesërisht të njëjtat veçori, kështu që një shpjegim i përbashkët mund të ndikojë në disa rezultate njëherësh. |
| **HHI** | Përqendrimi i vlerës së vendimeve për dhënien e kontratës te operatorët ekonomikë. Vlera më të larta tregojnë përqendrim te më pak operatorë ekonomikë, sipas mënyrës së identifikimit të përdorur. Nuk mat vetvetiu konkurrencën e një tregu. |

Shenja **—** tregon vlerë të munguar ose të papërcaktueshme; nuk është zero.
Në grafikët kohorë, një muaj bosh nuk provon mungesë prokurimi. Tenderët pa
datë publikimi mund të jenë në treguesit kryesorë, por mungojnë në grafikët kohorë.

Te profilet e operatorëve ekonomikë, **Vendime për tenderë me një ofertues (%)** përdor rreshtat
e vendimeve me të dhëna të njohura. Një tender me disa vendime mund të
numërohet disa herë në këtë tregues; mos e barazoni drejtpërdrejt me
përqindjen e tenderëve në Përmbledhje.

## Çfarë mund të përfundoni nga analiza?

Pikët dhe ngjyrat ndihmojnë në përzgjedhjen e rasteve për shqyrtim.
Një vlerë prej 0,8 pikësh nuk do të thotë probabilitet 80% që të ketë mashtrim. Filtrat ndryshojnë
rastet e shfaqura, jo pikët e ruajtura; pikët mund të ndryshojnë kur
analiza rindërtohet me një bashkësi tjetër të dhënash.

Dallimi ndërmjet vlerës së parashikuar dhe vlerës sipas vendimeve për dhënien e kontratës nuk mat automatikisht
kursimet apo tejkalimin e shpenzimeve: lotet dhe vendimet e pjesshme mund t’i bëjnë
vlerat të pakrahasueshme. Gjithashtu, pa çmimet e secilës ofertë nuk mund të
përcaktohet nëse u zgjodh oferta më e lirë.

Matjet ROC-AUC dhe PR-AUC te **Krahasimi i modeleve** përdorin etiketa të
nxjerra nga rregullat. Ato matin përputhjen me këto rregulla. Qëndrueshmëria
mat sa përsëritet përzgjedhja. Vetëm vlerësimi i modelit të ankesave, te
**Vlerësimi i modeleve**, përdor një burim të jashtëm: ankesat e regjistruara
në OSHP. As ai nuk zëvendëson verifikimin e pavarur të rasteve, sepse ankesa
nuk është konstatim shkeljeje.

Emrat ose identifikuesit e operatorëve ekonomikë mund të jenë të paplotë. Një renditje
institucionesh ose operatorësh ekonomikë përshkruan të dhënat e analizuara; nuk është
renditje e ligjshmërisë apo performancës së tyre. Mungesa e sinjaleve nuk
vërteton mungesën e problemeve.

Për përkufizimet dhe kufizimet e plota, shihni [metodologjinë](methodology.md).
Për dokumentet e tjera, kthehuni te [indeksi i dokumentacionit](README.md).
