# Backend e-delevery

## Installation locale (Windows)

Depuis ce dossier, installez les dépendances dans l’environnement virtuel :

```powershell
.\venv\Scripts\Activate.ps1
python -m pip install -r requirements.txt
```

Le fichier `.env` doit définir `DATABASE_URL` avec la chaîne PostgreSQL de
votre projet Supabase et `JWT_SECRET_KEY`. Ne partagez pas ce fichier et
utilisez une clé secrète longue et aléatoire.

Après avoir configuré `DATABASE_URL`, initialisez le schéma Supabase une seule
fois, puis démarrez l’API :

```powershell
python init_db.py
uvicorn app.main:app --host 0.0.0.0 --port 8000 --reload
```

`init_db.py` crée les tables des utilisateurs, missions et évaluations, puis
ajoute les colonnes manquantes pour les rôles, le code de réception et les
motifs d’annulation. Les anciens comptes sont considérés comme des comptes
client. Cette mise à jour est additive ; sauvegardez néanmoins la base avant
toute évolution de schéma.

Pour Render, définissez également `DATABASE_URL` dans les variables
d’environnement du service avec la chaîne PostgreSQL fournie par Supabase.
N’ajoutez pas cette chaîne au dépôt. Sur un nouveau déploiement Render, une fois
cette variable configurée, ouvrez le Shell du service et exécutez une fois :

```bash
python init_db.py
```

Cette étape crée les tables avant que l’API reçoive des inscriptions ou des
connexions.

La documentation interactive de l’API est disponible sur
`http://127.0.0.1:8000/docs`.

## Parcours MVP

- Les comptes ont un rôle `client` ou `livreur`.
- Le client publie une mission pour la journée, avec départ, destination,
  description, créneau et montant indicatif en XOF.
- Le premier livreur qui postule prend la mission ; le montant n’est pas payé
  dans l’application.
- Le client peut annuler tant que la mission n’a pas commencé. Le livreur
  peut libérer une mission acceptée avant de la commencer en donnant un motif.
- Le livreur commence la mission, signale la remise du colis, puis saisit le
  code à six chiffres que le client a communiqué au destinataire. Ce code est
  généré côté serveur, stocké sous forme de HMAC, limité à cinq tentatives et
  invalidé après usage. Le client peut en générer un nouveau depuis la mission.
- Le code est affiché dans l’application client et doit être transmis
  manuellement au destinataire ; aucun SMS n’est envoyé par le MVP.
- Une fois le code vérifié, la livraison est terminée et le client peut noter
  le livreur de 1 à 5.
- Le profil du livreur présente son nom, son nombre de livraisons terminées,
  sa moyenne et ses notes. Le téléphone n’est affiché qu’au livreur lui-même
  ou au client ayant une mission acceptée avec lui ; l’adresse e-mail n’est
  jamais exposée dans le profil public.

Pour une application Flutter Web sur une origine différente, configurez
`CORS_ORIGINS` dans `.env` avec une liste d’origines séparées par des virgules.
"# e-delevery" 
