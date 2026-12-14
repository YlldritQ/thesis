"""Albanian descriptions of the published rules, for dashboard presentation only."""

RULE_TEXT_SQ: dict[str, dict[str, str]] = {
    "SINGLE_BIDDER": {
        "description": (
            "Vetëm një ofertues mori pjesë. Burimi e klasifikon procedurën jashtë grupit "
            "të procedurave të hapura standarde."
        ),
        "threshold_rationale": (
            "Rregulli kërkon saktësisht një ofertues të regjistruar. Kjo mjafton për të "
            "shqyrtuar pjesëmarrjen, por nuk provon shkelje."
        ),
        "limitations": (
            "Kontrolloni llojin e procedurës, sa kompani mund të ofertonin dhe nëse "
            "burimi përfshin të gjithë ofertuesit."
        ),
    },
    "SINGLE_BIDDER_OPEN": {
        "description": "Në një procedurë të hapur standarde mori pjesë vetëm një ofertues.",
        "threshold_rationale": (
            "Kur burimi shënon një ofertues në këtë procedurë, rregulli merr peshën 0,75. "
            "Këtë peshë e caktuam ne. Në shkallën përfundimtare, vetëm ky sinjal jep "
            "më pak se 0,5 pikë dhe nuk e arrin pragun për shqyrtim."
        ),
        "limitations": (
            "Pjesëmarrja e ulët nuk provon marrëveshje të fshehtë. Burimi nuk tregon "
            "sa kompani i plotësonin kushtet ose sa oferta u përjashtuan para publikimit."
        ),
    },
    "ZERO_BIDDER": {
        "description": "Burimi shënon zero ofertues dhe asnjë vendim për dhënien e kontratës.",
        "threshold_rationale": (
            "Të dyja kushtet duhet të plotësohen. Nëse numri i ofertuesve mungon, "
            "rregulli nuk zbatohet."
        ),
        "limitations": (
            "Kontrolloni deri ku ka arritur procedura. Ky sinjal nuk tregon se autoriteti "
            "e ka dhënë kontratën drejtpërdrejt."
        ),
    },
    "RATIO_BELOW_50": {
        "description": (
            "Shuma në vendimet për dhënien e kontratës arrin të paktën 1% të vlerës së "
            "parashikuar, por mbetet nën 50% të saj."
        ),
        "threshold_rationale": (
            "Pjesëtojmë shumën në vendime me vlerën e parashikuar. Intervalin "
            "0,01 ≤ raporti < 0,50 e zgjodhëm për këtë analizë. Nuk është prag ligjor."
        ),
        "limitations": (
            "Vendimet mund të mbulojnë vetëm disa pjesë të tenderit (lote). "
            "Para se të krahasoni shumat, verifikoni që mbulojnë të njëjtat lote."
        ),
    },
    "RATIO_ABOVE_ESTIMATE": {
        "description": (
            "Shuma në vendimet për dhënien e kontratës është nga 105% deri në 400% "
            "e vlerës së parashikuar."
        ),
        "threshold_rationale": (
            "Pjesëtojmë shumën në vendime me vlerën e parashikuar. Intervalin "
            "1,05 ≤ raporti ≤ 4,00 e zgjodhëm për këtë analizë. Nuk është prag ligjor."
        ),
        "limitations": (
            "Ky dallim nuk shton pikë. Fillimisht duhet verifikuar nëse të dyja shumat "
            "mbulojnë të njëjtat lote ose kontrata."
        ),
    },
    "IMPLAUSIBLE_ESTIMATE": {
        "description": "Shuma në vendime është mbi katërfishin e vlerës së parashikuar.",
        "threshold_rationale": (
            "Raportin mbi 4 e përdorim vetëm për të gjetur gabime të mundshme në të dhëna."
        ),
        "limitations": (
            "Kontrolloni nëse shumat i referohen të njëjtës njësi dhe janë shënuar saktë. "
            "Ky dallim nuk provon shkelje në procedurë."
        ),
    },
    "NEGATIVE_DAYS_TO_AWARD": {
        "description": "Sipas datave në arkiv, vendimi i parë u mor para mbylljes së afatit për oferta.",
        "threshold_rationale": (
            "Krahasojmë datën dhe orën e vendimit të parë për dhënien e kontratës "
            "me datën dhe orën kur përfundoi afati për oferta."
        ),
        "limitations": (
            "Verifikoni çfarë shënon secila datë në njoftim dhe nëse autoriteti e ka korrigjuar."
        ),
    },
    "ULTRA_SHORT_OPEN": {
        "description": "Një procedurë e hapur standarde la më pak se 7 ditë për dorëzimin e ofertave.",
        "threshold_rationale": (
            "Për këtë analizë zgjodhëm të kontrollojmë afatet nga 0 deri në më pak se 7 ditë. "
            "Te faqja Anomalitë, sinjali «Afat shumë i shkurtër për oferta» përdor një "
            "kriter tjetër. Ai e krahason afatin me minimumin ligjor."
        ),
        "limitations": (
            "Arkivi mund të mos përfshijë arsyet e urgjencës, korrigjimet ose përjashtimet "
            "që vlenin atëherë. Ky kontroll nuk përcakton nëse afati ishte i ligjshëm "
            "dhe nuk shton drejtpërdrejt pikë në vlerësimin e kombinuar."
        ),
    },
    "PRICE_QUOTATION_VALUE_BAND_CONFLICT": {
        "description": "Vlera e parashikuar duket e lartë për një procedurë kuotimi të çmimeve.",
        "threshold_rationale": (
            "Kontrollojmë procedurat që burimi i shënon si kuotim të çmimeve dhe që kanë "
            "vlerë të parashikuar prej të paktën 10\u00a0000\u00a0€."
        ),
        "limitations": (
            "Verifikoni llojin e procedurës, ndryshimet në dokumente dhe si janë paraqitur "
            "lotet ose marrëveshjet kornizë. Vlera më vete nuk provon shkelje."
        ),
    },
    "BUYER_NAME_ID_COLLISION": {
        "description": "I njëjti emër i autoritetit kontraktues shfaqet me disa kode identifikimi.",
        "threshold_rationale": (
            "Pasi i shkruajmë emrat në një format të njëjtë, kërkojmë emrat që lidhen "
            "me të paktën dy kode të ndryshme. Kodet bosh nuk numërohen."
        ),
        "limitations": (
            "Autoriteti mund të ketë ndërruar kodin. Mund të jenë edhe institucione të "
            "ndryshme me emra të ngjashëm. Në analizë i mbajmë veçmas."
        ),
    },
    "HIGH_VALUE_SINGLE": {
        "description": "Vetëm një ofertues mori pjesë në një nga tenderët me vlerën më të lartë në kategorinë e vet.",
        "threshold_rationale": (
            "Zgjodhëm si prag vlerën që ndan 1% të tenderëve më të mëdhenj të kategorisë "
            "(percentili i 99-të). Kërkojmë një ofertues të vetëm dhe vlerë të parashikuar "
            "të barabartë me pragun ose më të lartë."
        ),
        "limitations": (
            "Pragu varet nga tenderët në arkiv. Ky sinjal bashkon dy të dhëna që i kemi "
            "tashmë dhe nuk përbën provë të pavarur."
        ),
    },
    "END_BEFORE_START_OPEN": {
        "description": "Në një procedurë të hapur standarde, data e mbylljes del para datës së hapjes.",
        "threshold_rationale": (
            "Kontrollojmë nëse data dhe ora e mbylljes së afatit për oferta i paraprijnë "
            "datës dhe orës së fillimit."
        ),
        "limitations": (
            "Verifikoni datat në njoftimin zyrtar. Rregulli zbulon mospërputhje në të "
            "dhëna dhe nuk përcakton nëse procedura ishte e rregullt."
        ),
    },
    "LOT_VALUE_MISMATCH": {
        "description": "Shuma e vlerave të pjesëve të tenderit (loteve) ndryshon nga vlera totale e tenderit.",
        "threshold_rationale": (
            "Dallimi duhet të kalojë të dy kufijtë njëkohësisht, 100 € dhe 0,1% të vlerës së tenderit."
        ),
        "limitations": (
            "Verifikoni nëse autoriteti ka përdorur të njëjtën mënyrë llogaritjeje "
            "për secilin lot dhe për të gjithë tenderin."
        ),
    },
    "WINNER_TAKES_ALL_LARGE": {
        "description": (
            "Në një tender me disa lote dhe disa vendime, të paktën 95% e shumës "
            "në vendime i takon të njëjtit operator ekonomik."
        ),
        "threshold_rationale": (
            "Për këtë kontroll zgjodhëm tenderët me vlerë të parashikuar prej të paktën "
            "100\u00a0000\u00a0€ dhe pjesën minimale prej 95% për një operator."
        ),
        "limitations": (
            "Vendimet mund t’i lidhim me lotet vetëm nga titujt. Prandaj llogarisim "
            "pjesën e operatorit për të gjithë tenderin. Kontrolloni secilin lot në dokumente. "
            "Për caktimin e pragjeve nuk përdorëm raste me rezultate të verifikuara."
        ),
    },
    "UNAWARDED_HIGH_VALUE": {
        "description": "Për një tender me vlerë të lartë mungon vendimi për dhënien e kontratës.",
        "threshold_rationale": (
            "Kontrollojmë tenderët pa vendim të regjistruar, me vlerë të parashikuar që "
            "arrin ose kalon pragun e 5% të tenderëve më të mëdhenj në kategori "
            "(percentili i 95-të)."
        ),
        "limitations": (
            "Procedura mund të vazhdojë ende, të jetë anuluar ose të ketë përfunduar pa "
            "dhënie kontrate për arsye të ligjshme. Mungesa e vendimit nuk tregon korrupsion."
        ),
    },
}
