# Udhëzuesi i përdorimit

**Cilin tender ta kontrolloj së pari?** Te **Ballina**, zgjidhni **Shiko anomalitë →**
për të parë tenderët që kanë të paktën një arsye për kontroll. Nëse e dini
titullin ose numrin e tenderit, zgjidhni **Kërko në të gjithë tenderët →**.
Kështu mund të gjeni edhe një tender pa sinjale.

Paneli është pjesë e një punimi diplome. Përdor një kopje të ruajtur të
të dhënave publike të prokurimit në Kosovë. Nuk përditësohet automatikisht
dhe nuk është shërbim zyrtar.

**Një sinjal nuk provon shkelje.** Ai ju ndihmon të vendosni cilat dokumente
të lexoni. Shihni [si të interpretoni rezultatet](responsible_use.md) dhe
[si të hapni aplikacionin](../README.md).

## Walkthrough për prezantimin

Kur aplikacioni është hapur në kompjuterin tuaj, [niseni nga Ballina](http://localhost:8501/?walkthrough=fillimi)
ose [filloni te Anomalitë](http://localhost:8501/Gjej_anomali?walkthrough=sinjalet).
Korniza e gjelbër tregon pjesën që po shpjegohet. Te **Speaker notes** keni
një shembull se si mund ta shpjegoni me fjalët tuaja.

| Çfarë dëshironi të bëni? | Çfarë të shtypni |
|---|---|
| Të kaloni nga një hap te tjetri | **Para →** ose **← Prapa** |
| Të vazhdoni automatikisht ose të ndaleni për pyetje | **Play** ose **Pause** |
| Të shkoni te një hap i caktuar | Hapni listën te titulli dhe zgjidhni hapin. |
| Të fshihni shënimet ose t’i shfaqni sërish | **−** ose **+**. Kur i fshihni, kalimi automatik ndalet. |
| Të nisni nga fillimi ose të dilni nga Walkthrough | **↺** ose **×** |

Kur ndani ekranin, të tjerët i shohin edhe shënimet. Për të përdorur vetëm
aplikacionin, hapni [Ballinën pa Walkthrough](http://localhost:8501/).

## Si të kontrolloni një tender te Anomalitë

Nga **75 710 tenderë** në arkiv, **8 524** kanë të paktën një sinjal.
Prej tyre, **6 024** plotësojnë kushtet e një ose disa rregullave
(flamuj të kuq). **2 500** të tjerë i veçuan vetëm modelet. Një tender
mund të shfaqet në disa grupe, por në listën e plotë numërohet vetëm një herë.

1. **Zgjidhni arsyen e kontrollit.** Shihni përmbledhjen. Mund ta lini
   zgjedhjen **Të gjitha sinjalet**.
   Për të parë vetëm një lloj rasti, hapni **Filtroni sipas arsyes**.
   Te **Si ta lexoni këtë listë?** shihni si t’i kuptoni shifrat.
2. **Zgjidhni një tender.** Kërkoni me titull, numrin e tenderit ose emrin e
   institucionit. Mund të shkruani edhe pa «ë» e «ç». Kufizoni listën
   sipas vitit ose vlerës minimale të parashikuar. Klikoni kutinë në fillim
   të një rreshti. Nëse nuk zgjidhni asnjë, shihni tenderin e parë.
3. **Pse është në listë?** Lexoni tri rezultatet në krye. Çdo rregull
   i aktivizuar llogaritet si një sinjal. Votimi shton një sinjal kur të
   paktën tri nga katër modelet e veçojnë tenderin. CatBoost shton një
   sinjal kur tenderi arrin pragun e modelit të ankesave.

Për çdo gjetje, lexoni **Çfarë të kontrolloni**. Te **Burimi dhe kufizimet
e rregullit** shihni ku mbështetet kriteri. Te **Si ndryshoi vota e secilit
model?** shihni çfarë ndryshuam gjatë testit dhe si reagoi secili model.
Testi nuk e ndryshon tenderin ose votat e tij në listë. Për vlerat dhe
datat, hapni **Shumat, afatet dhe ankesat në OSHP**.

Dy tenderë mund të kenë nga dy sinjale për arsye të ndryshme.

- [Shkolla në Poqestë](http://localhost:8501/Gjej_anomali?tender=635-21-983-5-2-1)
  ka një flamur të kuq dhe një sinjal nga votimi. Vendimi erdhi pas
  245 ditësh, mbi pragun prej rreth 119 ditësh për atë procedurë. Kontrolloni
  nëse pati pezullim ose rivlerësim gjatë pritjes. Për sinjalin tjetër
  kontrolloni si u numëruan 14 ofertuesit në procesverbal.
- [Objekti i MBPZHR-së](http://localhost:8501/Gjej_anomali?tender=203-25-8175-5-1-1)
  ka dy sinjale nga modelet. Tri modele e veçuan në votim dhe CatBoost
  e përzgjodhi veçmas. Asnjë nga nëntë rregullat nuk u aktivizua.
  Në arkiv mungon vendimi. Kontrolloni statusin e procedurës në e-Prokurimi.

Përdorni **Hap njoftimin zyrtar ↗** për të parë dokumentet në e-Prokurimi.
Nëse lidhja mungon, kërkoni numrin e prokurimit. Për shembull, nga
`ocds-uhzcmx-210-25-8078-1-2-1` merrni pjesën `210-25-8078-1-2-1`.
Ruajeni identifikuesin e plotë (**OCID**) për ta gjetur përsëri në panel.

Me **Hap analizën e hollësishme të tenderit →** kaloni te llogaritjet
për të njëjtin tender. Nga **Kërko tenderë** arrini aty edhe me **Shpjego
pikët e këtij tenderi →**.

**Shkarko listën (CSV)** ruan të gjithë tenderët që përputhen me filtrat.
Në ekran shfaqen deri në 300 rreshta. Për t’u kthyer te lista e plotë,
shtypni **Pastro filtrat dhe kërkimin**.

### Dy raste që mund t’i hapni vetë

Zgjidhni **Të gjitha sinjalet**, pa kufi viti ose vlere. Te **Hapni një shembull**
zgjidhni **Liceu Artistik** ose **Brezovicë**. Mund t’i gjeni edhe duke kërkuar në titull.

| Kërkoni në titull | Pse doli tenderi? | Çfarë ia vlen të kontrolloni? |
|---|---|---|
| `Liceut Artistik` | Asnjë flamur i kuq. Modeli i ankesave i dha rreth 0,67 pikë, mbi pragun fillestar prej rreth 0,53. | Hapni ankesën e regjistruar për tenderin `616-25-4150-5-1-1`. Çfarë kundërshtoi kompania? |
| `Transformatorit për furnizim` | Në Brezovicë ofertoi vetëm një kompani. Institucioni parashikoi 16 500 € dhe në vendim figurojnë 16 496,40 €. Dallimi është vetëm 3,60 €. | Lexoni kushtet e kualifikimit dhe ankesën 940/25. Çfarë përvoje kërkoi institucioni dhe si lidhej ajo me furnizimin? |

Për të dy tenderët kishte nga një ankesë në Organin Shqyrtues të Prokurimit
(OSHP). Tenderi për transformatorin mori vetëm 0,021 pikë. Ai mbeti
jashtë edhe listës më të gjerë të modelit. Në panel e gjejmë falë rregullit
për një ofertues me çmim afër vlerës së parashikuar.

## Si t’i lexoni rezultatet e modelit të ankesave

**Sa dosje keni kohë të lexoni?** Te **Vlerësimi i modeleve** mund të
krahasoni lista të madhësive të ndryshme. Modeli i jep çdo tenderi pikë
(**score**). Pragu (**threshold**) është minimumi i pikëve për të hyrë
në listë. Kur e ulim pragun, lista zgjatet.

Në vitin 2025 mundëm të krahasonim **9 049 tenderë** me regjistrin e OSHP-së.
**723** kishin të paktën një ankesë. Edhe kur ka disa ankesa për të njëjtin
tender, atë e numërojmë vetëm një herë.

| Lista | Dosje për kontroll | Me ankesë në listë | Pa ankesë në listë | Me ankesë jashtë listës |
|---|---:|---:|---:|---:|
| Fillestare, me më pak gabime gjatë zhvillimit | 162 | 99 | 63 | 624 |
| E zgjeruar, me synim mbulimi 95% | 4 130 | 689 | 3 441 | 34 |

- **Recall** tregon sa nga të gjithë tenderët me ankesë gjetëm.
  Në listën fillestare gjetëm 99 nga 723 (13,7%). Në listën e zgjeruar gjetëm
  689 nga 723 (95,3%).
- **Precision** tregon sa nga dosjet e zgjedhura kishin ankesë.
  Në listën fillestare ishin 99 nga 162 (61,1%). Në listën e zgjeruar ishin
  689 nga 4 130 (16,7%).
- **Accuracy** shpreh sa nga të gjithë tenderët i klasifikuam saktë.
  Numërojmë ata me ankesë brenda listës dhe ata pa ankesë jashtë saj.
  Lista fillestare arrin 92,4%. Edhe një listë bosh do të arrinte 92,0%,
  sepse shumica e tenderëve nuk kanë ankesë të regjistruar.

**Pse te Anomalitë dalin 165 në vend të 162?** Me pragun fillestar modeli
zgjodhi 165 tenderë nga i gjithë arkivi i vitit 2025. Për tre prej tyre
nuk mundëm të verifikonim në regjistër nëse kishin ankesë. Prandaj në
vlerësim përfshimë 162.

### Si t’i krahasoni dy metoda me të njëjtin numër dosjesh

Te **Si funksionon analiza**, hapni **Diagramet e sistemit dhe rezultatet
e studimit** dhe zgjidhni **Krahasimi për 2025**. Këtë herë secila metodë
zgjedh **3 009 dosje**. Nëse fillojmë me vlerat e parashikuara më të larta,
gjejmë 581 tenderë me ankesë. Modeli i ankesave (CatBoost v2) gjen 645,
pra **64 më shumë** me të njëjtën ngarkesë. Këtu mbulimi (**recall**)
është 645 nga 723 (89,2%) dhe **precision** është 645 nga 3 009 (21,4%).

Modelin e trajnuam me vitet 2020–2024. Disa rezultate të vitit 2025 i kishim
parë para se të zgjidhnim pragun fillestar. Duhet një vit i ri për të parë
nëse rezultatet përsëriten. [Si u testua modeli](review-ranking-experiment.md)

## Ku të shkoni më pas

| Faqja në menynë anësore | Çfarë mund të bëni |
|---|---|
| **Ballina** | Shihni çfarë periudhe mbulon arkivi. Te karta e një sinjali, zgjidhni **Shiko listën →**. |
| **Anomalitë** | Gjeni një tender dhe dokumentet që ia vlen të kontrolloni. |
| **Kërko tenderë** | Kërkoni sipas titullit, numrit, institucionit ose operatorit ekonomik. **Zgjidh nga rezultatet** shfaq deri në 500 raste. |
| **Përmbledhja** | Krahasoni vitet, kategoritë, procedurat dhe konkurrencën. Shkarkoni listën e filtruar. |
| **Autoritetet dhe operatorët ekonomikë** | Shihni historikun e një institucioni ose kompanie dhe si ndahet vlera e vendimeve mes fituesve. |
| **Komunat** | Krahasoni 38 administratat komunale në hartë. Përfshihen vetëm tenderët që i shpalli vetë komuna. Përqindjet shoqërohen me interval besimi 95%. |
| **Sinjalet për shqyrtim (në hollësi)** | Ndryshoni pragun, krahasoni renditjet ose shihni çfarë ia rriti apo uli pikët një tenderi. |
| **Si funksionon analiza** | Ndiqni në diagrame si përpunohen të dhënat, si zgjidhen tenderët dhe si u testua modeli. |
| **Vlerësimi i modeleve** | Shihni sa dosje zgjodhi modeli dhe sa tenderë me ankesë mbetën jashtë listës. |
| **Krahasimi i modeleve** | Shihni cilat modele veçojnë tenderë të pazakontë, sa pajtohen me rregullat dhe sa shpesh përsëritet përzgjedhja. |
| **Fjalori i termave** | Kërkoni një term të prokurimit ose të analizës dhe lexoni shembullin. |

### Filtrat dhe shkarkimi

Te **Filtro të dhënat** mund të zgjidhni vitin e publikimit, kategorinë,
metodën, institucionin dhe kufijtë e vlerës së parashikuar. Këta filtra
përdoren te **Përmbledhja**, **Kërko tenderë**, **Sinjalet për shqyrtim
(në hollësi)** dhe **Komunat**.

- Një fushë bosh përfshin të gjitha vlerat. **Hiq filtrat** pastron filtrat
  e përbashkët. Kërkimin me tekst dhe zgjedhjet e veçanta i ndryshoni në
  faqen ku i vendosët.
- **E papërcaktuar** përfshin rastet pa klasifikim ose pa vit. Kur caktoni
  kufij në euro, tenderët pa vlerë të parashikuar mbeten jashtë listës.
- **Anomalitë** ka filtra të veçantë. **Ballina** dhe **Autoritetet dhe
  operatorët ekonomikë** tregojnë gjithë arkivin. Kërkimi i drejtpërdrejtë
  me OCID e gjen tenderin edhe jashtë filtrave të listës.
- Te **Përmbledhja**, hapni **Shkarko të dhënat e filtruara**. Skedari CSV
  i ruan të gjithë rreshtat e filtruar dhe emrat teknikë të kolonave.

### Si të zgjidhni një listë për shqyrtim

Te **Sinjalet për shqyrtim (në hollësi)** hapni **Listat për shqyrtim**.
Mund të shkoni edhe drejtpërdrejt te një rast me OCID.

| Çfarë po kërkoni? | Çfarë të zgjidhni |
|---|---|
| Një procedurë të hapur ku ofertoi vetëm një kompani | **Një ofertues dhe çmim afër vlerës së parashikuar**. Çmimi në vendim duhet të jetë brenda 2% të parashikimit. Nga 2 669 raste, 830 kanë vlerë të parashikuar prej të paktën 100 000 €, kufiri fillestar i kësaj pamjeje. |
| Tenderë që u ngjajnë rasteve me ankesë | **Sipas modelit të ankesave**. Ndryshoni pragun dhe shihni rezultatin e matur për 2025. Te tenderi i zgjedhur shihni cilat të dhëna ndikuan te pikët. |
| Sa ndihmojnë anomalitë për të gjetur ankesa | **Renditja sipas sinjaleve të lidhura me ankesa**. Ky eksperiment përdor tetë detektorë, krahasimin me tenderë të ngjashëm dhe rregullat që njiheshin para dhënies së kontratës. |
| Afate ose vlera që duhen kontrolluar | **Me përparësi për shqyrtim**, **Për verifikim në burim** ose **Me përparësi të ulët**. Vetëm fakti që kishte një ofertues nuk shton pikë përparësie. |
| Renditjen fillestare të projektit | **Sipas pikëve të analizës fillestare (rregulla dhe modele)**. Te **Rendit sipas** zgjidhni pikët e rregullave me pragun 0,50 ose krahasoni pikët e kombinuara. |
| Raste që i veçuan disa modele | **Përputhja ndërmjet modeleve**. Të paktën 3 nga 4 modele e renditën tenderin mes 5% më të pazakontëve. |

Eksperimenti me tetë detektorë përdor ankesa të mëparshme për t’i caktuar
peshën secilit sinjal. Lista merr 5% e parë të secilit vit duke filluar nga
2020. Në vitin 2025, 20,8% e kësaj liste kishin ankesë. Renditja vetëm
sipas vlerës së parashikuar gjeti më shumë raste me ankesë (34,7%).
Modeli i ankesave v2 arriti 50,3% me të njëjtën madhësi liste.

Për mënyrën e llogaritjes shihni [bazën e shqyrtimit](procurement-review-foundation.md).
Për të dokumentuar verifikimin e një rasti ndiqni
[protokollin e shqyrtimit manual](manual_audit_protocol.md).

## Nëntë flamujt e kuq

Në tabelë shihni çfarë kontrollon aplikacioni dhe sa tenderë e plotësojnë
secilin kusht. Disa pragje i kemi zgjedhur për këtë analizë. Burimet më
poshtë shpjegojnë arsyen e kontrollit.

| Flamuri i kuq | Kur hyn një tender në listë? | Tenderë | Burimi |
|---|---|---:|---|
| Fitoi një ofertë më e shtrenjtë | Oferta fituese e kalon më të lirën me të paktën 20% dhe 20 000 €. Kriteri është çmimi më i ulët ndër ofertat që plotësojnë kushtet. | 311 | KRPP, neni 41.3 dhe udhëzuesi 11.1. Banka Botërore 2010 dhe 2016. |
| Afat shumë i shkurtër për oferta | Nga publikimi deri te afati kaloi më pak se gjysma e minimumit për procedurën. Duhet të ketë ofertë ose vendim. | 65 | Ligji, nenet 36.3, 44 dhe 46. Komisioni Evropian. OCP R003. |
| Kontratë shumë mbi vlerën e parashikuar | Shuma në vendim e kalon parashikimin me të paktën 30% dhe 10 000 €. Vlerat duhet të jenë të krahasueshme. | 152 | Banka Botërore 2010, tabela 2. Ligji, neni 62.2.1. OCP R031. |
| Kontratë e madhe pa thirrje publike | Institucioni negocioi pa thirrje publike. Vlera e parashikuar arrin të paktën 125 000 € për furnizime e shërbime ose 500 000 € për punë. | 472 | Ligji, neni 35. PECK II. Single Market Scoreboard. |
| Vendim shumë i vonuar për dhënien e kontratës | Vlera e parashikuar është të paktën 10 000 € dhe pritja pas afatit i kalon kufijtë tipikë të procedurës. Për procedurat e hapura kufiri është 119,4 ditë. | 2 330 | OCP R062. Single Market Scoreboard. KRPP, neni 30. |
| Një ofertues, çmim afër vlerës së parashikuar | Në procedurë të hapur ofertoi një kompani. Çmimi në vendim ndryshon nga parashikimi për jo më shumë se 2%. | 2 669 | OCP R018. PECK II. D+. |
| Tenderë të ngjashëm pak nën pragun ligjor | Brenda 90 ditëve i njëjti institucion shpalli të paktën dy tenderë të ngjashëm me fitues. Secili është deri në 2% nën të njëjtin prag prej 10 000 €, 125 000 € ose 500 000 €. | 86 në 39 grupe | Ligji, nenet 16.4, 17.6, 18.5 dhe 19. OCP R011. OLAF. |
| Oferta me çmim identik | Të paktën dy ofertues dhanë të njëjtin çmim, nga 10 000 € e lart, për të njëjtën pjesë të tenderit (lot). | 102 | OCP Cardinal R028. OECD. |
| Një fitues merr mbi 40% të vlerës së kontratave | Pjesa vjetore e fituesit te një institucion mbetet mbi 40% edhe pasi heqim kontratën e tij më të madhe. Institucioni ka të paktën 5 tenderë me fitues dhe i njëjti fitues ka të paktën 2. | 183 | OCP R040. OLAF. |

**Dy sinjalet e modeleve** mund të shfaqen edhe kur tenderi nuk ka flamur.
**Përzgjedhur nga modeli i ankesave** përfshin 1 380 tenderë në gjithë arkivin.
**Tender i pazakontë sipas modeleve** përfshin 2 388 tenderë që i veçuan
të paktën 3 nga 4 modelet. Këto lista mbivendosen me
njëra-tjetrën dhe me flamujt e kuq.

### Pse e veçuan modelet një tender?

Te **Anomalitë**, me filtrat fillestarë, hapni **Hapni një shembull** dhe zgjidhni **Shkollat e Istogut**.
Te **Pse e veçuan modelet?** krahasoni dosjen me provën që kemi bërë në një
kopje. I njëjti operator figuron në 19 vendime nga 468 € për lot. Kur
zëvendësuam 19 lotet dhe 19 vendimet me nga një, votat ranë nga katër në
zero. Në dosje verifikoni nëse lejohej ofertimi për një lot të vetëm.
Paketat e njëjta të internetit mund të kenë të njëjtin çmim.

Hapni **Si ndryshoi vota e secilit model?** për të parë votat para dhe
pas ndryshimit, burimin e krahasimit dhe rezultatet e gjashtë provave.
Krahasimi mat si reagojnë modelet ndaj një grupi të dhënash. Në disa raste
tenderi i mban të paktën tri vota në çdo provë. Atëherë nuk mund të
veçojmë një shkak të vetëm.

Kur tenderin e përzgjedh **CatBoost**, lexoni cilat të dhëna ia rritën ose ia
ulën më shumë pikët sipas SHAP dhe cilin dokument ia vlen të kontrolloni.
Për arsyen dhe rezultatin e një ankese shihni dokumentet e OSHP-së.

### Si i caktuam kufijtë

- **Afati për oferta.** Krahasojmë me 10 ditë për procedurën e hapur,
  15 për vlerë të madhe dhe 5 për kuotimin e çmimeve. Ligji e llogarit
  afatin nga dërgimi i njoftimit. Arkivi jep datën e publikimit. Prandaj
  shënojmë vetëm afatet nën gjysmën e minimumit. Afatet nën një ditë
  shpesh tregojnë gabim në datë dhe i përjashtojmë.
- **Vonesa.** Matim ditët nga afati për oferta deri te vendimi. Kufirin
  e llogarisim për çdo lloj procedure me formulën `Q3 + 1,5 × IQR`.
  Q3 është vlera nën të cilën bien 75% e pritjeve. IQR është diferenca
  mes kuartilit të tretë dhe të parë. Kur afati mungon, nuk matim vonesën.
- **Titujt e ngjashëm.** Kodet e artikujve mungojnë. Krahasojmë fjalët e
  titullit pasi heqim emrin e institucionit dhe fjalët e përgjithshme.
- **Vlerat.** Minimumin 10 000 € e zgjodhëm në projekt. Ai përkon me
  pragun e nenit 19, por ligji nuk e kërkon për këto kontrolle.
  Te përqendrimi përdorim shembullin 40% të OCP-së. Heqim kontratën më
  të madhe për të parë nëse rezultati varet nga një kontratë e vetme.

### Pse mund të fitojë një ofertë më e shtrenjtë?

Te 74 304 nga 75 710 tenderët, kriteri është «tenderi i përgjegjshëm me
çmimin më të ulët». Fiton oferta më e lirë **që i plotëson kushtet**.
Një ofertë më e lirë mund të ketë dokumente të paplota ose çmim jashtëzakonisht
të ulët. Kontrolloni arsyen në raportin e vlerësimit. Për 1 406 tenderët me
kriterin «tenderi ekonomikisht më i favorshëm», ky kontroll nuk zbatohet.

Për vitet 2023–2026 morëm ofertat e publikuara nga Komisioni Rregullativ i
Prokurimit Publik (KRPP) për 4 078 tenderë me vlerë të parashikuar nga
100 000 € dhe të paktën dy ofertues. Krahasuam
ofertat për të njëjtin lot. Kur kishte disa lote, shfaqëm atë me dallimin
më të madh.

| Çfarë mundëm të krahasonim? | Tenderë |
|---|---:|
| Krahasimi ishte i mundur | 2 543 |
| Mungonte vendimi në arkiv | 744 |
| Çmimet nuk ishin të krahasueshme | 377 |
| Kriteri përfshinte edhe faktorë të tjerë përveç çmimit | 304 |
| Kishte vetëm një ofertë me çmim | 94 |
| Lotet ose vendimet nuk përputheshin me ofertat | 16 |

Në 1 178 nga 2 543 tenderët fitoi një ofertë më e shtrenjtë. Në 311 raste
dallimi arriti të dy kufijtë, 20% dhe 20 000 €. Paneli tregon të dy çmimet,
dallimin, vendin e fituesit sipas çmimit dhe sa herë fitoi i njëjti operator
te institucioni. Fitoret e përsëritura mund të jenë të zakonshme te një
institucion me shumë tenderë. Lista nuk publikon emrat e ofertuesve.

Në arkiv mungojnë adresat e operatorëve, korrigjimet e çmimeve gjatë
vlerësimit dhe pagesat. Mungesa e sinjalit mund të vijë nga të dhëna të
pamjaftueshme për krahasim.

#### A ishte çmimi më i ulët jashtëzakonisht i ulët?

Sipas shembullit të KRPP-së, kur ka të paktën tri oferta, kontrollojmë nëse
oferta më e lirë bie nën **të dy kufijtë**. Njërin e marrim duke pjesëtuar
mesataren e çmimeve me 1,3 dhe tjetrin duke pjesëtuar çmimin e dytë më të
ulët me 1,1. Nga 311 raste, 110 plotësuan kushtet, 132 nuk i plotësuan dhe
69 kishin më pak se tri oferta.

KRPP-ja e zbaton testin te ofertat e pranueshme. Në arkiv nuk dimë cilat
u pranuan, ndaj përdorim të gjitha ofertat e krahasueshme. Kur testi nuk
zbatohet, përdorim udhëzimin e Bankës Botërore për të kërkuar sqarim kur
çmimi është të paktën 20% nën vlerën e parashikuar. Dokumentet e vlerësimit
tregojnë si e trajtoi në të vërtetë institucioni ofertën.

#### A pati më shumë ankesa?

Për 2 539 nga 2 543 tenderët e krahasuar mundëm të verifikonim nëse kishte
ankesë të regjistruar në OSHP. Ky krahasim u shtua pas planit fillestar.

| Çfarë ndodhi? | Tenderë me ankesë | Përqindja |
|---|---:|---:|
| Fitoi oferta më e lirë | 197 nga 1 364 | 14% |
| Fitoi një ofertë më e shtrenjtë, por dallimi nuk i arriti të dy kufijtë | 251 nga 864 | 29% |
| Dallimi i arriti të dy kufijtë | 133 nga 311 | 43% |

Tenderët e grupit të fundit u kundërshtuan më shpesh. Ky krahasim nuk
tregon se kush u ankua, pse u ankua ose nëse pati shkelje.

Kur krahasuam tenderë me pikë të ngjashme nga modeli i ankesave, raporti
i gjasave (**odds ratio**) për grupin e fundit ndaj të tjerëve ishte 2,0
(intervali i besimit 95% nga 1,5 në 2,8). Këtu hyjnë edhe vitet 2023 dhe 2024
që i përdorëm në trajnim. Vetëm për vitin 2025 raporti ishte 1,8. Intervali
nga 0,99 në 2,9 përfshin 1, ndaj të dhënat e atij viti nuk e përjashtojnë
mundësinë që grupet të mos dallojnë.

### Burimet dhe të dhënat për verifikim

- [Ligji 04/L-042](https://e-prokurimi.rks-gov.net/Home/Documents/Legislation/Ligjet/eng/PPL%20consolidated.pdf),
  [Rregullorja 001/2022 e KRPP-së](https://e-prokurimi.rks-gov.net/HOME/Documents/Legislation/SecondaryLegislation/eng/A01%20Regulation%20No.001_2022%20on%20Public%20Procurement.pdf)
  dhe [udhëzuesi 002/2024 i KRPP-së](https://e-prokurimi.rks-gov.net/HOME/Documents/Legislation/Rregulloret/eng/GUIDELINE%20No.%20002_2024%20FOR%20PUBLIC%20PROCUREMENT.pdf).
- [Studimi i Bankës Botërore (2010), tabela 2](https://openknowledge.worldbank.org/server/api/core/bitstreams/932903d3-dcb1-5daa-9bbf-bd97c6973476/content)
  dhe [udhëzimi për ofertat jashtëzakonisht të ulëta (2016)](https://thedocs.worldbank.org/en/doc/780841478724671583-0290022017/original/ProcurementGuidanceidentificationandtreatmentofAbnormallyLowBidsandProposals.pdf).
- [Komisioni Evropian (2013)](https://ec.europa.eu/regional_policy/sources/cocof/2013/cocof_13_9527_annexe_en.pdf),
  [Single Market Scoreboard](https://single-market-scoreboard.ec.europa.eu/node/264_en),
  [PECK II (2017)](https://www.eeas.europa.eu/sites/default/files/20170503_corruption_risk_assessment_in_public_procurement.pdf),
  [OLAF (2017)](https://sfc.ec.europa.eu/system/files/documents/sfc-files/fraud-public-procurement-final-20122017-ares20176254403.pdf)
  dhe [OECD (2009)](https://uohs.gov.cz/download/Sekce_VZ/Metodiky/Bid_rigging_guidelines_OECD_en.pdf).
- [Open Contracting Partnership (OCP, 2024)](https://www.open-contracting.org/wp-content/uploads/2024/12/OCP2024-RedFlagProcurement-1.pdf),
  [OCP Cardinal R028](https://cardinal.readthedocs.io/en/latest/cli/indicators/R/028.html)
  dhe [D+ Red Flags](https://redflags.dplus.org/about/en) ofrojnë tregues për shqyrtim.
- Te `data/models/anomaly_overview/` gjeni listën `tenders.csv` dhe
  burimet e pragjet në `manifest.json`. Për krahasimin e ofertave shihni
  `data/external/review_evaluation/lowest_bid/plan.json` dhe ndryshimet
  `addendum-2026-11-27.json` e `addendum-2026-11-30.json`. Rezultatet për
  ankesat gjenden te `data/models/lowest_bid_review/complaints.json`.

Për kufizimet e analizës lexoni [Përdorimi i përgjegjshëm](responsible_use.md).
Për hollësitë teknike shihni [metodologjinë](methodology.md) dhe
[indeksin e dokumentacionit](README.md).
