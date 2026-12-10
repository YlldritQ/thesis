# Krahasimi i Modeleve — Leaderboard

_Gjeneruar_: `2026-11-12T13:24:15.542789+00:00`  ·  _gjurma e të dhënave_: `2e883474b3a99ce7`  ·  konfigurime të dështuara: 0

## Protokolli

* **Të pambikëqyrur**: AUC proxy ndaj etiketave të rregullave (pragje 0.4 dhe 0.7), precision@500 ndaj etiketave strikte, Spearman me `rule_score`, stabilitet bootstrap (Jaccard i bashkësive top-5 % mbi ri-përshtatje në 80 % mostra), konsistencë seed-esh për familjet stokastike.
* **Formula e renditjes**: `0.45×proxy_auc_07 + 0.35×stability_jaccard + 0.20×seed_consistency`.
* **Përsëritjet**: 4 ri-përshtatje bootstrap dhe 2 seeds shtesë për familjet stokastike; këto janë kontrolle të kufizuara përsëritshmërie, jo intervale pasigurie.
* **Të mbikëqyrur**: CV e shtresëzuar 5-fold × 2 seeds (ROC-AUC, PR-AUC, Brier) + kontroll kohor i besnikërisë ndaj rregullave (trajnim ≤ 2023, test ≥ 2024) + ECE e kalibrimit.

## ⚠️ Kufizime metodologjike (lexo para përdorimit)

1. Etiketat proxy vijnë nga shtresa e rregullave — metrikat masin **pajtimin me rregullat**, jo mashtrimin real. Asnjë model këtu nuk 'zbulon mashtrim'; ato renditin rekorde tenderi për **rishikim njerëzor**.
2. Ndarja kohore përdor të njëjtat etiketa proxy të derivuara nga rregullat dhe veçori që mbivendosen fort me to. Prandaj OOT mat vetëm besnikëri kohore ndaj proxy-t; nuk mat gjeneralizim të zbulimit. Disa statistika kontekstuale llogariten mbi snapshot-in e plotë.
3. Stabiliteti dhe konsistenca e seed-eve ndihmojnë të vlerësohet riprodhueshmëria e renditjes në këtë snapshot; ato nuk tregojnë saktësi rezultati ose gatishmëri për përdorim operacional.
4. Skenarët alternativë të peshave dhe renditja precision@K më poshtë janë ndjeshmëri e renditjes ndaj proxy-ve, jo validim ndaj rezultateve të jashtme.

## Detektorët e pambikëqyrur (renditur sipas pikës së përbërë)

| Modeli                     | Parametrat            |   Pika e përbërë |   AUC(0.7) |   AUC(0.4) |   Prec@500 |   Stabiliteti |   Konsist. seed |   Spearman(rregulla) |   Koha e trajnimit (s) |
|:---------------------------|:----------------------|-----------------:|-----------:|-----------:|-----------:|--------------:|----------------:|---------------------:|-----------------------:|
| One-Class SVM              | {"nu": 0.1}           |           0.9248 |     0.9088 |     0.8143 |      0.002 |        0.9042 |          0.9969 |               0.1955 |                   0.82 |
| One-Class SVM              | {"nu": 0.05}          |           0.8991 |     0.9101 |     0.7966 |      0.002 |        0.833  |          0.9902 |               0.2474 |                   0.45 |
| Isolation Forest           | {"n_estimators": 500} |           0.8939 |     0.9039 |     0.8686 |      0     |        0.8231 |          0.9953 |              -0.0326 |                   1.76 |
| HBOS (histogram)           | {"n_bins": 50}        |           0.8759 |     0.8445 |     0.8424 |      0     |        0.8455 |          1      |              -0.2783 |                   0.18 |
| Distanca KNN               | {"n_neighbors": 20}   |           0.874  |     0.8543 |     0.8931 |      0.002 |        0.8328 |          0.9907 |              -0.2866 |                   0.14 |
| Isolation Forest           | {"n_estimators": 300} |           0.8722 |     0.8992 |     0.8609 |      0     |        0.7691 |          0.9921 |              -0.0364 |                   1.16 |
| Distanca KNN               | {"n_neighbors": 10}   |           0.863  |     0.8512 |     0.8958 |      0.002 |        0.8096 |          0.9832 |              -0.2999 |                   0.14 |
| One-Class SVM              | {"nu": 0.03}          |           0.8625 |     0.8849 |     0.739  |      0.002 |        0.7638 |          0.9847 |               0.3048 |                   0.36 |
| Elliptic Envelope          | {}                    |           0.8506 |     0.8507 |     0.9098 |      0.002 |        0.7658 |          0.9988 |              -0.1187 |                  17.88 |
| HBOS (histogram)           | {"n_bins": 20}        |           0.8472 |     0.8486 |     0.7537 |      0     |        0.7581 |          1      |              -0.1463 |                   0.18 |
| Distanca KNN               | {"n_neighbors": 5}    |           0.8385 |     0.84   |     0.8901 |      0.002 |        0.7619 |          0.969  |              -0.3041 |                   0.17 |
| Isolation Forest           | {"n_estimators": 100} |           0.8383 |     0.9041 |     0.8657 |      0.004 |        0.6765 |          0.9733 |              -0.0682 |                   0.53 |
| Gabimi i rindërtimit PCA   | {"n_components": 10}  |           0.826  |     0.7383 |     0.7374 |      0     |        0.8393 |          1      |               0.0433 |                   3.1  |
| Local Outlier Factor (LOF) | {"n_neighbors": 100}  |           0.8181 |     0.8733 |     0.8941 |      0.002 |        0.6432 |          1      |              -0.0105 |                   3.73 |
| Local Outlier Factor (LOF) | {"n_neighbors": 50}   |           0.8056 |     0.8784 |     0.8866 |      0.006 |        0.601  |          1      |               0.0024 |                   3.15 |
| HBOS (histogram)           | {"n_bins": 10}        |           0.8055 |     0.8629 |     0.6922 |      0     |        0.6207 |          1      |              -0.0008 |                   0.19 |
| Gabimi i rindërtimit PCA   | {"n_components": 5}   |           0.7973 |     0.6986 |     0.6805 |      0     |        0.8083 |          1      |               0.0051 |                   3.53 |
| Gabimi i rindërtimit PCA   | {"n_components": 15}  |           0.7865 |     0.8618 |     0.8311 |      0.004 |        0.5678 |          1      |               0.0062 |                   4.04 |
| Local Outlier Factor (LOF) | {"n_neighbors": 30}   |           0.7806 |     0.8686 |     0.8448 |      0.006 |        0.5421 |          1      |               0.0089 |                   3.21 |
| Gaussian Mixture (GMM)     | {"n_components": 2}   |           0.7716 |     0.6913 |     0.808  |      0.002 |        0.9464 |          0.6468 |               0.1424 |                   2.41 |
| Gaussian Mixture (GMM)     | {"n_components": 8}   |           0.7656 |     0.9102 |     0.9199 |      0.004 |        0.6204 |          0.6945 |               0.0726 |                  14.07 |
| Gaussian Mixture (GMM)     | {"n_components": 4}   |           0.7209 |     0.9044 |     0.9309 |      0.002 |        0.485  |          0.7209 |              -0.1903 |                  26.35 |
| Local Outlier Factor (LOF) | {"n_neighbors": 10}   |           0.6522 |     0.7232 |     0.6609 |      0.002 |        0.3621 |          1      |               0.0027 |                   2.88 |

## Klasifikuesit proxy (renditur sipas besnikërisë kohore ROC-AUC)

| Modeli               | Parametrat                                               |   OOT ROC-AUC |   OOT PR-AUC |   OOT ECE |   CV ROC-AUC |   ±std |   CV PR-AUC |   CV Brier |   Koha (s) |
|:---------------------|:---------------------------------------------------------|--------------:|-------------:|----------:|-------------:|-------:|------------:|-----------:|-----------:|
| HistGradientBoosting | {"learning_rate": 0.05, "max_depth": 4, "max_iter": 300} |        1      |       0.9899 |    0.0003 |       1      | 0      |      0.9896 |     0.0004 |      12.61 |
| HistGradientBoosting | {"learning_rate": 0.08, "max_depth": 4, "max_iter": 300} |        1      |       0.9892 |    0.0003 |       1      | 0      |      0.9888 |     0.0003 |       6.52 |
| Random Forest        | {"max_depth": null, "n_estimators": 200}                 |        1      |       0.9917 |    0.0002 |       1      | 0      |      0.9993 |     0.0001 |       9.73 |
| HistGradientBoosting | {"learning_rate": 0.05, "max_depth": 3, "max_iter": 300} |        0.9999 |       0.9864 |    0.0011 |       1      | 0      |      0.9943 |     0.0004 |       9.13 |
| HistGradientBoosting | {"learning_rate": 0.08, "max_depth": 3, "max_iter": 300} |        0.9999 |       0.9849 |    0.0004 |       1      | 0      |      0.9947 |     0.0003 |       7.36 |
| HistGradientBoosting | {"learning_rate": 0.05, "max_depth": 6, "max_iter": 300} |        0.9999 |       0.9855 |    0.0003 |       1      | 0      |      0.9941 |     0.0003 |      22.63 |
| HistGradientBoosting | {"learning_rate": 0.08, "max_depth": 6, "max_iter": 300} |        0.9999 |       0.9839 |    0.0002 |       1      | 0      |      0.9937 |     0.0003 |      20.94 |
| Random Forest        | {"max_depth": 12, "n_estimators": 200}                   |        0.9999 |       0.9877 |    0.0016 |       1      | 0      |      0.9985 |     0.0002 |      12.78 |
| Extra Trees          | {"n_estimators": 300}                                    |        0.9999 |       0.9793 |    0.0001 |       1      | 0      |      0.9959 |     0.0003 |       6.53 |
| Regresion Logjistik  | {"C": 10.0}                                              |        0.9982 |       0.6397 |    0.0095 |       0.9992 | 0.0003 |      0.7108 |     0.0046 |       4.56 |
| Regresion Logjistik  | {"C": 1.0}                                               |        0.998  |       0.5815 |    0.0152 |       0.9991 | 0.0003 |      0.6744 |     0.0064 |       5.61 |
| Regresion Logjistik  | {"C": 0.1}                                               |        0.997  |       0.5006 |    0.0273 |       0.9987 | 0.0003 |      0.5871 |     0.0109 |      17.54 |

## Kampionët

* **Elliptic Envelope** — parametrat `{}` · pikë e përbërë 0.851
* **Gaussian Mixture (GMM)** — parametrat `{"n_components": 2}` · pikë e përbërë 0.772
* **HBOS (histogram)** ⭐ (në ansambël) — parametrat `{"n_bins": 50}` · pikë e përbërë 0.876
* **Isolation Forest** ⭐ (në ansambël) — parametrat `{"n_estimators": 500}` · pikë e përbërë 0.894
* **Distanca KNN** ⭐ (në ansambël) — parametrat `{"n_neighbors": 20}` · pikë e përbërë 0.874
* **Local Outlier Factor (LOF)** — parametrat `{"n_neighbors": 100}` · pikë e përbërë 0.818
* **One-Class SVM** ⭐ (në ansambël) — parametrat `{"nu": 0.1}` · pikë e përbërë 0.925
* **Gabimi i rindërtimit PCA** — parametrat `{"n_components": 10}` · pikë e përbërë 0.826
* **Klasifikuesi kampion**: HistGradientBoosting `{"learning_rate": 0.05, "max_depth": 4, "max_iter": 300}` · OOT ROC-AUC 1.0
* **Shpjeguesi (SHAP)**: HistGradientBoosting `{"learning_rate": 0.05, "max_depth": 4, "max_iter": 300}` — përdoret vetëm për shpjegime, jo si detektor i pavarur.

## Ndjeshmëria e zgjedhjes (jo validim)

| skenari            | peshat                                                                      | familjet top-K        |   Jaccard vs deklaruara | konfigurime të ndryshuara   |
|:-------------------|:----------------------------------------------------------------------------|:----------------------|------------------------:|:----------------------------|
| balanced           | {"proxy_auc_07": 0.34, "seed_consistency": 0.33, "stability_jaccard": 0.33} | ocsvm, iso, hbos, knn |                  1      | 0                           |
| stability_emphasis | {"proxy_auc_07": 0.3, "seed_consistency": 0.2, "stability_jaccard": 0.5}    | ocsvm, iso, hbos, knn |                  1      | 0                           |
| proxy_emphasis     | {"proxy_auc_07": 0.6, "seed_consistency": 0.15, "stability_jaccard": 0.25}  | ocsvm, iso, knn, hbos |                  1      | 2                           |
| precision@K proxy  | —                                                                           | lof, gmm, iso, pca    |                  0.1429 | —                           |

**Ansambli përfundimtar**: One-Class SVM, Isolation Forest, HBOS (histogram), Distanca KNN + shtresa e rregullave + pika kontekstuale.