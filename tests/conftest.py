import copy

import pytest

from sitekiln.offline import draft_spec


@pytest.fixture
def spec():
    return copy.deepcopy(draft_spec('A coffee shop called "Miga" in Valparaíso', "en"))


@pytest.fixture
def full_spec(spec):
    """A spec that uses every section type."""
    spec["site"]["url"] = "https://miga.example.com"
    spec["pages"].append(
        {
            "slug": "about",
            "title": "About us",
            "description": "Who we are.",
            "sections": [
                {
                    "type": "text",
                    "heading": "Our story",
                    "paragraphs": ["We opened in 2019.", "We still bake <daily> & early."],
                },
                {
                    "type": "testimonials",
                    "heading": "Kind words",
                    "items": [{"quote": "Best bread in town.", "author": "Ana", "role": "Neighbour"}],
                },
                {
                    "type": "gallery",
                    "heading": "Inside",
                    "images": [
                        {"src": "img/counter.jpg", "alt": "The wooden counter with fresh loaves"},
                        {"src": "img/pattern.svg", "alt": "", "decorative": True},
                    ],
                },
                {
                    "type": "pricing",
                    "heading": "Coffee club",
                    "plans": [
                        {
                            "name": "Monthly",
                            "price": "$20",
                            "period": "/month",
                            "features": ["One coffee a day"],
                            "highlight": True,
                            "cta": {"label": "Join the club", "href": "contact"},
                        }
                    ],
                },
                {
                    "type": "cta",
                    "heading": "Come by",
                    "text": "We are open every day.",
                    "button": {"label": "See opening hours", "href": "contact#contact"},
                },
            ],
        }
    )
    return spec
