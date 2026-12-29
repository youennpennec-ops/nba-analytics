# Sports Analytics — audit et migration V1
## Périmètre
Deux dépôts GitHub publics, même propriétaire et même origine GitHub Pages:
- `youennpennec-ops/nba-analytics`: interface HTML monolithique, données JSON NBA et EuroLeague.
- `youennpennec-ops/soccer-analytics`: interface HTML, JavaScript/CSS modulaires, calendriers, statistiques et cotes football.
Les deux pages et les sept fichiers JSON utilisés par le portail ont répondu aux requêtes HTTP pendant l'audit du 30/12/2026 (heure France).

## Sources et pipelines
|Flux|Données|Workflow existant|Publication|
|---|---|---|---|
|NBA calendrier/statistiques|games, history, players, standings|NBA - Import automatique|GitHub Pages|
|NBA cotes|odds.json|Update NBA odds|GitHub Pages|
|NBA compositions|lineups et injuries|Update NBA lineups and injuries|commit seul; publication par workflow Pages|
|EuroLeague|euroleague_radar.json, euroleague_absences.json|Update EuroLeague radar|GitHub Pages|
|Football calendrier|games.json|Soccer Analytics - Import calendrier|commit|
|Football cotes|betclic_display.json|Import Betclic Soccer Odds|commit|
|Football statistiques/compositions|team_stats, history, player_stats, lineups|workflows spécialisés|inchangés|

Football: le calendrier est publié sans champ updated_at; le portail utilise Last-Modified, si disponible, et le distingue explicitement d'une heure d'import. Le snapshot des compositions football était daté du 08/12/2026, celui des cotes du 28/12/2026: dates anciennes signalées, pas de déduction sur les joueurs présents. EuroLeague: le radar du 29/12 ne doit pas servir de calendrier futur. NBA: games.json couvre une nuit, pas la saison.

## Choix V1
Portail indépendant dans `data/sports/index.html`. Ce placement est volontaire: les workflows Pages existants copient déjà tout `data/`; aucun script, aucun secret, aucune configuration de publication et aucune interface existante n'est changé. Après validation et fusion, le chemin du portail sera `https://youennpennec-ops.github.io/nba-analytics/data/sports/`. L'ancien accueil reste inchangé. Les liens source utilisent les URL publiques et le paramètre EuroLeague `?elPage=radar`, supporté par l'interface actuelle.
- Calendrier normalisé par date et fuseau Europe/Paris, filtres par sport, horodatage indépendant des sources.
- Trois interfaces originales dans le cadre de navigation, lien plein écran pour chacune. Même origine GitHub Pages, donc pas de changement intentionnel des clés de stockage locales. Le comportement effectif du navigateur reste à valider.
- Pas de rapprochement forcé des modèles de données, ni transfert d'identifiants/API clés.
- Bilans et historiques existants restent dans leurs interfaces, pas de journal multi-sport unifié dans V1.

## Tests
`node tests/sports-portal/test.cjs` (Node 18+, aucun paquet nécessaire).
Fixtures réduites, dérivées des fichiers publics observés le 30/12/2026 ; pas de dépendance à des cotes externes lors du test. Le test a également été exécuté sur les fichiers originaux téléchargés. Tests fonctionnels VM/DOM simulé : neuf rencontres NBA au 30/12, quatre EuroLeague au 29/12, navigation, URL directe EuroLeague, filtre, dates, erreur d'un flux, reprise après actualisation et compte football. Analyse du HTML par parseur effectuée.
**Limite:** le binaire Chromium local n'a pas démarré ; test rendu visuel, tactile, cadres des sites en direct et conservation réelle de localStorage restent à réaliser dans un navigateur complet avant fusion/publication.

## Validation et déploiement
1. Examiner la PR en brouillon. Ouvrir le HTML de la branche dans un environnement de prévisualisation HTTP, tester bureau et mobile.
2. Vérifier les onglets, l'affichage des pages originales, les filtres et la navigation arrière; vérifier que les historiques locaux existants ne sont pas altérés.
3. Fusionner seulement après cette validation. Lancer `Publish NBA site` sur main, vérifier le nouveau chemin et les deux anciens accueils.
4. Si problème, retirer uniquement le nouveau dossier via revert du commit; les sources et pipelines historiques restent intacts.
