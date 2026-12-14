# Matrice de conformité

La révision V2 restaure la migration V1. V3 est dérivée de V2 et introduit un retard intentionnel. Le PDF de sujet distingue six chantiers et une remise comprenant les sources, le rapport et les preuves légendées.

| Énoncé | Exigence | Implémentation | Contrôle | Preuve | État |
| --- | --- | --- | --- | --- | --- |
| p. 1 | Reconstruire le ZIP, fournir /health, V1/V2 et ≥5 tests | pom.xml, Workflow, Code212, scripts/demo-local.py | 6 tests JUnit, /health Docker et kind | evidence/chantier-01, evidence/chantier-04 | Validé |
| p. 1 | V1 VERIFYING → TO_FIX, V2 VERIFYING → VERIFIED | SubmissionApi, Workflow | Domaine, test HTTP PostgreSQL, parcours réel | evidence/workflow.json, data/actual-events.csv | Validé |
| p. 1 | V2 DEPLOYING → READY, V3 DEPLOY_FAILED | Workflow.recipe, SubmissionApi.recipe | Digest observé, santé et p95 | evidence/workflow.json, evidence/chantier-05/load.json | Validé en recette locale |
| p. 1 | Label uniquement READY, lié au SHA et au digest | SubmissionApi.label, migration Flyway | Label V2, rejets 409 V1 et V3, test doublon | evidence/workflow.json, evidence/chantier-03/v1-blocked.json | Validé |
| p. 2 · 01 | PostgreSQL et Flyway, unicité projet/révision | V1__workflow.sql, SubmissionRepository | PostgresIT.realPostgresPersistsRevisionAndItsHistory | Journaux chantier 01 | Validé |
| p. 2 · 01 | Refuser un SHA différent, appliquer un résultat identique une fois | Workflow.build, transaction SubmissionApi.build | WorkflowTest, PostgresIT | XML Surefire et Failsafe | Validé |
| p. 2 · 01 | Migration rouge, suite rétablie, rapports Jenkins | branches demo/v1 et demo/v2, bloc post Jenkins | Même commande Maven clean verify, Jenkins #6/#7 | evidence/chantier-01/ | Validé |
| p. 2 · 02 | GET avec commit, buildNumber, passed, rouge et vert | BuildResultClient, PactConsumerIT, PactProviderIT | Consommateur puis fournisseur, Jenkins #8/#7 | evidence/chantier-02/code212-jenkins-result.json et rapports | Validé |
| p. 3 · 03 | OCI, SBOM du JAR et lien SHA/build/digest | Dockerfile, scripts/image.py, plugin CycloneDX | SHA-256 du manifeste du registre, label OCI | evidence/chantier-03/provenance-*.json et sbom-*.cdx.json | Validé |
| p. 3 · 03 | Autre image refusée avant promotion | scripts/image.py verify, Workflow.approve | Digest OCI V3 présenté avec provenance V2 | wrong-digest.log, wrong-digest-api.json | Validé |
| p. 3 · 04 | Déploiement GitOps et restauration réelle | gitops/manifests, gitops/argocd, scripts/gitops-recipe, scripts/demo-argocd | V2/V3/retour V2, digest et /health | evidence/chantier-04 | Validé dans Argo CD et réplique Docker |
| p. 4 · 05 | Métrique, seuil, charge stable/candidate et maintien de V2 | /probe, Actuator, scripts/load.py, gitops/rollouts | 100 requêtes par version sur 15 s, p95 ≤ 500 ms | load.json, stable-prometheus.txt, local-recette.json | Décision progressive simulée, mesures réelles |
| p. 4 · 06 | CSV exemple, export réel, délai, fréquence | sample-events.csv, scripts/export-events.py, scripts/measure.py | V2 = 13 min en exemple, calcul sur démo réelle | data/actual-events.csv, evidence/chantier-06/*-metrics.txt | Validé |
| p. 4 · 06 | Comparaison avant/après | scripts/benchmark.py | Paires Maven clean test, cache vide/réutilisé | evidence/chantier-06/benchmark.csv et journaux | Validé sur poste local |
| p. 5 | Remise reproductible et secrets hors dépôt | README.md, .env.example, .gitignore, Jenkins Credentials | Vérification de l’archive, des références et du rapport | output/ | Livré |
| p. 5 | Distinction outils réels et simulations | Rapport PDF, PROGRESS.md | Relecture croisée avec les résultats | output/pdf/Code212-Projets-Rapport.pdf | Documenté |
| Mission détaillée | Promotion Jenkins DELIVER=true avec approbateur autorisé | Jenkinsfile, scripts/ci-deliver, scripts/gitops-recipe | Parcours Docker/Argo CD réel, approbation locale, contrôles Jenkins séparés | CI, evidence/workflow.json, traces Argo CD | Identifiants de livraison Jenkins à fournir |

## Écrans complémentaires pour la remise

- Chantier 03. Afficher le digest renvoyé par le registre, provenance-v2.json, les métadonnées de sbom-v2.cdx.json et wrong-digest.log.
- Chantier 04. Afficher les révisions dans le journal Git du bundle de recette, l’Application dans Argo CD, puis les champs image et imageID des Pods. Les JSON archivés préservent les états intermédiaires.
- Chantier 05. Afficher load.json et la réponse de http://localhost:18081/health.
- Chantier 06. Afficher sample-metrics.txt, actual-metrics.txt et le tableau CSV benchmark.csv.

Les nombres du rapport et ses tableaux proviennent des journaux ou des exports indiqués.
