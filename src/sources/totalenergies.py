"""TotalEnergies : postes « Débutant » du site carrières (fil Emploi).

Découverte du 02/12 : TotalEnergies publie chaque semaine des contrats de professionnalisation
de 12 mois, 100 % en entreprise, réservés aux jeunes diplômés de Bac+5 (« Ingénieur Data
Solaire et IA débutant », « Assistant(e) data & reporting finance débutant(e) »…). Ils ne
passent ni par France Travail ni par HelloWork. Ce ne sont pas des alternances (pas d'école) :
la source les présente comme des CDD de 12 mois, pour qu'ils entrent dans le fil Emploi.

La page de recherche est du HTML statique : une carte `article--result` par offre, avec la
date (JJ-MM-AAAA), le pays, le type de contrat et l'entité. Ni lieu précis ni description
dans la liste : le titre suffit au tri par métier, le reste se lit sur la page de l'offre.
Condition rappelée dans chaque offre : titre de séjour valable 13 mois à l'embauche.
"""
from __future__ import annotations

import html
import logging
import re
import time
from urllib.parse import quote

from src.models import Fil, Offre
from src.sources import Contexte, SourceIndisponible

NOM = "totalenergies"
logger = logging.getLogger(__name__)

URL = "https://jobs.totalenergies.com/fr_FR/careers/SearchJobs/{}"
_CARTE = re.compile(r'<div class="article article--result".*?(?=<div class="article article--result"|$)', re.S)
_LIEN = re.compile(r'<a class="link" href="(?P<url>[^"]+/JobDetail/[^"]+?/(?P<id>\d+))"\s*>(?P<titre>.*?)</a>', re.S)
_CHAMP = re.compile(r'list-item-(?P<nom>jobCreationDate|jobCountry|employmentType|jobEmployerCompany)">(?P<val>.*?)</li>', re.S)
PROGRAMME = ("Programme Débutant TotalEnergies : contrat de professionnalisation de 12 mois, 100 % en "
             "entreprise, pour jeunes diplômés de Bac+5. Titre de séjour valable 13 mois exigé à l'embauche.")


def _texte(s: str) -> str:
    return " ".join(html.unescape(re.sub(r"<[^>]+>", " ", s)).split())


def lire_page(texte: str) -> list[Offre]:
    offres = []
    for carte in _CARTE.findall(texte or ""):
        lien = _LIEN.search(carte)
        if not lien:
            continue
        champs = {m["nom"]: _texte(m["val"]) for m in _CHAMP.finditer(carte)}
        if champs.get("jobCountry", "France") != "France":
            continue
        jour = champs.get("jobCreationDate", "")
        date = f"{jour[6:10]}-{jour[3:5]}-{jour[0:2]}" if re.fullmatch(r"\d{2}-\d{2}-\d{4}", jour) else ""
        entite = champs.get("jobEmployerCompany", "")
        debutant = "professionnalisation" in champs.get("employmentType", "").lower()
        offres.append(Offre(
            source=NOM,
            id_source=lien["id"],
            titre=_texte(lien["titre"]),
            entreprise=entite if "totalenergies" in entite.lower() else f"TotalEnergies ({entite})".replace(" ()", ""),
            lieu="France",
            url=lien["url"],
            description=PROGRAMME if debutant else "",
            contrat_brut="CDD - 12 Mois" if debutant else champs.get("employmentType", ""),
            date_publication=date,
            fil_demande=Fil.EMPLOI,
        ))
    return offres


def fetch(ctx: Contexte) -> list[Offre]:
    cfg = ctx.config.sources.totalenergies
    par_id: dict[str, Offre] = {}
    reponses = 0
    for i, mots in enumerate(cfg.recherches):
        if i:
            time.sleep(cfg.delai_secondes)
        r = ctx.get(URL.format(quote(mots)))
        if r is None:
            continue
        reponses += 1
        for o in lire_page(r.text):
            par_id.setdefault(o.id_source, o)
    if not reponses:
        raise SourceIndisponible("site carrières TotalEnergies injoignable")
    return list(par_id.values())
