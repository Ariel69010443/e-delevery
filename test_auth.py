
from app.core.auth import creer_jeton, decoder_jeton

jeton = creer_jeton({"sub": "1"})

print("Jeton créé :", bool(jeton))

donnees = decoder_jeton(jeton)

print("Identifiant :", donnees["sub"])
print("Création et vérification réussies !")
