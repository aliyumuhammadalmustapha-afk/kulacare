import json
from django.http import HttpResponse
from django.shortcuts import render


def pwa_shell(request):
    """Static offline-capable PWA shell for the Field App (/app/)."""
    return render(request, "field_app/app_shell.html")


def pwa_login(request):
    """Static offline-capable Login shell (/app/login/)."""
    return render(request, "field_app/login.html")


def manifest_json(request):
    manifest = {
        "name": "KulaCare — Offline Primary Care Assistant",
        "short_name": "KulaCare",
        "start_url": "/app/",
        "scope": "/",
        "display": "standalone",
        "background_color": "#F8FAF9",
        "theme_color": "#0F766E",
        "description": "Offline-first clinical decision support PWA for rural primary health workers (academic prototype).",
        "icons": [
            {
                "src": "/static/icons/icon-192.svg",
                "sizes": "192x192",
                "type": "image/svg+xml",
                "purpose": "any maskable",
            },
            {
                "src": "/static/icons/icon-512.svg",
                "sizes": "512x512",
                "type": "image/svg+xml",
                "purpose": "any maskable",
            },
        ],
    }
    return HttpResponse(json.dumps(manifest), content_type="application/manifest+json")


def service_worker(request):
    """Serve Service Worker at root scope so it controls /app/ and /static/."""
    response = render(request, "field_app/sw.js", content_type="application/javascript")
    response["Service-Worker-Allowed"] = "/"
    response["Cache-Control"] = "no-cache"
    return response
