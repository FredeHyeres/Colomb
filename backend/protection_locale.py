"""Mode bureau : refuse les écritures envoyées par un autre site.

Colomb n'écoute que sur 127.0.0.1 et vérifie l'en-tête Host (main.py). Cela
ne suffit pas : une page ouverte dans le navigateur, sur n'importe quel site,
peut envoyer un formulaire ou un fetch() « simple » (sans pré-vérification
CORS) vers http://127.0.0.1:8770 ; le navigateur y met alors Host:
127.0.0.1:8770. CORS l'empêche seulement de lire la réponse, pas d'écrire.
Exemple : l'import CSV (formulaire multipart). (Un JSON envoyé sans
Content-Type n'est plus lu par FastAPI depuis sa version 0.12x, mais le
contrôle de l'origine reste nécessaire pour les formulaires.)

Le navigateur ajoute toujours l'en-tête Origin à ces requêtes. Les méthodes
qui modifient des données (POST, PUT, PATCH, DELETE) sont donc refusées
(403) quand Origin est présent et n'est pas l'adresse de Colomb :
http://127.0.0.1:<port> ou http://localhost:<port>, avec le port de l'en-tête
Host. Sans Origin (scripts, outils en ligne de commande, tests), rien ne
change. Les lectures (GET) ne sont pas concernées.
"""
from starlette.datastructures import Headers
from starlette.responses import JSONResponse

METHODES_PROTEGEES = {"POST", "PUT", "PATCH", "DELETE"}


def origines_autorisees(host: str, hotes) -> set:
    """Adresses de Colomb pour cet en-tête Host (« 127.0.0.1:8770 », « localhost »…)."""
    port = host.rpartition(":")[2] if ":" in host else ""
    suffixe = f":{port}" if port and port != "80" else ""
    return {f"http://{hote}{suffixe}" for hote in hotes}


class OrigineLocaleMiddleware:
    def __init__(self, app, hotes):
        self.app = app
        self.hotes = list(hotes)

    async def __call__(self, scope, receive, send):
        if scope["type"] == "http" and scope["method"] in METHODES_PROTEGEES:
            entetes = Headers(scope=scope)
            origine = entetes.get("origin")
            if origine is not None and origine.lower() not in origines_autorisees(
                    entetes.get("host", "").lower(), self.hotes):
                reponse = JSONResponse(status_code=403, content={
                    "detail": "Requête refusée : elle a été envoyée par une autre page "
                              f"que Colomb (origine : {origine})."})
                await reponse(scope, receive, send)
                return
        await self.app(scope, receive, send)
