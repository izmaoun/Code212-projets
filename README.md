# Code 212 Projets

Projet de classe 02 d’ingénierie logicielle, ENSA Marrakech, Génie Informatique, Centre Code 212. Le projet a été reconstruit à partir de l’énoncé. Le ZIP de départ était absent, y compris son jeu d’événements fictifs. Le [CSV d’exemple](data/sample-events.csv) est donc une reconstruction distincte de [l’export observé](data/actual-events.csv).

## Workflow et architecture

```text
Git SHA ──> VERIFYING ──> TO_FIX  (build rouge)
                   └────> VERIFIED (build vert, tests + Pact)
                              └────> DEPLOYING (provenance puis approbation)
                                        ├────> DEPLOY_FAILED
                                        └────> READY ──> Product Label
```

- Spring MVC expose l’API. Le domaine Java valide les transitions. Le dépôt utilise Spring JDBC, PostgreSQL et Flyway.
- Une transaction verrouille la ligne de soumission avant une transition et inscrit l’événement dans la même transaction. PostgreSQL impose l’unicité projet/SHA et soumission/label.
- Jenkins construit le SHA exact. Le fournisseur Pact de test simule l’API de résultat de build. L’appel d’écriture de la CI se fait sur notre API de soumission.
- Un manifeste de provenance du job de confiance lie le build, le SHA et le digest du manifeste OCI, dont les octets sont vérifiés auprès du registre. Le SBOM décrit les dépendances du JAR.
- Argo CD suit une branche de configuration. La recette compare le digest exécuté au digest approuvé, puis vérifie la santé et les performances. Le label réutilise le SHA et le digest de la soumission.
- L’API de la démo est conçue pour un réseau privé de laboratoire. Le job Jenkins, l’encadrant et le validateur sont les acteurs de confiance. L’API n’authentifie pas les noms d’acteurs.

## Prérequis et démarrage

Pour restaurer le dépôt à partir du bundle distribué, exécuter dans le dossier qui contient le bundle :

```bash
git clone Code212-Projets.bundle code212-projets
cd code212-projets
for branch in demo/v1 demo/v2 demo/v3 demo/pact-incompatible; do
  git branch --track "$branch" "origin/$branch"
done
```

Java 17, Maven 3.9, Git, Docker et Compose v2 ou ultérieur, Python 3.10+, curl. La CI a été préparée pour Jenkins 2.541.3. Le POM fixe Spring Boot 3.5.9, Pact JVM 4.6.17 et CycloneDX Maven 2.9.1. Spring Boot gère notamment Spring Framework 6.2.15, JUnit et Testcontainers 1.21.4. L’image PostgreSQL 16-alpine fournit PostgreSQL 16. Le script Maven installe Maven 3.9.9 dans le cache local si Maven est absent du PATH. La démonstration de cluster utilise kind, kubectl et Argo CD.

```bash
export JAVA_HOME=/usr/lib/jvm/java-17-openjdk-amd64
export PATH="$JAVA_HOME/bin:$PATH"

# À exécuter une fois pour générer le fichier local ignoré par Git.
(umask 077; printf 'DB_PASSWORD=%s\n' "$(openssl rand -hex 24)" > .env)
set -a
. ./.env
set +a
docker compose -p code212-projets up -d --wait

scripts/mvn-java17 clean verify
DB_URL=jdbc:postgresql://localhost:55432/code212 PORT=18080 java -jar target/code212.jar
```

PostgreSQL écoute sur 127.0.0.1:55432 et le registre OCI sur 127.0.0.1:5500. Le compte local est `code212`. La persistance locale est liée au volume Docker. Sur un hôte Linux avec Docker Desktop, le script détecte le socket utilisateur pour Testcontainers. Pour un agent Jenkins conteneurisé, donner au job l’accès au socket Docker et utiliser `TC_HOST` pour l’adresse qui expose les ports des conteneurs éphémères. Sur le Docker Desktop de ce laboratoire, le test Jenkins l’a vérifiée à 192.168.65.2.

### API et exemples curl

Les écritures renvoient le document mis à jour. La création renvoie 201, une écriture normale 200. Les entrées invalides renvoient 400, les ressources absentes 404 et un conflit de transition, de digest ou d’unicité 409.

```bash
BASE=http://localhost:18080
SHA=$(git rev-parse demo/v2)
AT=$(git show -s --format=%cI "$SHA")
post() { curl -fsS -H 'Content-Type: application/json' -d "$2" "$BASE$1"; }

curl -fsS "$BASE/health"
curl -fsS "$BASE/actuator/prometheus"
curl -fsS "$BASE/probe"
post /api/projects '{"name":"Groupe 1","repositoryUrl":"https://git.example/code212"}'
# Remplacer 1 par l’identifiant résultant de l’appel précédent.
post /api/projects/1/submissions "{\"version\":\"V2\",\"commitSha\":\"$SHA\",\"commitAt\":\"$AT\"}"
curl -fsS "$BASE/api/submissions"
S=/api/submissions/1 # À remplacer par l’ID de la soumission.
curl -fsS "$BASE$S"
curl -fsS "$BASE$S/history"
post "$S/build" "{\"commit\":\"$SHA\",\"buildNumber\":2,\"passed\":true}"
# Prendre le manifeste issu du build 2 du job de confiance.
post "$S/provenance" @provenance.json
DIGEST=$(python3 -c 'import json; print(json.load(open("provenance.json"))["imageDigest"])')
post "$S/approval" "{\"imageDigest\":\"$DIGEST\",\"approver\":\"Encadrant\"}"
# CONFIG_SHA et RUNNING_DIGEST viennent de la recette et de la révision GitOps observées.
post "$S/recipe" "{\"deployedDigest\":\"$RUNNING_DIGEST\",\"healthy\":true,\"analysisPassed\":true,\"configRevision\":\"$CONFIG_SHA\"}"
post "$S/label" '{"decision":"ACCEPTE","validator":"Validateur de démo"}'
curl -fsS "$BASE$S/label"
```

## Démonstrations

Avec les branches de démonstration présentes et la stack Compose lancée, arrêter tout serveur manuel sur 18080 puis exécuter :

```bash
python3 scripts/demo-local.py
```

Le script construit les révisions dans des checkouts isolés, enregistre les rapports Maven, réserve les ports 18080, 18081 et 18083 et laisse les services de démonstration consultables. Il republie les images selon la convention de tag SHA, reconstruit la branche GitOps de recette dans un dossier temporaire et conserve son bundle Git. Une soumission V1 volontairement brisée est conservée séparément de V2 et V3.

| Branche | Contrôle | Résultat |
| --- | --- | --- |
| `demo/v1` | PostgreSQL 16 dans Testcontainers, migration avec `CREATE TABL` | Build rouge, TO_FIX |
| `demo/v2` | Même suite, migration restaurée, image saine | READY et label |
| `demo/pact-incompatible` | Fournisseur Pact sans champ `commit` | Vérification fournisseur rouge |
| `demo/v3` | Suite verte et délai de 650 ms sur `/probe` | DEPLOY_FAILED, étiquette refusée |

**Chantiers 01 et 02.** Pour rejouer séparément, lancer dans chacune des branches la même commande `scripts/mvn-java17 clean verify`. Failsafe conserve un XML par classe de test. Le consommateur écrit `target/pacts/code212-jenkins-result.json` et le fournisseur vérifie ce contrat. Le test de l’API continue de rejeter le SHA différent même quand la structure Pact est valide.

**Chantier 03.** Depuis un checkout propre après vérification :

```bash
export REGISTRY_SCHEME=http
IMAGE=localhost:5500/code212-projets
SHA=$(git rev-parse HEAD)
python3 scripts/image.py publish "$IMAGE" "$SHA" 2 provenance.json
DIGEST=$(python3 -c 'import json; print(json.load(open("provenance.json"))["imageDigest"])')
python3 scripts/image.py verify "$IMAGE" "$SHA" 2 provenance.json --digest "$DIGEST"
```

Pour le cas négatif, présenter le digest réel de V3 avec le manifeste V2. L’image est référencée par `IMAGE@DIGEST`. L’identifiant de configuration affiché par `docker inspect` n’est utilisé que pour confirmer le conteneur observé. CycloneDX est généré dans `target/classes/META-INF/sbom/application.cdx.json`. La provenance utilise l’alternative de l’énoncé fondée sur les archives du job de confiance. Conserver ces archives avec les permissions Jenkins adéquates.

**Chantier 04.** Branche GitOps `recette`, répertoire `gitops/manifests`. Substituer l’URL Git dans `gitops/argocd/project.yaml` et `gitops/argocd/application.yaml` et créer le Secret `code212-db` contenant `DB_URL`, `DB_USER`, `DB_PASSWORD`. Remplacer le digest d’exemple par un digest vérifié avec `scripts/gitops-config.py`, committer puis publier cette révision. Sur kind, les images du registre HTTP local peuvent être importées dans le namespace containerd `k8s.io`. `scripts/demo-argocd` reproduit les trois révisions du bundle local sur le kind du laboratoire. Arguments attendus, dans l’ordre : chemin du dépôt bare de configuration, URL Git du même dépôt depuis Argo CD, adresse hôte:port du registre joignable depuis le nœud, nom optionnel du nœud kind. Le dépôt bare doit être servi par le serveur Git de démonstration (git daemon ou un serveur Git HTTP) avec `git update-server-info`. Le registre et PostgreSQL doivent être connectés au réseau Docker `kind`.

**Chantier 05.** `python3 scripts/load.py http://localhost:18081 http://localhost:18083` compare deux services avec le même calendrier de requêtes. Dans la démo intégrée, la comparaison a lieu avant la restauration du deuxième service. Chaque série émet 100 requêtes en 15 secondes et le seuil p95 vaut 500 ms. La décision locale simule un déploiement progressif. Les métriques Prometheus sont exposées par Actuator. Les manifestes Argo Rollouts sont fournis pour un environnement équipé des CRD Rollouts, de Prometheus et d’Ingress NGINX. Remplacer l’image d’exemple, configurer Prometheus via `monitoring/prometheus.yml` et appliquer `gitops/rollouts`. Diriger un débit d’au moins 10 requêtes/s vers le nom d’hôte du canari pendant la fenêtre de 60 secondes, afin d’alimenter la candidate à 20 % avec au moins 100 requêtes.

**Chantier 06.** L’export HTTP conserve l’identifiant de soumission avec le SHA, le build et les dates. Le délai est calculé de la date Git à la première recette réussie présente dans la fenêtre. La fréquence représente les livraisons réussies par jour sur une fenêtre UTC semi-ouverte.

```bash
python3 scripts/measure.py data/sample-events.csv --start 2026-01-01T00:00:00Z --end 2026-01-02T00:00:00Z
python3 scripts/export-events.py http://localhost:18080 data/actual-events.csv
python3 scripts/measure.py data/actual-events.csv --start 2026-12-14T00:00:00Z --end 2026-12-15T00:00:00Z
# Exécuter depuis un checkout dédié car la comparaison nettoie target/.
python3 scripts/benchmark.py /chemin/vers/checkout evidence/chantier-06
```

Les mesures du miroir local sont reproductibles en ajoutant `--mirror-cache "$HOME/.m2/repository"` au script de comparaison et en choisissant un dossier de sortie distinct. Le cache Maven indiqué doit déjà contenir les dépendances téléchargées depuis Maven Central.

## Jenkins et livraison intégrée

Configurer un job « Pipeline script from SCM » sur le dépôt, avec les extensions Git, Pipeline déclaratif, JUnit, Credentials Binding pour les fichiers et clés nécessaires au push GitOps. Une première exécution initialise les paramètres. Les tests rouges et verts utilisent `SOURCE_REF` (SHA ou référence résolue par le checkout) et `DELIVER=false`. Les rapports sont publiés même lors d’un échec. L’étape Maven exécute une suite unique. Un échec marque le build rouge avant publication OCI.

Sur un agent de livraison qui dispose en plus de Python 3, kubectl et d’un accès réseau au registre, à l’API et à GitOps :

1. Initialiser le dépôt GitOps avec la branche `recette` et le déployer dans Argo CD.
2. Créer les credentials `code212-kubeconfig` (fichier), `code212-gitops` (clé SSH) et, pour un registre nécessitant Basic Auth, `code212-registry` (nom/mot de passe). Préparer le fichier known_hosts de l’agent et le groupe autorisé `code212-reviewers`.
3. Soumettre le SHA à l’API. Renseigner `SUBMISSION_ID`, `API_URL`, `IMAGE_REPOSITORY`, `REGISTRY_SCHEME`, `GITOPS_URL`, `REGISTRY_LOGIN` selon le registre, et `DELIVER=true`.
4. Contrôler les archives OCI et autoriser le digest depuis le point d’approbation Jenkins. La recette complète vérifie la révision Argo CD, le digest observé, `/health` et le p95. En cas de refus, le contrôle restaure la précédente configuration stable si elle est connue. Le validateur effectue l’appel Product Label après READY.

Pour Docker Desktop, démarrer d’abord Docker Desktop. Si PostgreSQL conserve un ancien mot de passe après modification de `.env`, remettre la valeur initiale ou réinitialiser uniquement la base de démonstration après sauvegarde. Si Argo CD ne converge pas, vérifier la visibilité de l’URL Git depuis `argocd-repo-server`, la présence de l’image par digest sur le nœud et les événements du Pod. Un échec de signature du registre exige d’adapter son mode d’authentification au job.

Voir [PROGRESS.md](PROGRESS.md) pour les contrôles effectivement exécutés et [la matrice](docs/conformite.md) pour leurs preuves.
