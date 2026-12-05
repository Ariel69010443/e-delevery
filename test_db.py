
from app.database import tester_connexion

try:
    resultat = tester_connexion()
    print("Connexion PostgreSQL réussie !")
    print("Résultat du test :", resultat)
except Exception as erreur:
    print("Échec de la connexion :")
    print(erreur)
