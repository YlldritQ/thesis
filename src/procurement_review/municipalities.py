"""The 38 municipalities of Kosovo as contracting authorities.

A tender is attributed to a municipality only when the municipal
administration itself is the buyer (``Kuvendi Komunal``, ``Komuna``,
``Opština``). Hospitals, universities, utilities, courts and other public
bodies located in a municipality are separate contracting authorities and are
never attributed to it. The mapping is a fixed list of names; nothing is
inferred from text similarity.
"""

from __future__ import annotations

import json
import re
import unicodedata
from pathlib import Path

import numpy as np
import pandas as pd

from thesis.lineage import file_sha256

# (name in standard Albanian, key in upper-case ASCII as it occurs in buyer names)
# The northern Mitrovica entry must precede the southern one.
MUNICIPALITIES: tuple[tuple[str, str], ...] = (
    ("Deçan", r"DECAN"),
    ("Dragash", r"DRAGASH"),
    ("Ferizaj", r"FERIZAJ"),
    ("Fushë Kosovë", r"FUSHE KOSOV"),
    ("Gjakovë", r"GJAKOV"),
    ("Gjilan", r"GJILAN"),
    ("Gllogoc", r"GLLOGOC|DRENAS"),
    ("Graçanicë", r"GRACANIC"),
    ("Hani i Elezit", r"HANI I ELEZIT|ELEZ HAN"),
    ("Istog", r"ISTOG"),
    ("Junik", r"JUNIK"),
    ("Kaçanik", r"KACANIK"),
    ("Kamenicë", r"KAMENIC"),
    ("Klinë", r"KLIN"),
    ("Kllokot", r"KLLOKOT|KLOKOT"),
    ("Leposaviq", r"LEPOSAV"),
    ("Lipjan", r"LIPJAN|LIPIJAN|LIPLJAN"),
    ("Malishevë", r"MALISHEV"),
    ("Mamushë", r"MAMUSH"),
    ("Mitrovicë e Veriut", r"SEVERNA MITROVIC|MITROVIC\w* E VERIUT|MITROVICA VERIORE"),
    ("Mitrovicë", r"MITROVIC"),
    ("Novobërdë", r"NOVO BRDO|NOVOBERD|NOVOBRD|ARTAN"),
    ("Obiliq", r"OBILIQ|OBILIC"),
    ("Partesh", r"PARTES"),
    ("Pejë", r"PEJ(?:E|A|ES)\b"),
    ("Podujevë", r"PODUJEV|BESIAN"),
    ("Prishtinë", r"PRISHTIN|PRISTIN"),
    ("Prizren", r"PRIZREN"),
    ("Rahovec", r"RAHOVEC|ORAHOVAC"),
    ("Ranillug", r"RANILLUG|RANILUG"),
    ("Shtërpcë", r"SHTERPC|STRPC"),
    ("Shtime", r"SHTIME|STIMLJ"),
    ("Skenderaj", r"SKENDERAJ|SRBICA"),
    ("Suharekë", r"SUHAREK|THERAND"),
    ("Viti", r"VITI"),
    ("Vushtrri", r"VUSHTRRI|VUCITRN"),
    ("Zubin Potok", r"ZUBIN POTOK"),
    ("Zveçan", r"ZVECAN"),
)
MUNICIPALITY_NAMES = tuple(sorted(name for name, _ in MUNICIPALITIES))

# The buyer name must start with a municipal administration, not merely mention a place.
_ADMINISTRATION = re.compile(
    r"^(?:KUVENDI KOMUNAL|KUVENDI I KOMUNES|KOMUNA|K K|SKUPSTINA OPSTIN[AE]|OPSTINA)\b"
)
_KEYS = tuple((name, re.compile(rf"\b(?:{key})")) for name, key in MUNICIPALITIES)


def _plain(value: object) -> str:
    text = unicodedata.normalize("NFKD", str(value))
    text = "".join(char for char in text if not unicodedata.combining(char)).upper()
    return " ".join(re.sub(r"[^A-Z0-9 ]", " ", text).split())


def municipality_of(buyer_name: object) -> str | None:
    """Municipality whose administration is this buyer, else ``None``."""
    if buyer_name is None or (isinstance(buyer_name, float) and np.isnan(buyer_name)):
        return None
    name = _plain(buyer_name)
    if not _ADMINISTRATION.search(name):
        return None
    for municipality, key in _KEYS:
        if key.search(name):
            return municipality
    return None


def assign_municipalities(buyer_names: pd.Series) -> pd.Series:
    """Municipality per row; missing where the buyer is not a municipal administration."""
    lookup = {name: municipality_of(name) for name in buyer_names.dropna().unique()}
    return buyer_names.map(lookup).astype(object).where(buyer_names.notna(), None)


def wilson_interval(successes, totals, z: float = 1.959963984540054):
    """95% Wilson score interval; both bounds are missing where the total is zero."""
    k = np.asarray(successes, dtype=float)
    n = np.asarray(totals, dtype=float)
    with np.errstate(divide="ignore", invalid="ignore"):
        share = k / n
        centre = (share + z * z / (2 * n)) / (1 + z * z / n)
        half = z * np.sqrt(share * (1 - share) / n + z * z / (4 * n * n)) / (1 + z * z / n)
    low = np.where(n > 0, np.clip(centre - half, 0, 1), np.nan)
    high = np.where(n > 0, np.clip(centre + half, 0, 1), np.nan)
    return low, high


def load_registered_complaints(labels_csv: Path, expected_sha256: str | None) -> pd.Series:
    """Registered-complaint indicator for covered tenders, bound to one label snapshot.

    Returns an empty series when the file is absent or is not the snapshot the
    published model was evaluated on. Tenders outside established register
    coverage and unresolved identities stay missing; they are not negatives.
    """
    if not labels_csv.is_file() or not expected_sha256:
        return pd.Series(dtype=float, name="registered_complaint")
    if file_sha256(labels_csv) != expected_sha256:
        return pd.Series(dtype=float, name="registered_complaint")
    labels = pd.read_csv(labels_csv, usecols=["ocid", "coverage_status", "label_any_review"])
    labels = labels.set_index("ocid", verify_integrity=True)
    covered = labels.coverage_status.eq("covered")
    return labels.label_any_review.where(covered).astype(float).rename("registered_complaint")


def load_population(directory: Path) -> pd.DataFrame:
    """2024 census population per municipality, or an empty frame on any mismatch.

    ``population_2024`` is the census count with the statistical office's own
    estimate for the four northern municipalities; ``includes_ask_estimate``
    marks those four.
    """
    source, table = directory / "source.json", directory / "population-census-2024.csv"
    if not source.is_file() or not table.is_file():
        return pd.DataFrame()
    recorded = json.loads(source.read_text()).get("outputs", {}).get(table.name)
    if recorded != file_sha256(table):
        return pd.DataFrame()
    frame = pd.read_csv(table).set_index("municipality", verify_integrity=True)
    if set(frame.index) != set(MUNICIPALITY_NAMES) or not frame.population_2024.gt(0).all():
        raise ValueError("The population table must cover exactly the 38 municipalities")
    return frame


def municipality_summary(
    tenders: pd.DataFrame, population: pd.Series | None = None
) -> pd.DataFrame:
    """One row per municipality, all 38 always present.

    ``tenders`` needs ``municipality``, ``estimated_value_eur``,
    ``procedure_subtype``, ``bidder_data_observed`` and ``num_bidders``.
    Optional columns: ``registered_complaint`` (1/0, missing where the register
    does not cover the tender) and ``model_selected`` (True/False, missing
    where the complaint model has no score).
    """
    rows = tenders.loc[tenders["municipality"].notna()].copy()
    open_known = rows["procedure_subtype"].eq("standard_open") & rows["bidder_data_observed"].eq(
        True
    )
    rows["_open_known"] = open_known
    rows["_open_single"] = open_known & rows["num_bidders"].eq(1)
    grouped = rows.groupby("municipality")
    out = pd.DataFrame(index=pd.Index(MUNICIPALITY_NAMES, name="municipality"))
    out["tenders"] = grouped.size()
    out["estimated_value_eur"] = grouped["estimated_value_eur"].sum(min_count=1)
    out["median_value_eur"] = grouped["estimated_value_eur"].median()
    out["open_with_bidder_data"] = grouped["_open_known"].sum()
    out["open_single_bidder"] = grouped["_open_single"].sum()
    pairs = [("open_single_bidder", "open_with_bidder_data", "open_single_bidder_share")]
    if "registered_complaint" in rows:
        out["covered_tenders"] = grouped["registered_complaint"].count()
        out["complaint_tenders"] = grouped["registered_complaint"].sum()
        pairs.append(("complaint_tenders", "covered_tenders", "complaint_share"))
    if "model_selected" in rows:
        selected = rows["model_selected"]
        out["scored_tenders"] = selected.notna().groupby(rows["municipality"]).sum()
        out["model_selected"] = selected.eq(True).groupby(rows["municipality"]).sum()
        pairs.append(("model_selected", "scored_tenders", "model_selected_share"))
    counts = [name for pair in pairs for name in pair[:2]] + ["tenders"]
    out[counts] = out[counts].fillna(0).astype(int)
    for successes, totals, share in pairs:
        out[share] = (out[successes] / out[totals]).where(out[totals] > 0)
        out[f"{share}_low"], out[f"{share}_high"] = wilson_interval(out[successes], out[totals])
    if population is not None:
        residents = population.reindex(out.index).astype(float)
        out["population"] = residents
        out["tenders_per_1000_residents"] = 1000 * out["tenders"] / residents
        out["estimated_value_per_resident_eur"] = out["estimated_value_eur"] / residents
    return out


def load_boundaries(directory: Path) -> dict[str, list[np.ndarray]]:
    """Outer rings (longitude, latitude) of each municipality, or ``{}`` on any mismatch.

    The published boundary file is read unmodified; names are mapped through
    the crosswalk in its source record. Larger rings come first so that a
    smaller area is never hidden when the shapes are drawn in order.
    """
    source = directory / "boundaries-source.json"
    if not source.is_file():
        return {}
    record = json.loads(source.read_text())
    outputs = record.get("outputs", {})
    if len(outputs) != 1:
        return {}
    ((file_name, digest),) = outputs.items()
    path = directory / file_name
    if not path.is_file() or file_sha256(path) != digest:
        return {}
    crosswalk = record["name_crosswalk"]["names"]
    shapes: dict[str, list[np.ndarray]] = {}
    for feature in json.loads(path.read_text())["features"]:
        name = crosswalk[feature["properties"]["shapeName"].removeprefix("Municipality of ")]
        geometry = feature["geometry"]
        polygons = (
            [geometry["coordinates"]] if geometry["type"] == "Polygon" else geometry["coordinates"]
        )
        shapes.setdefault(name, []).extend(
            np.asarray(polygon[0], dtype=float)[:, :2] for polygon in polygons
        )
    if set(shapes) != set(MUNICIPALITY_NAMES):
        raise ValueError("The boundary file must contain exactly the 38 municipalities")

    def extent(rings: list[np.ndarray]) -> float:
        points = np.vstack(rings)
        return float(np.ptp(points[:, 0]) * np.ptp(points[:, 1]))

    return dict(sorted(shapes.items(), key=lambda item: -extent(item[1])))
