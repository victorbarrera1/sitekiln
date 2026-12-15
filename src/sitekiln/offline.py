"""A deterministic drafter used when no model is available.

It reads a short brief, guesses the kind of site, its name, language and city,
and fills a starter spec. It also understands a small set of edit commands.
The result is a real, valid spec you can keep editing by hand or with a model;
it never invents reviews, prices or contact details (placeholders are clearly
marked).
"""

from __future__ import annotations

import copy
import re
import unicodedata
from typing import Any

from sitekiln.spec import SPEC_VERSION


class EditNotUnderstood(ValueError):
    pass


def _fold(text: str) -> str:
    return "".join(c for c in unicodedata.normalize("NFKD", text.lower()) if not unicodedata.combining(c))


_ES_WORDS = {
    "de",
    "la",
    "el",
    "para",
    "una",
    "un",
    "con",
    "en",
    "y",
    "mi",
    "sitio",
    "pagina",
    "web",
    "nuestro",
    "que",
    "los",
    "las",
}
_EN_WORDS = {"the", "a", "an", "for", "with", "my", "site", "page", "website", "and", "our", "of", "in", "that"}


def detect_lang(brief: str) -> str:
    words = re.findall(r"[a-zñ]+", _fold(brief))
    es = sum(w in _ES_WORDS for w in words)
    en = sum(w in _EN_WORDS for w in words)
    return "es" if es > en else "en"


# kind -> keywords, palette, font, and copy per language
KINDS: dict[str, dict[str, Any]] = {
    "cafe": {
        "keywords": ["cafe", "coffee", "cafeteria", "bakery", "panaderia", "pasteleria", "brunch", "tea", "te "],
        "theme": {"primary": "#9a3412", "background": "#fffaf3", "text": "#2b1d12", "font": "serif", "radius": 14},
        "en": {
            "tagline": "Good coffee, fresh bread and a table waiting for you",
            "features": [
                ("Roasted in small batches", "Beans from small farms, roasted every week."),
                ("Baked every morning", "Bread and pastries made before we open."),
                ("Stay as long as you like", "Free wifi, plugs and quiet corners."),
            ],
            "cta": "See opening hours",
        },
        "es": {
            "tagline": "Buen café, pan recién horneado y una mesa esperándote",
            "features": [
                ("Tostado en pequeños lotes", "Granos de pequeños productores, tostados cada semana."),
                ("Horneado cada mañana", "Pan y pasteles hechos antes de abrir."),
                ("Quédate el tiempo que quieras", "Wifi gratis, enchufes y rincones tranquilos."),
            ],
            "cta": "Ver horarios",
        },
    },
    "restaurant": {
        "keywords": ["restaurant", "restaurante", "bistro", "pizzeria", "sushi", "food", "comida", "picada"],
        "theme": {"primary": "#b91c1c", "background": "#fffdf8", "text": "#1f1a17", "font": "serif", "radius": 8},
        "en": {
            "tagline": "Seasonal food, cooked with care",
            "features": [
                ("Seasonal menu", "Dishes change with what local producers bring in."),
                ("Book a table", "Reservations for small groups and celebrations."),
                ("Take away", "Order ahead and pick up on your way home."),
            ],
            "cta": "Book a table",
        },
        "es": {
            "tagline": "Comida de temporada, hecha con cariño",
            "features": [
                ("Menú de temporada", "Los platos cambian con lo que traen los productores locales."),
                ("Reserva tu mesa", "Reservas para grupos pequeños y celebraciones."),
                ("Para llevar", "Pide con anticipación y retira de camino a casa."),
            ],
            "cta": "Reservar mesa",
        },
    },
    "gym": {
        "keywords": ["gym", "gimnasio", "fitness", "crossfit", "yoga", "pilates", "training", "entrenamiento", "box"],
        "theme": {"primary": "#ea580c", "background": "#0f1115", "text": "#f5f5f4", "font": "sans", "radius": 6},
        "en": {
            "tagline": "Train with people who know your name",
            "features": [
                ("Coached classes", "Every class has a coach who adapts it to your level."),
                ("Open early and late", "Train before work or after dinner."),
                ("First week free", "Try every class before you choose a plan."),
            ],
            "cta": "Book a free class",
        },
        "es": {
            "tagline": "Entrena con gente que sabe tu nombre",
            "features": [
                ("Clases guiadas", "Cada clase tiene un coach que la adapta a tu nivel."),
                ("Abierto temprano y tarde", "Entrena antes del trabajo o después de cenar."),
                ("Primera semana gratis", "Prueba todas las clases antes de elegir un plan."),
            ],
            "cta": "Agendar clase gratis",
        },
        "pricing": True,
    },
    "health": {
        "keywords": [
            "dentist",
            "dental",
            "dentista",
            "clinic",
            "clinica",
            "doctor",
            "medico",
            "kine",
            "physio",
            "psicolog",
            "therapy",
            "terapia",
            "pharmacy",
            "farmacia",
            "vet",
            "veterinari",
        ],
        "theme": {"primary": "#0f766e", "background": "#f8fafc", "text": "#0f172a", "font": "sans", "radius": 12},
        "en": {
            "tagline": "Care that fits your schedule",
            "features": [
                ("Book online", "Choose a time that works for you."),
                ("Clear prices", "Know what each visit costs before you come."),
                ("Easy to reach", "Close to public transport, with step-free access."),
            ],
            "cta": "Book an appointment",
        },
        "es": {
            "tagline": "Atención que se adapta a tu horario",
            "features": [
                ("Reserva en línea", "Elige la hora que te acomode."),
                ("Precios claros", "Sabe cuánto cuesta cada atención antes de venir."),
                ("Fácil de llegar", "Cerca del transporte público y con acceso sin escalones."),
            ],
            "cta": "Reservar hora",
        },
    },
    "software": {
        "keywords": [
            "saas",
            "app",
            "startup",
            "software",
            "platform",
            "plataforma",
            "api",
            "tool",
            "herramienta",
            "cli",
        ],
        "theme": {"primary": "#4f46e5", "background": "#ffffff", "text": "#111827", "font": "sans", "radius": 10},
        "en": {
            "tagline": "Do the boring part in seconds",
            "features": [
                ("Set up in minutes", "Connect your account and start right away."),
                ("Works with your tools", "Import from the files and apps you already use."),
                ("Your data stays yours", "Export everything at any time."),
            ],
            "cta": "Start free",
        },
        "es": {
            "tagline": "Haz la parte aburrida en segundos",
            "features": [
                ("Listo en minutos", "Conecta tu cuenta y empieza al tiro."),
                ("Funciona con tus herramientas", "Importa desde los archivos y apps que ya usas."),
                ("Tus datos son tuyos", "Exporta todo cuando quieras."),
            ],
            "cta": "Empezar gratis",
        },
        "pricing": True,
    },
    "portfolio": {
        "keywords": [
            "portfolio",
            "portafolio",
            "photograph",
            "fotograf",
            "designer",
            "disenador",
            "illustrat",
            "ilustrad",
            "artist",
            "artista",
            "freelance",
            "developer",
            "desarrollador",
            "cv",
            "resume",
        ],
        "theme": {"primary": "#1d4ed8", "background": "#fafaf9", "text": "#1c1917", "font": "sans", "radius": 4},
        "en": {
            "tagline": "Selected work and how to reach me",
            "features": [
                ("What I do", "A short description of the work you do best."),
                ("How I work", "From the first call to the final delivery."),
                ("Who I work with", "The kinds of people and teams you help."),
            ],
            "cta": "Get in touch",
        },
        "es": {
            "tagline": "Trabajos seleccionados y cómo contactarme",
            "features": [
                ("Qué hago", "Una descripción breve de lo que mejor haces."),
                ("Cómo trabajo", "Desde la primera llamada hasta la entrega final."),
                ("Con quién trabajo", "El tipo de personas y equipos a los que ayudas."),
            ],
            "cta": "Escríbeme",
        },
    },
    "generic": {
        "keywords": [],
        "theme": {"primary": "#2563eb", "background": "#ffffff", "text": "#111827", "font": "sans", "radius": 10},
        "en": {
            "tagline": "Everything you need to know, in one place",
            "features": [
                ("What we offer", "A short description of your main service."),
                ("Why choose us", "What makes you different, in one sentence."),
                ("How to start", "The first step a visitor should take."),
            ],
            "cta": "Contact us",
        },
        "es": {
            "tagline": "Todo lo que necesitas saber, en un solo lugar",
            "features": [
                ("Qué ofrecemos", "Una descripción breve de tu servicio principal."),
                ("Por qué elegirnos", "Lo que te hace distinto, en una frase."),
                ("Cómo empezar", "El primer paso que debería dar quien visita."),
            ],
            "cta": "Contáctanos",
        },
    },
}

TEXT = {
    "en": {
        "services": "What we offer",
        "contact": "Contact",
        "contact_text": "Write to us and we will answer within a day.",
        "faq": "Frequently asked questions",
        "faq_items": [
            ("How do I get in touch?", "Use the contact page, or write to the email shown there."),
            ("Where are you?", "Our address is on the contact page."),
        ],
        "pricing": "Plans",
        "pricing_intro": "Placeholder prices: replace them with yours.",
        "plans": [
            ("Basic", "$0", "/month", ["Everything you need to start"]),
            ("Plus", "$19", "/month", ["Everything in Basic", "Priority support"]),
        ],
        "choose": "Choose",
        "footer": "Built with sitekiln",
        "contact_nav": "Contact",
        "hours": ["Monday to Friday, 9:00 to 18:00"],
        "home_cta": "See what we offer",
    },
    "es": {
        "services": "Qué ofrecemos",
        "contact": "Contacto",
        "contact_text": "Escríbenos y te respondemos en menos de un día.",
        "faq": "Preguntas frecuentes",
        "faq_items": [
            ("¿Cómo los contacto?", "Usa la página de contacto o escribe al correo que aparece ahí."),
            ("¿Dónde están?", "Nuestra dirección está en la página de contacto."),
        ],
        "pricing": "Planes",
        "pricing_intro": "Precios de ejemplo: reemplázalos por los tuyos.",
        "plans": [
            ("Básico", "$0", "/mes", ["Todo lo que necesitas para empezar"]),
            ("Plus", "$19.990", "/mes", ["Todo lo del Básico", "Soporte prioritario"]),
        ],
        "choose": "Elegir",
        "footer": "Hecho con sitekiln",
        "contact_nav": "Contacto",
        "hours": ["Lunes a viernes, 9:00 a 18:00"],
        "home_cta": "Ver lo que ofrecemos",
    },
}

_NAME_PATTERNS = [
    r"[\"“«']([^\"”»']{2,60})[\"”»']",
    r"\b(?:called|named)\s+([A-Z0-9][\w&'’.-]*(?:\s+[A-Z0-9][\w&'’.-]*){0,4})",
    r"\b(?:llamad[oa]|se llama|de nombre)\s+([A-ZÁÉÍÓÚÑ0-9][\w&'’.-]*(?:\s+[A-ZÁÉÍÓÚÑ0-9][\w&'’.-]*){0,4})",
]
_CITY_PATTERN = (
    r"\b(?:in|en)\s+([A-ZÁÉÍÓÚÑ][\wáéíóúñ]+(?:\s+(?:(?:de|del|de la|do|da)\s+)?[A-ZÁÉÍÓÚÑ][\wáéíóúñ]+){0,2})"
)


def detect_kind(brief: str) -> str:
    text = " " + _fold(brief) + " "
    best, score = "generic", 0
    for kind, data in KINDS.items():
        hits = sum(1 for k in data["keywords"] if k in text)
        if hits > score:
            best, score = kind, hits
    return best


def detect_name(brief: str) -> str | None:
    for pattern in _NAME_PATTERNS:
        m = re.search(pattern, brief)
        if m:
            return m.group(1).strip(" .,")
    return None


def detect_city(brief: str) -> str | None:
    m = re.search(_CITY_PATTERN, brief)
    return m.group(1) if m else None


def draft_spec(brief: str, lang: str | None = None) -> dict[str, Any]:
    lang = lang if lang in TEXT else detect_lang(brief)
    kind = detect_kind(brief)
    data = KINDS[kind]
    copy_ = data[lang]
    t = TEXT[lang]
    name = detect_name(brief) or ("Mi sitio" if lang == "es" else "My site")
    city = detect_city(brief)
    tagline = copy_["tagline"]
    description = f"{name}: {tagline[0].lower() + tagline[1:]}" + (f" ({city})" if city else "") + "."

    home = [
        {
            "type": "hero",
            "heading": name,
            "subheading": tagline + (f" — {city}." if city else "."),
            "cta": {"label": copy_["cta"], "href": "contact"},
            "secondary_cta": {"label": t["home_cta"], "href": "#features"},
        },
        {
            "type": "features",
            "id": "features",
            "heading": t["services"],
            "items": [{"title": a, "text": b} for a, b in copy_["features"]],
        },
    ]
    if data.get("pricing"):
        home.append(
            {
                "type": "pricing",
                "heading": t["pricing"],
                "intro": t["pricing_intro"],
                "plans": [
                    {
                        "name": n,
                        "price": p,
                        "period": per,
                        "features": feats,
                        "highlight": i == 1,
                        "cta": {"label": f"{t['choose']} {n}", "href": "contact"},
                    }
                    for i, (n, p, per, feats) in enumerate(t["plans"])
                ],
            }
        )
    home.append(
        {
            "type": "faq",
            "heading": t["faq"],
            "items": [{"question": q, "answer": a} for q, a in t["faq_items"]],
        }
    )

    contact: dict[str, Any] = {
        "type": "contact",
        "heading": t["contact"],
        "text": t["contact_text"],
        "email": "hello@example.com",
        "hours": t["hours"],
    }
    if city:
        contact["address"] = city

    return {
        "version": SPEC_VERSION,
        "site": {"name": name, "description": description[:300], "lang": lang, "footer": f"© {name} · {t['footer']}"},
        "theme": dict(data["theme"]),
        "pages": [
            {"slug": "index", "title": name, "sections": home},
            {"slug": "contact", "title": t["contact"], "nav_label": t["contact_nav"], "sections": [contact]},
        ],
    }


# ---------------------------------------------------------------- edits

SECTION_WORDS = {
    "hero": ["hero", "banner", "portada", "cabecera"],
    "features": ["features", "feature", "services", "servicios", "caracteristicas", "beneficios"],
    "pricing": ["pricing", "prices", "plans", "precios", "planes", "tarifas"],
    "faq": ["faq", "questions", "preguntas", "preguntas frecuentes"],
    "testimonials": ["testimonials", "reviews", "testimonios", "resenas"],
    "gallery": ["gallery", "photos", "galeria", "fotos"],
    "contact": ["contact", "contacto"],
    "cta": ["cta", "call to action", "llamado"],
    "text": ["text", "about", "texto", "nosotros"],
}

COLOR_NAMES = {
    "red": "#dc2626",
    "rojo": "#dc2626",
    "orange": "#ea580c",
    "naranjo": "#ea580c",
    "naranja": "#ea580c",
    "yellow": "#ca8a04",
    "amarillo": "#ca8a04",
    "green": "#16a34a",
    "verde": "#16a34a",
    "teal": "#0d9488",
    "turquesa": "#0d9488",
    "blue": "#2563eb",
    "azul": "#2563eb",
    "purple": "#7c3aed",
    "morado": "#7c3aed",
    "violeta": "#7c3aed",
    "pink": "#db2777",
    "rosado": "#db2777",
    "rosa": "#db2777",
    "brown": "#92400e",
    "cafe": "#92400e",
    "black": "#111111",
    "negro": "#111111",
    "gray": "#4b5563",
    "grey": "#4b5563",
    "gris": "#4b5563",
}


def _section_type(word: str) -> str | None:
    word = _fold(word).strip()
    for kind, words in SECTION_WORDS.items():
        if word in words or word.rstrip("s") in words:
            return kind
    return None


def _find_sections(spec: dict[str, Any], kind: str) -> list[str]:
    out = []
    for i, page in enumerate(spec["pages"]):
        for j, section in enumerate(page["sections"]):
            if section["type"] == kind:
                out.append(f"/pages/{i}/sections/{j}")
    return out


def draft_patch(spec: dict[str, Any], instruction: str) -> list[dict[str, Any]]:
    """Translate a small set of plain-language edits into JSON Patch operations."""
    raw = instruction.strip()
    text = _fold(raw)
    lang = spec["site"].get("lang", "en")
    t = TEXT.get(lang[:2], TEXT["en"])

    quoted = re.search(r"[\"“«']([^\"”»']+)[\"”»']", raw)
    tail = re.search(r"\b(?:to|a|por)\s+(.+)$", raw)
    value = quoted.group(1) if quoted else (tail.group(1).strip(" .\"'") if tail else None)

    if re.search(r"\b(dark|oscur[oa])\b", text):
        return [
            {"op": "replace", "path": "/theme/background", "value": "#0f1115"},
            {"op": "replace", "path": "/theme/text", "value": "#f5f5f4"},
        ]
    if re.search(r"\b(light|clar[oa])\b(?!.*colou?r)", text):
        return [
            {"op": "replace", "path": "/theme/background", "value": "#ffffff"},
            {"op": "replace", "path": "/theme/text", "value": "#111827"},
        ]
    m = re.search(r"\b(serif|sans|mono|rounded)\b", text)
    if m and re.search(r"\b(font|fuente|letra|tipografia)\b", text):
        return [{"op": "replace" if "font" in spec["theme"] else "add", "path": "/theme/font", "value": m.group(1)}]
    if re.search(r"\b(colou?r|color)\b", text):
        hexm = re.search(r"#[0-9a-fA-F]{6}\b", raw)
        color = hexm.group(0).lower() if hexm else None
        if not color:
            for word, code in COLOR_NAMES.items():
                if re.search(rf"\b{word}\b", text):
                    color = code
                    break
        if color:
            return [{"op": "replace", "path": "/theme/primary", "value": color}]
    if re.search(r"\b(rename|name|nombre)\b", text) and value:
        return [{"op": "replace", "path": "/site/name", "value": value}]
    if re.search(r"\b(headline|heading|title|titulo|titular)\b", text) and value:
        heroes = _find_sections(spec, "hero")
        if heroes:
            return [{"op": "replace", "path": heroes[0] + "/heading", "value": value}]
    m = re.search(
        r"\b(remove|delete|drop|quita|quitar|elimina|eliminar|borra|borrar)\b\s+(?:the\s+|la\s+|el\s+|los\s+|las\s+)?(?:seccion\s+(?:de\s+)?)?([a-z ]+?)(?:\s+section|\s+seccion)?$",
        text,
    )
    if m:
        kind = _section_type(m.group(2))
        if kind:
            paths = _find_sections(spec, kind)
            if paths:
                return [{"op": "remove", "path": p} for p in reversed(paths)]
    m = re.search(
        r"\b(add|agrega|agregar|anade|suma)\b\s+(?:a\s+|an\s+|una\s+|un\s+)?(?:seccion\s+(?:de\s+)?)?([a-z ]+?)(?:\s+section|\s+seccion)?$",
        text,
    )
    if m:
        kind = _section_type(m.group(2))
        if kind == "faq":
            section = {
                "type": "faq",
                "heading": t["faq"],
                "items": [{"question": q, "answer": a} for q, a in t["faq_items"]],
            }
        elif kind == "pricing":
            section = {
                "type": "pricing",
                "heading": t["pricing"],
                "intro": t["pricing_intro"],
                "plans": [{"name": n, "price": p, "period": per, "features": f} for n, p, per, f in t["plans"]],
            }
        elif kind == "contact":
            section = {
                "type": "contact",
                "heading": t["contact"],
                "text": t["contact_text"],
                "email": "hello@example.com",
            }
        else:
            section = None
        if section is not None:
            return [{"op": "add", "path": "/pages/0/sections/-", "value": copy.deepcopy(section)}]
    raise EditNotUnderstood(
        "the offline drafter only understands simple edits (rename, headline, colour, font, dark/light, "
        "add/remove a section). Use a model for anything else: --provider ollama or --provider openai."
    )
