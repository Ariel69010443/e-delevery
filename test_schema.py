
from app.schemas.utilisateur import UtilisateurCreate

utilisateur = UtilisateurCreate(
    nom="Ariel",
    telephone="+33123456789",
    email="ariel@example.com",
    mot_de_passe="motdepasse123",
    role="client",
)

print(utilisateur)
print("Validation réussie !")
