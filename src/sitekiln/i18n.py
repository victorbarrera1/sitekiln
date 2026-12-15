"""The few fixed words that sitekiln itself puts on a page."""

from __future__ import annotations

STRINGS: dict[str, dict[str, str]] = {
    "en": {
        "skip": "Skip to content",
        "nav": "Main",
        "name": "Name",
        "email": "Email",
        "message": "Message",
        "send": "Send message",
        "phone": "Phone",
        "address": "Address",
        "hours": "Opening hours",
        "popular": "Most popular",
        "plans": "Plans",
        "home": "Home",
        "required": "required",
    },
    "es": {
        "skip": "Saltar al contenido",
        "nav": "Principal",
        "name": "Nombre",
        "email": "Correo",
        "message": "Mensaje",
        "send": "Enviar mensaje",
        "phone": "Teléfono",
        "address": "Dirección",
        "hours": "Horario",
        "popular": "El más elegido",
        "plans": "Planes",
        "home": "Inicio",
        "required": "obligatorio",
    },
    "pt": {
        "skip": "Pular para o conteúdo",
        "nav": "Principal",
        "name": "Nome",
        "email": "E-mail",
        "message": "Mensagem",
        "send": "Enviar mensagem",
        "phone": "Telefone",
        "address": "Endereço",
        "hours": "Horário",
        "popular": "Mais escolhido",
        "plans": "Planos",
        "home": "Início",
        "required": "obrigatório",
    },
    "fr": {
        "skip": "Aller au contenu",
        "nav": "Principale",
        "name": "Nom",
        "email": "E-mail",
        "message": "Message",
        "send": "Envoyer le message",
        "phone": "Téléphone",
        "address": "Adresse",
        "hours": "Horaires",
        "popular": "Le plus choisi",
        "plans": "Offres",
        "home": "Accueil",
        "required": "obligatoire",
    },
}


def strings(lang: str) -> dict[str, str]:
    return STRINGS.get(lang.split("-")[0].lower(), STRINGS["en"])
