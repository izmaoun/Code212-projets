#!/usr/bin/env python3
"""Compose the submission PDF from the archived evidence."""
import csv
import json
from pathlib import Path
from statistics import median
from xml.sax.saxutils import escape

from reportlab.graphics.shapes import Drawing, Line, Rect, String
from reportlab.lib import colors
from reportlab.lib.enums import TA_LEFT
from reportlab.lib.styles import ParagraphStyle
from reportlab.lib.units import mm
from reportlab.pdfbase import pdfmetrics
from reportlab.pdfbase.ttfonts import TTFont
from reportlab.platypus import Image, PageBreak, Paragraph, SimpleDocTemplate, Spacer, Table, TableStyle

ROOT = Path(__file__).resolve().parents[1]
EVIDENCE = ROOT / "evidence"
FONT = Path("/usr/share/fonts/truetype/dejavu")
for name, filename in (("Text", "DejaVuSans.ttf"), ("Bold", "DejaVuSans-Bold.ttf"),
                       ("Mono", "DejaVuSansMono.ttf")):
    pdfmetrics.registerFont(TTFont(name, FONT / filename))

NAVY = colors.HexColor("#142638")
INK = colors.HexColor("#253749")
TEAL = colors.HexColor("#006A6C")
MUTED = colors.HexColor("#506579")
PALE = colors.HexColor("#E9F4F1")
GRAY = colors.HexColor("#E5ECF1")
WIDTH = 174 * mm
S = {
    "title": ParagraphStyle("title", fontName="Bold", fontSize=36, leading=43, textColor=NAVY, spaceAfter=12),
    "h1": ParagraphStyle("h1", fontName="Bold", fontSize=23, leading=30, textColor=NAVY, spaceAfter=11),
    "h2": ParagraphStyle("h2", fontName="Bold", fontSize=11, leading=16, textColor=TEAL, spaceBefore=8, spaceAfter=3),
    "body": ParagraphStyle("body", fontName="Text", fontSize=10, leading=15, textColor=INK, spaceAfter=8),
    "small": ParagraphStyle("small", fontName="Text", fontSize=8.2, leading=11, textColor=MUTED, spaceAfter=6),
    "mono": ParagraphStyle("mono", fontName="Mono", fontSize=8, leading=12, textColor=INK, splitLongWords=True),
    "th": ParagraphStyle("th", fontName="Bold", fontSize=8.5, leading=11, textColor=colors.white, alignment=TA_LEFT),
    "td": ParagraphStyle("td", fontName="Text", fontSize=8.5, leading=12, textColor=INK, splitLongWords=True),
}
story = []


def p(text, style="body"):
    story.append(Paragraph(escape(str(text)), S[style]))


def gap(height):
    story.append(Spacer(1, height * mm))


def table(headers, rows, widths):
    data = [[Paragraph(escape(str(value)), S["th"]) for value in headers]]
    data += [[Paragraph(escape(str(value)), S["td"]) for value in row] for row in rows]
    item = Table(data, colWidths=[width * WIDTH for width in widths], hAlign="LEFT", repeatRows=1)
    item.setStyle(TableStyle([
        ("BACKGROUND", (0, 0), (-1, 0), NAVY),
        ("ROWBACKGROUNDS", (0, 1), (-1, -1), [PALE, colors.white]),
        ("VALIGN", (0, 0), (-1, -1), "TOP"),
        ("TOPPADDING", (0, 0), (-1, -1), 8),
        ("BOTTOMPADDING", (0, 0), (-1, -1), 8),
        ("LINEBELOW", (0, 0), (-1, -1), .4, GRAY),
    ]))
    story.append(item)
    gap(3)



def bars(items, unit, threshold=None):
    graph = Drawing(WIDTH, 32 + 28 * len(items))
    begin, end = 98, WIDTH - 72
    maximum = max([value for _, value in items] + ([threshold] if threshold else [])) * 1.05
    graph.add(String(begin, 7, f"0 {unit}", fontName="Text", fontSize=8, fillColor=MUTED))
    if threshold:
        mark = begin + (end - begin) * threshold / maximum
        graph.add(Line(mark, 19, mark, graph.height - 6, strokeColor=NAVY, strokeDashArray=[3, 3]))
        graph.add(String(mark - 14, 7, f"{threshold:g} {unit}", fontName="Text", fontSize=8, fillColor=NAVY))
    for index, (name, value) in enumerate(items):
        y = graph.height - 27 - 28 * index
        extent = begin + (end - begin) * value / maximum
        tint = colors.HexColor("#A5402E") if threshold and value > threshold else TEAL
        graph.add(String(0, y + 4, name, fontName="Bold", fontSize=9, fillColor=INK))
        graph.add(Rect(begin, y, extent - begin, 13, fillColor=tint, strokeColor=None))
        graph.add(String(extent + 6, y + 4, f"{value:.2f} {unit}", fontName="Text", fontSize=8, fillColor=INK))
    story.append(graph)
    gap(2)

def section(number, title, change, expected):
    story.append(PageBreak())
    p(f"CHANTIER {number:02}", "h2")
    p(title, "h1")
    p("Modification", "h2")
    p(change)
    p("Résultat attendu", "h2")
    p(expected)
    p("Preuve et lecture", "h2")


def load(name):
    file = EVIDENCE / name
    return json.loads(file.read_text()) if file.exists() else {}


def screenshot(file, caption):
    path = EVIDENCE / file
    if path.exists():
        img = Image(str(path))
        scale = min(WIDTH / img.imageWidth, 61 * mm / img.imageHeight)
        img.drawHeight = img.imageHeight * scale
        img.drawWidth = img.imageWidth * scale
        story.append(img)
        gap(1)
        p(caption, "small")


def footer(canvas, document):
    width, height = document.pagesize
    canvas.setFillColor(TEAL)
    canvas.rect(18 * mm, height - 15 * mm, 19 * mm, 1.1 * mm, stroke=0, fill=1)
    canvas.setStrokeColor(GRAY)
    canvas.line(18 * mm, 15 * mm, width - 18 * mm, 15 * mm)
    canvas.setFont("Text", 8)
    canvas.setFillColor(MUTED)
    canvas.drawString(18 * mm, 10 * mm, "ENSA Marrakech  /  Génie Informatique  /  Centre Code 212")
    canvas.drawRightString(width - 18 * mm, 10 * mm, f"{document.page:02}")


workflow = load("workflow.json")
v2 = load("chantier-03/provenance-v2.json")
v3 = load("chantier-03/provenance-v3.json")
run_map = load("jenkins-builds.json")
local = load("chantier-04/local-recette.json")
argo = {name: load(f"chantier-04/argocd-{name}.json") for name in ("v2", "v3", "rollback")}
performance = load("chantier-05/load.json") or []
sha2 = v2.get("commitSha", "En attente")
sha3 = v3.get("commitSha", "En attente")
sha1 = workflow.get("v1", {}).get("final", {}).get("commit_sha", run_map.get("v1Sha", "En attente"))

gap(6)
p("PROJET DE CLASSE 02  /  INGÉNIERIE LOGICIELLE", "h2")
p("Code 212 Projets", "title")
p("Du dépôt Git au Product Label", "h1")
p("ENSA Marrakech · Génie Informatique · Centre Code 212")
p("Encadrant BOUARIFI Walid")
gap(2)
p("Étudiant(e) 1  _________________________________________________")
p("Étudiant(e) 2  _________________________________________________")
p("Étudiant(e) 3  _________________________________________________")
gap(4)
p("Objectif et workflow", "h2")
p("Relier une version soumise au commit exact, au résultat des tests, au manifeste OCI effectivement déployé et à la décision du validateur.")
table(["Acteur", "Action et état"], [
    ("Équipe", "Soumet projet, version et SHA. La soumission démarre en VERIFYING."),
    ("Jenkins / CI", "Le build conduit à TO_FIX ou VERIFIED. Les tests et le contrat sont vérifiés avant livraison."),
    ("Encadrant", "Approuve le digest attendu. La soumission passe à DEPLOYING."),
    ("Recette", "Compare le digest observé, contrôle /health et décide entre READY et DEPLOY_FAILED."),
    ("Validateur", "Enregistre le Product Label d’une version READY avec son SHA et son digest."),
], [.22, .78])
p("Architecture et prérequis utilisés", "h2")
p("Java 17, Spring Boot 3.5.9, Spring JDBC, Maven, PostgreSQL 16, Flyway, JUnit 5, Testcontainers 1.21.4, Pact JVM 4.6.17, Jenkins, Docker Desktop, registre OCI local, kubectl, kind, Argo CD et Python.")
p("Le ZIP d’origine était absent. Le socle, les tests et le CSV pédagogique ont été reconstruits.")

section(1, "Persistance PostgreSQL", "Flyway crée le schéma de suivi. Une transaction verrouille la soumission et enregistre l’événement associé. Un index unique impose le couple projet/SHA.",
        "La migration volontairement erronée fait échouer l’intégration PostgreSQL. Le rétablissement de la migration permet de relancer la même suite.")
p(f"V1 {sha1[:12]} provoque une erreur PostgreSQL près de TABL dans V1__workflow.sql. V2 {sha2[:12]} applique la migration sur PostgreSQL 16 avec Testcontainers. Le test vérifie les révisions indépendantes, le doublon, le SHA incorrect, l’idempotence et le label.")
p("Mode laboratoire Jenkins pour les builds archivés ci-dessous. Les journaux Maven et les XML locaux figurent aussi dans evidence/chantier-01.")
screenshot("chantier-01/jenkins-rouge.png", f"Chantier 01 · build #{run_map.get('v1', '?')} · SHA {sha1[:12]} · Rapport rouge du test PostgreSQL.")
screenshot("chantier-01/jenkins-vert.png", f"Chantier 01 · build #{run_map.get('v2', '?')} · SHA {sha2[:12]} · Suite verte après restauration de la migration.")
if not (EVIDENCE / "chantier-01/jenkins-vert.png").exists():
    p("Écran à capturer dans Jenkins : onglet Test Result de chaque build V1 et V2, avec le résultat de PostgresIT.", "small")

section(2, "Contrat du résultat de build", "L’adaptateur HTTP consomme GET /build-result. Pact fige commit, buildNumber et passed. Un serveur HTTP de test rejoue le rôle du fournisseur Jenkins.",
        "Le retrait du champ commit rend le contrat incompatible et bloque la construction OCI. Le contrat rétabli passe.")
p("Le serveur Pact incompatible répond effectivement sans commit. Le vérificateur signale « missing the following keys: commit ». Le contrat généré est archivé. Le contrôle métier du SHA reste indépendant.")
p("Mode laboratoire pour la vérification Jenkins, avec fournisseur HTTP de test simulant l’interface de production.")
screenshot("chantier-02/pact-rouge.png", f"Chantier 02 · build #{run_map.get('pact', '?')} · Champ commit absent et build bloqué.")
screenshot("chantier-02/pact-vert.png", f"Chantier 02 · build #{run_map.get('v2', '?')} · Contrat consommateur/fournisseur compatible.")
if not (EVIDENCE / "chantier-02/pact-vert.png").exists():
    p("Écran à capturer : Console Output autour de PactProviderIT sur les deux builds et étapes de livraison ignorées sur le build rouge.", "small")

section(3, "Provenance de l’image", "Le job de confiance conserve un manifeste SHA / build / dépôt / digest / date. Le script compare la référence attendue aux octets du manifeste retourné par le registre. CycloneDX décrit les dépendances du JAR.",
        "La provenance V2 fonctionne avec l’image publiée pour V2. Présenter l’image V3 avec cette provenance provoque un refus avant l’approbation.")
table(["Révision", "SHA Git", "Digest OCI"],
      [("V2", sha2, v2.get("imageDigest", "En attente")), ("V3", sha3, v3.get("imageDigest", "En attente"))],
      [.12, .36, .52])
p("Mode OCI réel en registre local. Alternative de provenance portée par les fichiers du job de confiance. Les journaux publish-v2.log, publish-v3.log et wrong-digest.log et le refus HTTP 409 figurent dans evidence/chantier-03.")
p("Trace à présenter dans la remise : sortie du registre, manifeste de provenance, nomenclature CycloneDX et journal du digest refusé. Le digest ci-dessus correspond au manifeste OCI.")
if v2:
    p(f"Chantier 03 · builds locaux #{v2['buildNumber']} / #{v3.get('buildNumber', '?')} · Publication et validation du digest.", "small")

section(4, "GitOps et restauration", "La branche recette est constituée de révisions Kustomize immuables. Les manifestes utilisent un digest. Argo CD synchronise la branche avec le namespace de recette.",
        "Observer les deux digests et restaurer celui de V2 par une nouvelle révision Git. Relever l’image lancée et la réponse /health.")
rows = []
for name, label in (("v2", "V2"), ("v3", "V3"), ("rollback", "Retour V2")):
    observed = argo[name] or local.get(name, {})
    digest = observed.get("expectedDigest", observed.get("running", {}).get("reference", "").partition("@")[2])
    rows.append((label, observed.get("revision", "En attente"), digest, observed.get("sync", "Docker local"),
                 observed.get("serviceHealth", observed.get("health", {})).get("status", "En attente")))
table(["Action", "Révision GitOps", "Digest", "État", "/health"], rows, [.15, .26, .35, .14, .10])
p("Mode laboratoire kind / Argo CD, complété par la recette Docker. Les diffs et le bundle Git figurent dans evidence/chantier-04. Les JSON Argo CD enregistrent la révision synchronisée, le digest du conteneur et la santé du service.")
p("Chantier 04 · commits de configuration ci-dessus · Promotion, changement de révision puis rétablissement de la référence V2.", "small")

section(5, "Refus de la version dégradée", "V3 ajoute 650 ms sur /probe. Actuator expose les métriques Prometheus. Les manifestes Rollouts prévoient 20 % de trafic candidat et un minimum de 100 requêtes en 60 secondes.",
        "Sous la même charge, le p95 de V2 reste sous le seuil de 500 ms et V3 est refusée. V2 continue de répondre et V3 devient DEPLOY_FAILED.")
rows = [(f"V{index + 2}", f"{result['successful']}/{result['requests']}", result["seconds"],
         result["p95_ms"], result["max_ms"], "Acceptée" if result["accepted"] else "Refusée")
        for index, result in enumerate(performance)]
if rows:
    table(["Version", "Réponses", "Durée (s)", "p95 (ms)", "Seuil (ms)", "Décision"], rows,
          [.14, .16, .16, .16, .16, .22])
if performance:
    bars([(f"V{index + 2}", row["p95_ms"]) for index, row in enumerate(performance)], "ms", 500)
p("Mode local : deux vrais conteneurs et 100 requêtes par série, réparties sur 15 secondes. La décision de distribution progressive est simulée. Le rapport de charge JSON contient le nombre de réponses et leur p95 selon la méthode du rang supérieur.")
p(f"Chantier 05 · V2 {sha2[:12]} et V3 {sha3[:12]} · Mesure de latence et application du seuil de recette.", "small")

section(6, "Mesures de livraison", "L’export associe soumission, SHA, date Git, build, événements de recette et digest. Le délai est mesuré jusqu’à la première recette réussie et la fréquence sur une fenêtre UTC définie.",
        "Le jeu d’exemple reconstruit produit 13 min pour V2 et exclut V1. L’export de la démo doit produire un résultat indépendant de cet exemple.")
metric_rows = []
for name, label in (("sample-metrics.txt", "Exemple"), ("actual-metrics.txt", "Exécution")):
    source = EVIDENCE / "chantier-06" / name
    if source.exists():
        lines = source.read_text().splitlines()
        for line in lines[1:-1]:
            fields = [value.strip() for value in line.split("|")]
            if len(fields) == 5:
                metric_rows.append((label, fields[0], fields[2][:12], fields[3], fields[4]))
        p(lines[-1], "small")
if metric_rows:
    table(["Source", "Version", "SHA (extrait)", "Build", "Délai (min)"], metric_rows, [.22, .17, .24, .16, .21])
groups = []
for label, filename in (("Maven Central", "benchmark.csv"), ("Miroir local", "cache-local/benchmark.csv")):
    file = EVIDENCE / "chantier-06" / filename
    if not file.exists():
        continue
    with file.open() as stream:
        data = [row for row in csv.DictReader(stream) if row["exit_code"] == "0"]
    for mode, display in (("empty", "Vide"), ("reused", "Réutilisé")):
        durations = [float(row["elapsed_seconds"]) for row in data if row["cache"] == mode]
        if durations:
            groups.append((label, display, durations))
if groups:
    table(["Amont", "Cache", "n", "Durées (s)", "Médiane (s)"],
          [(label, cache, len(values), ", ".join(map(str, values)), round(median(values), 2))
           for label, cache, values in groups], [.24, .18, .10, .25, .23])
    mirror = [(cache, median(values)) for label, cache, values in groups if label == "Miroir local"]
    if mirror:
        bars(mirror, "s")
    p("Même étape Maven clean test pour chaque paire. Le premier run part d’un dépôt vide et le second réutilise le dépôt créé. Avec Maven Central distant, une deuxième tentative a été interrompue pendant le téléchargement. Le miroir local permet de comparer deux paires en réduisant la variabilité réseau. Les résultats des deux configurations sont présentés séparément.")
p(f"Chantier 06 · SHA {sha2[:12]} · Export réel, délai calculé et temps observés de l’étape Maven.", "small")

story.append(PageBreak())
p("SYNTHÈSE", "h2")
p("Les trois versions", "h1")
rows = []
for version in ("v1", "v2", "v3"):
    status = workflow.get(version, {}).get("final", {})
    label = workflow.get(version, {}).get("label", {})
    rows.append((version.upper(), status.get("commit_sha", "En attente"), status.get("status", "En attente"),
                 f"{label['decision']} · #{label['id']}" if label else "Absent"))
table(["Version", "SHA Git", "État final", "Product Label"], rows, [.13, .42, .23, .22])
p("Interprétation", "h2")
p("Les révisions sont indépendantes et restent consultables. L’échec Flyway arrête V1. V2 possède un label lié à son SHA et à son digest approuvé. V3 reste saine sur /health mais le seuil du contrôle de latence empêche sa labellisation.")
p("Reproduction et périmètre", "h2")
p("Jenkins a exécuté les contrôles de build avec DELIVER=false. Les images, la recette Docker et les synchronisations Argo CD ont été exécutées sur ce laboratoire. L’approbation et la validation des soumissions utilisent les rôles de démonstration. L’exécution intégrée DELIVER=true attend les credentials GitOps et kubeconfig ainsi qu’un approbateur habilité.")
p("Énoncé de référence", "h2")
p("ENSA Marrakech, Projet de classe 02 / Ingénierie logicielle, Code 212 Projets : Du dépôt Git au Product Label, pages 1 à 5.")
output = ROOT / "output/pdf/Code212-Projets-Rapport.pdf"
output.parent.mkdir(exist_ok=True, parents=True)
doc = SimpleDocTemplate(str(output), title="Code 212 Projets - Du dépôt Git au Product Label",
                        author="ENSA Marrakech - Centre Code 212",
                        leftMargin=18*mm, rightMargin=18*mm, topMargin=21*mm, bottomMargin=20*mm)
doc.build(story, onFirstPage=footer, onLaterPages=footer)
