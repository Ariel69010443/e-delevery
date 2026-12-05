
from app.core.security import hacher_mot_de_passe, verifier_mot_de_passe

mot_de_passe = "motdepasse123"

mot_de_passe_hache = hacher_mot_de_passe(mot_de_passe)

print("Mot de passe haché :", mot_de_passe_hache)
print("Vérification correcte :", verifier_mot_de_passe(
    mot_de_passe, mot_de_passe_hache
))
print("Vérification incorrecte :", verifier_mot_de_passe(
    "mauvaismotdepasse", mot_de_passe_hache
))
