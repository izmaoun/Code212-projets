# Suivi des exigences

| Exigence | État observé | Preuves |
| --- | --- | --- |
| Énoncé lu et ZIP remplacé | Les cinq pages ont servi de référence. Socle Java, JUnit, Jenkinsfile, Dockerfile, /health, démonstration et CSV reconstruits. | [Matrice](docs/conformite.md), [README](README.md) |
| Persistance PostgreSQL et Flyway | Vérifiée dans PostgreSQL 16.15 avec Testcontainers. Migration V1 volontairement rouge sur Jenkins #6, même suite verte sur #7. | [Chantier 01](evidence/chantier-01/) |
| Pact JVM | Contrat généré. Fournisseur rouge sans commit sur Jenkins #8, vert sur #7. Les étapes de livraison ont été sautées sur #8. | [Chantier 02](evidence/chantier-02/) |
| Image, SBOM, provenance | Deux images réelles publiées. Octets du manifeste contrôlés. Refus du digest V3 présenté pour V2 et réponse 409 de l’API. | [Chantier 03](evidence/chantier-03/) |
| GitOps et rollback | Exécution Docker avec diff et bundle. Synchronisations Argo CD V2, V3 puis V2 observées Synced/Healthy par révision et digest. | [Chantier 04](evidence/chantier-04/) |
| Dégradation | 100 réponses par série. p95 V2 15,09 ms, V3 661,82 ms, seuil 500 ms. V2 reste accessible. | [Chantier 05](evidence/chantier-05/) |
| Délai et fréquence | Exemple reconstruit V2 = 13 min, V1 exclue. Démo réelle V2 = 6,81 min, 1 livraison dans la journée UTC du 14 décembre 2026. | [Chantier 06](evidence/chantier-06/), [export](data/actual-events.csv) |
| Scénario V1–V3 | TO_FIX, READY, DEPLOY_FAILED. Seule V2 a reçu un label, avec association au SHA et au digest. | [Réponses de l’API](evidence/workflow.json) |
| Déploiement progressif | Décision simulée sur deux conteneurs Docker réels. CRD Argo Rollouts et Ingress NGINX absents du cluster existant. Les manifestes correspondants sont fournis pour un laboratoire équipé. | [Manifestes Rollouts](gitops/rollouts/), [Prometheus](monitoring/prometheus.yml) |
| Approbation réelle Jenkins | La démonstration emploie le rôle local de l’encadrant. Le lancement Jenkins avec DELIVER=true requiert code212-gitops, code212-kubeconfig, un agent de livraison et une personne autorisée à approuver. | [Jenkinsfile](Jenkinsfile), [procédure](README.md#jenkins-et-livraison-intégrée) |
| Comparaison des caches | Une paire complète avec Maven Central et deux paires sur miroir local. Le second essai distant a bloqué sur les téléchargements et a été arrêté. | [Mesures](evidence/chantier-06/) |
| Rapport et archive | Génération à partir des traces archivées. | [Rapport](output/pdf/Code212-Projets-Rapport.pdf), [script](scripts/report.py) |
