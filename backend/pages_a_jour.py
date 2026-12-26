"""pages_a_jour.py — Mode bureau : pages, scripts, traductions et photos
jamais resservies depuis le cache du navigateur sans demander à Colomb.

Chaque réponse sans en-tête Cache-Control reçoit « Cache-Control: no-cache » :
le navigateur garde sa copie, mais redemande à chaque fois si elle a changé
(ETag et Last-Modified des fichiers ; réponse 304, sans contenu, si rien n'a
changé). Ainsi :
- après une mise à jour de Colomb, un onglet rouvert ou rechargé charge les
  nouvelles pages et les nouveaux scripts, jamais un mélange d'anciens et de
  nouveaux ;
- après une restauration, une photo de même nom affiche la photo restaurée.

Docker : rien de changé (nginx sert les pages).
"""
from starlette.datastructures import MutableHeaders


class PagesAJourMiddleware:
    def __init__(self, app):
        self.app = app

    async def __call__(self, scope, receive, send):
        if scope["type"] != "http":
            await self.app(scope, receive, send)
            return

        async def envoyer(message):
            if message["type"] == "http.response.start":
                entetes = MutableHeaders(scope=message)
                if "cache-control" not in entetes:
                    entetes["Cache-Control"] = "no-cache"
            await send(message)

        await self.app(scope, receive, envoyer)
