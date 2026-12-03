# Shifa AI (dossier daftari_backend) : backend + pages web + écran Flutter (hackathon HackNHeal 2026)

Données **fictives** uniquement. L'app ne diagnostique pas : elle lit une photo, calcule des observations tracées, affiche des textes fixes.

## Contenu
| Fichier | Rôle |
| --- | --- |
| `main.py` | API FastAPI (44 routes ; les 13 de la v3 : santé, patients, profil, médicaments/classer, suivi (PUT/GET), lire-photo, mesures, carnet, resume, question, synthese, rapport) + page `/rapport/{id}` imprimable : objectif utilisé, observations avec pistes d'interrogatoire, carnet, suivi annuel |
| `lecture.py` | Photo → modèle de vision → schéma `Lecture` ; toute erreur = « illisible » |
| `regles.py` | Unités, plage 20–600 mg/dL, hypos ADA, carnet jours × moments |
| `profil.py`, `clinique.py` | Profil (traitements, objectif personnalisé strict/standard/allégé/limité, type, grossesse) + lecture clinique en 7 étapes (observations tracées, pistes d'interrogatoire) |
| `medicaments.py` | Nom de boîte → classe → traitements du profil (table de noms commerciaux, sans IA ; un nom inconnu n'est jamais deviné) |
| `suivi.py` | Rappels du programme de surveillance (HbA1c, œil, rein, lipides, ECG, pieds) : dates saisies, aucune interprétation |
| `carnet_repond.py` | Question du médecin → schéma → calcul → réponse avec sources ; filtre Python des questions interdites |
| `horodatage.py` | Heure du téléphone par défaut, heure du lecteur proposée, dates ambiguës |
| `messages_fixes.py` | Alertes écrites à l'avance, à faire relire (`valide_par` à compléter). v4 : « valeur très élevée » orientée par les signes de gravité, message pour l'aidant après une valeur basse |
| `plan.py` | v4. « Le plan de mon médecin » (prises, heures, consigne recopiée de l'ordonnance, contrôles, décision sur le Ramadan) → rappels du jour. Cycle de contrôle : 3 jours × 5 mesures avant chaque contrôle. Aucune dose calculée |
| `controle.py` | v4. Tableau du contrôle (jours × 5 moments), évolution par moment, malaises entre deux contrôles, prises déclarées, questions d'avant contrôle |
| `aidant.py` | v4. Code d'accès (montré une fois, seule l'empreinte SHA-256 est gardée, révocable) et alertes de l'aidant |
| `encouragements.py` | v4. Messages fixes en français et en tunisien (à relire), au plus un par jour, jamais culpabilisants |
| `ia_papier.py` | v6, IA 1. Photo de la feuille du médecin (tableau rempli à la main) et de l'ordonnance : l'IA recopie dans un schéma, Python convertit et vérifie, le patient coche chaque ligne. Nom inconnu jamais deviné, dose jamais calculée |
| `ia_voix.py` | v6, IA 2. Message vocal en tunisien ou en français → transcription, traduction, cases de contexte, question pour le médecin. Signes graves repérés par une règle Python → texte fixe |
| `fiches.py` | v6, IA 3. Question du patient → l'IA choisit une fiche relue parmi 10 (elle n'écrit jamais la réponse) ; filtre Python des questions de dose, d'arrêt ou de diagnostic (français et tunisien) ; repli par mots-clés |
| `notifications.py` | v9. Notifications du téléphone (Web Push) : rappels du patient à l'heure, alertes du proche ; une seule fois chacune ; tour toutes les minutes |
| `static/sw.js`, `/manifest/…`, `static/icone-*.png` | v9. Application installable (« Ajouter à l'écran d'accueil ») et affichage des notifications |
| `fiches_relecture.json` | v9. Relecture des fiches : une fiche n'est montrée au patient que si `relu_par` et `date` sont remplis (désactivable pour les tests : `SHIFA_EXIGER_RELECTURE=0`) |
| `verifier_ia.py` | v9. Tester la vraie IA avec votre clé : modèles disponibles, lecteur, feuille, ordonnance, voix, fiches |
| `auth.py` | v10. Comptes : patient (téléphone + code à 6 chiffres), médecin (e-mail + mot de passe). Hachage scrypt, session par cookie HttpOnly, blocage 15 min après 5 échecs |
| `pages.py` | v4. Pages web à gros boutons pour la démo sur téléphone : `/app/{id}` (patient) et `/aidant` |
| `synthese.py` | Synthèse de 5 phrases avec contrôle des chiffres |
| `db.py`, `seed.py` | SQLite (la photo n'est jamais stockée) + patients de démo « Hédi » (14 jours) et « Am Hédi » (plan, cycle, aidante, contrôle demain) |
| `test_clinique.py`, `test_api.py`, `test_regles.py`, `test_v4.py`, `test_ia.py`, `test_v9.py`, `test_v10.py` | 95 tests, sans clé ni réseau (faux modèle) ; `test_regles.py` protège les règles médicales du carnet |
| `eval/` | `evaluer.py` + `attendu.json` (exemple) + dossier `photos/` : mesure exactitude valeur/unité, illisibles signalées, valeurs inventées (doit être 0) |
| `flutter_lib/` | `main.dart` + écran de mesure (photo → « C'est juste » → moment → contexte) |

## Installation (Windows : `py` à la place de `python3`)
```bash
python3 -m venv .venv
source .venv/bin/activate            # Windows : .venv\Scripts\activate
pip install -r requirements.txt
cp .env.example .env                 # puis édite .env : GEMINI_API_KEY et GEMINI_MODEL
python3 -m pytest -q                 # doit afficher : 95 passed
python3 seed.py                      # crée les patients de démo (id = 1 et 2) et affiche le code aidant
python3 -m uvicorn main:app --host 0.0.0.0 --port 8000
```
Vérifie : http://localhost:8000/sante, http://localhost:8000/docs (essai des routes), http://localhost:8000/rapport/2 (page médecin avec le contrôle), http://localhost:8000/app/2 (page patient à gros boutons), http://localhost:8000/aidant (entrer le code affiché par `seed.py`).

**Démo sans Flutter.** Sur le téléphone branché (après `adb reverse tcp:8000 tcp:8000`), ouvre `http://127.0.0.1:8000/app/2` dans Chrome : la page patient marche dans le navigateur, photo comprise (la lecture de photo demande la clé Gemini).

## Les trois espaces (démo)
- **Accueil** : `http://127.0.0.1:8000/` : bouton « Installer l'application », entrées patient, proche, médecin.
- **Comptes de démo** (créés par `seed.py`, fictifs) : patient Am Hédi `20000001` / `482913` ; patiente Sarra `20000002` / `736251` ; médecin `medecin@demo.invalid` / `demo-shifa-2026` (déjà relié aux deux patients).
- **Mode démo** : par défaut (`SHIFA_DEMO=1`), les liens directs `/app/2`, `/rapport/2` restent ouverts pour la présentation. Avec `SHIFA_DEMO=0`, tout passe par la connexion : un patient ne voit que son carnet, un médecin ne lit que les patients qui lui ont donné un code, et en lecture seule.
- **Patient** : `http://127.0.0.1:8000/app/2` sur le téléphone (après `adb reverse tcp:8000 tcp:8000`). Chrome propose « Installer » : l'application s'ouvre alors avec son icône, en plein écran. La carte « Activer les notifications » abonne le téléphone aux rappels.
- **Proche** : `/aidant`, avec le code affiché par `seed.py` ; même installation et mêmes notifications.
- **Médecin** : `/medecin` sur un ordinateur, avec le code médecin affiché par `seed.py` (valable 30 jours, révocable par le patient).
Les notifications passent par le service de Google (il faut Internet côté téléphone et côté serveur). Au premier lancement, le serveur crée `vapid_prive.pem` : ne le publiez jamais (il est dans `.gitignore`). Mettez une vraie adresse dans `SHIFA_VAPID_CONTACT` (`.env`).

## Avant la démo : relire les fiches et tester l'IA
1. Faites relire les 10 fiches (`GET /fiches` les liste), puis remplissez `relu_par` et `date` dans `fiches_relecture.json` pour chacune. Une fiche non relue n'est pas montrée au patient.
2. `python3 verifier_ia.py modeles`, puis mettez un des noms affichés dans `GEMINI_MODEL` (`.env`).
3. `python3 verifier_ia.py lecteur`, `feuille`, `ordonnance`, `voix`, `fiches` sur des données fictives ; notez les résultats tels quels pour le jury.

## Évaluer la lecture (preuve pour le jury)
Fiches : `python3 eval/evaluer_fiches.py` (22 questions dont 6 pièges ; clé Gemini requise). Sans IA, le repli par mots-clés obtient 21/22 et refuse 6 pièges sur 6 : l'IA doit faire au moins aussi bien.
Feuilles, ordonnances et voix : préparez 10 photos de feuilles et d'ordonnances FICTIVES écrites à la main par l'équipe, et 20 phrases enregistrées en tunisien ; notez les bonnes réponses à la main et comparez (valeurs inventées : 0 attendu).
Mets tes ~30 photos dans `eval/photos/`, remplace `eval/attendu.json` par tes vraies réponses, puis `python3 eval/evaluer.py`. Chaque chiffre du pitch doit venir de cette sortie.

## Brancher le téléphone Android
1. Active les options pour développeurs et le débogage USB, branche le téléphone.
2. `adb reverse tcp:8000 tcp:8000` (l'app appelle alors `http://127.0.0.1:8000`).
3. `flutter create daftari && cd daftari && flutter pub add http image_picker`
4. Remplace `lib/main.dart` par `flutter_lib/main.dart` et copie `flutter_lib/screens/mesure.dart` dans `lib/screens/`.
5. `flutter run`. Les permissions caméra d'`image_picker` sont expliquées dans sa documentation : lis-la avant le premier lancement.

## Ce qui n'a PAS été vérifié
- La lecture de l'écriture manuscrite, la compréhension du tunisien parlé et le choix des fiches par le vrai modèle Gemini : à mesurer avec les jeux ci-dessus. La documentation Gemini du jour cite des noms de modèles plus récents que `gemini-2.5-flash` : à vérifier dans `.env`.
- Le micro, l'installation et les notifications ne marchent que sur une adresse sûre : `http://127.0.0.1` (via `adb reverse`) ou https. Les notifications réelles n'ont pas été testées ici (pas d'accès au service de Google depuis l'environnement de développement) : la logique d'envoi est testée avec un faux service.
- Les 8 fiches et les textes fixes sont à faire relire par un médecin (`valide_par` à compléter).
- La démo n'a pas d'authentification patient ni médecin : seule la page aidant est protégée par un code. Pas de limite de tentatives sur ce code (à ajouter avant tout usage réel).
- Les rappels sont calculés par le serveur à la demande ; les notifications du téléphone (à heure fixe) restent à brancher dans Flutter.
- Le texte tunisien des encouragements et le cycle de 3 jours × 5 mesures viennent de l'équipe et de son référent médical : à relire et valider.
- Le code Flutter n'a pas été compilé ; envoie l'erreur exacte au premier `flutter run`.
- L'appel réel à Gemini : nom du modèle et forme de la configuration à vérifier dans la doc Google AI Studio du jour (`lecture.py`, `main.py: modele_question`).
- Les textes de `messages_fixes.py` et les seuils doivent être relus par un pharmacien ou un médecin.
