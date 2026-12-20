# IA Channel

Application Flask de gestion de licences associées à des clés OpenRouter individuelles.

## Fonctionnalités
- Accueil, tarifs, contact, vérification de licence et nouvel onglet Tutoriel.
- Tarifs affichés : 5 € / 30 jours, 13 € / 90 jours et 20 € / accès à vie.
- Administration protégée : création, recherche, prolongation, suspension/réactivation et suppression des licences.
- Clés API chiffrées en base et consultables (afficher/copier) uniquement dans l'espace administrateur.
- Page Tutoriel intégrant une vidéo YouTube ou Vimeo configurée dans `.env`.
- Design sombre/violet responsive pour ordinateur, tablette et téléphone.

## Mise à jour d'une installation existante
1. Fais une copie de sauvegarde du dossier `instance` (base de données) et de ton fichier `.env`.
2. Remplace les fichiers de l'application par ceux de cette archive.
3. Conserve ton ancien `.env`, ton dossier `instance` et ton environnement virtuel `.venv`.
4. Ajoute ou complète ces variables dans `.env` :
   - `CONTACT_SNAP=TonIdentifiantSnap`
   - `TUTORIAL_VIDEO_URL=https://www.youtube.com/watch?v=ID_DE_TA_VIDEO`
5. Redémarre le serveur avec `python app.py`.

La variable `TUTORIAL_VIDEO_URL` accepte les liens YouTube habituels (`youtube.com/watch`, `youtu.be`, `/embed/`, `/shorts/`) et les liens Vimeo standards. Si elle est vide ou invalide, la page affiche un emplacement indiquant comment ajouter la vidéo.

## Sécurité
- Ne partage jamais `.env` : il contient les secrets de chiffrement et d'administration.
- Ne partage pas la base de données : elle contient les licences.
- L'affichage des clés API est limité à la page d'administration après connexion.
- Avant publication sur Internet, prévoir un audit de sécurité, HTTPS, limitation de débit, sauvegardes et une base PostgreSQL persistante. Cette version reste un prototype et ne doit pas être considérée comme prête pour une mise en production.


## Publication GitHub / Vercel

### GitHub
- Publier uniquement le contenu de ce dossier. Le dossier `.venv`, `.env` et la base SQLite locale ont été retirés de l'archive de publication.
- Garder `.env` privé et vérifier qu'aucune clé OpenRouter n'est ajoutée au code ou aux commits.
- `.env.example` donne uniquement les noms des variables attendues, sans secrets.

### Vercel
- Dans Vercel, importer le dépôt GitHub et choisir `simple_chanel_license_manager` comme répertoire racine du projet (si le dépôt contient ce dossier).
- Ajouter les variables `FLASK_SECRET_KEY`, `FERNET_KEY`, `ADMIN_USERNAME`, `ADMIN_PASSWORD_HASH`, `DATABASE_URL`, `COOKIE_SECURE=1`, `CONTACT_EMAIL`, `CONTACT_SNAP` et `TUTORIAL_VIDEO_URL` dans les variables d'environnement Vercel.
- `DATABASE_URL` doit pointer vers une base PostgreSQL managée et persistante. Ne pas utiliser SQLite sur le système de fichiers éphémère d'une fonction Vercel : les licences risqueraient de disparaître.
- Générer `FLASK_SECRET_KEY` et `FERNET_KEY` de manière sécurisée. Conserver la même `FERNET_KEY` après déploiement, sinon les anciennes clés API chiffrées ne pourront plus être déchiffrées.
- `ADMIN_PASSWORD_HASH` doit être un hash Werkzeug, pas le mot de passe en clair.

**Important :** cette archive prépare la structure de déploiement, mais ne constitue pas une validation de production. Il faut configurer PostgreSQL et les variables secrètes dans Vercel, puis tester le site et l'administration avant de le partager.
