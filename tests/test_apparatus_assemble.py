"""Tests for source-first common-registry -> per-book -> site-rollup apparatus assembly."""

from __future__ import annotations

import json
from pathlib import Path
from types import SimpleNamespace

from photon_platform.publish.apparatus_assemble import (
    CONCORDANCE_SCHEMA_VERSION,
    assemble_repo_apparatus,
    load_repo_apparatus_registry,
    scan_book_references,
)
from photon_platform.publish.bibliography import (
    RoleOccurrence,
    _collect_entity_backlinks,
)
from photon_platform.publish.book_audit import audit_repo_books
from photon_platform.publish.roles.geometry import _resolve_apparatus_link


def _write_json(path: Path, data: dict) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(data, indent=2) + "\n", encoding="utf-8")


def _seed_multibook_repo(root: Path) -> None:
    _write_json(
        root / "resources" / "persons.json",
        {
            "euclid": {"name": "Euclid of Alexandria", "dates": "fl. c. 300 BCE", "role": "Author of Elements"},
            "durer": {"name": "Albrecht Dürer", "dates": "1471–1528", "role": "German artist & geometer"},
            "leonardo": {"name": "Leonardo da Vinci", "dates": "1452–1519", "role": "Polyhedral draughtsman"},
        },
    )
    _write_json(
        root / "resources" / "citations.json",
        {
            "euclid_elements": {
                "author": "Euclid of Alexandria",
                "work": "Elements (Stoicheia)",
                "year": -300,
                "year_label": "ca. 300 BCE",
                "locus": "Books I–VI & XIII",
                "card_ref": "euclid:heath/index",
                "why": "Foundational axioms and Book XIII regular polyhedra cited directly by the author.",
            },
            "plato_timaeus": {
                "author": "Plato",
                "work": "Timaeus",
                "year": -360,
                "year_label": "ca. 360 BCE",
                "locus": "Stephanus 53c–56c",
                "why": "Cosmic assignment of the five Platonic solids cited by the author.",
            },
        },
    )
    _write_json(
        root / "resources" / "concordance.json",
        {
            "schema_version": CONCORDANCE_SCHEMA_VERSION,
            "works": [
                {
                    "slug": "durer-1525",
                    "citation_key": "durer_1525",
                    "author": "Albrecht Dürer",
                    "title": "Underweysung der Messung",
                    "year": 1525,
                    "relation_era": "contemporary",
                    "card_ref": "durer:underweysung/index",
                    "target_loci": [
                        {
                            "repo": "durer",
                            "doc": "underweysung/buch_04/index",
                            "label": "Book IV Folding Nets",
                            "note": "Develops folding nets for regular and Archimedean solids.",
                        }
                    ],
                    "why": "Contemporaneous Nuremberg polyhedral development contrasting folding nets with skeletal perspective.",
                },
                {
                    "slug": "wildberger-2005",
                    "citation_key": "wildberger_2005",
                    "author": "Norman J. Wildberger",
                    "title": "Divine Proportions",
                    "year": 2005,
                    "relation_era": "subsequent",
                    "card_ref": "wildberger:index",
                    "why": "Reformulates classical Euclidean proportions purely in terms of rational quadrance and spread.",
                },
            ],
        },
    )

    docsrc = root / "docsrc"
    book_a = docsrc / "book_a"
    book_b = docsrc / "book_b"
    (book_a / "ch1").mkdir(parents=True)
    (book_b / "ch1").mkdir(parents=True)

    (book_a / "index.rst").write_text(
        ":layout: book\n:book_title: Book Alpha\n\nBook Alpha\n==========\n\n.. toctree::\n\n   ch1/index\n",
        encoding="utf-8",
    )
    (book_a / "summary.rst").write_text("Synopsis of Book Alpha.\n", encoding="utf-8")
    (book_a / "ch1" / "index.rst").write_text(
        ":layout: book\n:folios: 0001\n:excerpt: Alpha excerpt.\n\nChapter One\n===========\n\n"
        "Cites :person:`Euclid <euclid>`, :cite:`Elements <euclid_elements:I.47>`, and "
        ":cite:`Dürer 1525 <durer_1525>` (:person:`Dürer <Dürer>`).\n",
        encoding="utf-8",
    )
    (book_a / "ch1" / "summary.rst").write_text("Chapter one summary.\n", encoding="utf-8")

    (book_b / "index.rst").write_text(
        ":layout: book\n:book_title: Book Beta\n\nBook Beta\n=========\n\n.. toctree::\n\n   ch1/index\n",
        encoding="utf-8",
    )
    (book_b / "summary.rst").write_text("Synopsis of Book Beta.\n", encoding="utf-8")
    (book_b / "ch1" / "index.rst").write_text(
        ":layout: book\n:folios: 0001\n:excerpt: Beta excerpt.\n\nChapter One\n===========\n\n"
        "Cites :person:`Leonardo <leonardo>`, :cite:`Timaeus <plato_timaeus>`, and "
        ":cite:`Wildberger <wildberger_2005>`.\n",
        encoding="utf-8",
    )
    (book_b / "ch1" / "summary.rst").write_text("Chapter one summary.\n", encoding="utf-8")


def test_multibook_per_book_vs_rollup_and_check_idempotency(tmp_path: Path) -> None:
    """Common registry populates strictly book-scoped registers plus the site-wide union rollup."""
    _seed_multibook_repo(tmp_path)

    res = assemble_repo_apparatus(tmp_path, write=True)
    assert res["ok"] is True
    assert res["rollup_counts"] == {"people": 3, "bibliography": 2, "concordance": 2}

    docsrc = tmp_path / "docsrc"
    # Book A receives Euclid + Durer, euclid-elements in bibliography, durer-1525 in concordance (NOT Wildberger or Leonardo)
    assert (docsrc / "book_a" / "people" / "euclid.rst").is_file()
    assert (docsrc / "book_a" / "people" / "durer.rst").is_file()
    assert not (docsrc / "book_a" / "people" / "leonardo.rst").exists()
    assert (docsrc / "book_a" / "bibliography" / "euclid-elements.rst").is_file()
    assert not (docsrc / "book_a" / "bibliography" / "plato-timaeus.rst").exists()
    assert (docsrc / "book_a" / "concordance" / "durer-1525.rst").is_file()
    assert not (docsrc / "book_a" / "concordance" / "wildberger-2005.rst").exists()

    # Book B receives Leonardo, plato-timaeus in bibliography, wildberger-2005 in concordance
    assert (docsrc / "book_b" / "people" / "leonardo.rst").is_file()
    assert (docsrc / "book_b" / "bibliography" / "plato-timaeus.rst").is_file()
    assert (docsrc / "book_b" / "concordance" / "wildberger-2005.rst").is_file()
    assert not (docsrc / "book_b" / "concordance" / "durer-1525.rst").exists()

    # Book A concordance preserves contemporary classification, untruncated why, and live InterSphinx links
    durer_conc = (docsrc / "book_a" / "concordance" / "durer-1525.rst").read_text(encoding="utf-8")
    assert ":kinds: Contemporary Dialogue" in durer_conc
    assert ":card_ref: durer:underweysung/index" in durer_conc
    assert ":external+durer:doc:`Book IV Folding Nets <underweysung/buch_04/index>`" in durer_conc
    assert "…" not in durer_conc

    # Anchors are book-prefixed inside books to prevent Sphinx duplicate-label collisions with rollup pages
    assert ".. _book_a-person-euclid:" in (docsrc / "book_a" / "people" / "euclid.rst").read_text(encoding="utf-8")
    assert ".. _person-euclid:" in (docsrc / "people" / "euclid.rst").read_text(encoding="utf-8")
    assert ":doc:`Book Alpha </book_a/people/euclid>`" in (docsrc / "people" / "euclid.rst").read_text(encoding="utf-8")

    # --check mode is idempotent
    chk = assemble_repo_apparatus(tmp_path, write=False)
    assert chk["ok"] is True
    assert chk["diffs"] == []

    # Removing citation prunes stale :assembled: true file cleanly on re-assemble
    (docsrc / "book_b" / "ch1" / "index.rst").write_text(
        ":layout: book\n:folios: 0001\n:excerpt: Beta excerpt.\n\nChapter One\n===========\n\n"
        "Cites :person:`Leonardo <leonardo>` and :cite:`Timaeus <plato_timaeus>`.\n",
        encoding="utf-8",
    )
    assemble_repo_apparatus(tmp_path, write=True)
    assert not (docsrc / "book_b" / "concordance" / "wildberger-2005.rst").exists()

    # book_audit cleanly accepts per-book + rollup coexistence and flags zero accountability gaps
    audit = audit_repo_books(tmp_path)
    assert audit.duplicated_apparatus == []
    assert audit.unaccounted_persons == []
    assert audit.unaccounted_cites == []


def test_reference_accountability_detects_unregistered_person_and_cite(tmp_path: Path) -> None:
    """scan_book_references and audit_repo_books detect unbacked :person: and :cite: roles."""
    _seed_multibook_repo(tmp_path)
    ch1 = tmp_path / "docsrc" / "book_a" / "ch1" / "index.rst"
    ch1.write_text(
        ch1.read_text(encoding="utf-8") + "\nMentions :person:`Pappus <pappus>` and :cite:`Unknown <missing_ref>`.\n",
        encoding="utf-8",
    )
    reg = load_repo_apparatus_registry(tmp_path, book_slug="book_a")
    scan = scan_book_references(tmp_path / "docsrc" / "book_a", reg, book_slug="book_a")
    assert "pappus" in scan["unaccounted_persons"]
    assert "missing_ref" in scan["unaccounted_cites"]

    audit = audit_repo_books(tmp_path)
    assert any(item["key"] == "pappus" for item in audit.unaccounted_persons)
    assert any(item["key"] == "missing_ref" for item in audit.unaccounted_cites)


def test_collect_entity_backlinks_scopes_to_book_prefix() -> None:
    """Book-scoped record pages filter occurrences to their book while rollup pages show all books."""
    occ_a = RoleOccurrence(
        role_type="person",
        target="euclid",
        slug="euclid",
        docname="book_a/ch1/index",
        doc_title="Chapter 1",
        section_title="Opening",
        base_group="book_a/ch1",
        track_label="EN",
        occ_id="occ-person-euclid-1",
        index_in_doc=1,
    )
    occ_b = RoleOccurrence(
        role_type="person",
        target="euclid",
        slug="euclid",
        docname="book_b/ch1/index",
        doc_title="Chapter 1",
        section_title="Preface",
        base_group="book_b/ch1",
        track_label="EN",
        occ_id="occ-person-euclid-1",
        index_in_doc=1,
    )
    idx = {("person", "euclid"): [occ_a, occ_b]}
    env = SimpleNamespace()

    book_scoped = _collect_entity_backlinks(env, idx, "book_a/people/euclid", {"type": "person"}, None, kind="person", raw_key="euclid")
    assert [o.docname for o in book_scoped] == ["book_a/ch1/index"]

    site_rollup = _collect_entity_backlinks(env, idx, "people/euclid", {"type": "person"}, None, kind="person", raw_key="euclid")
    assert [o.docname for o in site_rollup] == ["book_a/ch1/index", "book_b/ch1/index"]


def test_root_registry_precedence_and_book_scoped_alias_resolution(tmp_path: Path) -> None:
    """Root resources registries override legacy per-book JSONs, and aliases resolve to book-scoped docs."""
    _write_json(
        tmp_path / "resources" / "persons.json",
        {
            "guidobaldo-da-montefeltro": {
                "name": "Guidobaldo da Montefeltro",
                "dates": "1472–1508",
                "aliases": ["guidobaldo"],
            },
        },
    )
    _write_json(
        tmp_path / "resources" / "citations.json",
        {
            "vitruvius:de-architectura": {
                "slug": "vitruvius-de-architectura",
                "citation_key": "vitruvius_de_architectura",
                "author": "Vitruvius",
                "year": -15,
                "title": "De Architectura",
                "aliases": ["vitruvius:de-arch"],
                "register": "bibliography",
            },
        },
    )
    # Legacy per-book files should be ignored once root registries exist
    _write_json(
        tmp_path / "resources" / "book_a" / "persons.json",
        {"legacy-person": {"name": "Legacy Person"}},
    )
    _write_json(
        tmp_path / "resources" / "book_a" / "citations.json",
        {"legacy:work": {"author": "Legacy", "year": 1900, "title": "Post-1509 Work"}},
    )
    _write_json(
        tmp_path / "resources" / "concordance.json",
        {"schema_version": CONCORDANCE_SCHEMA_VERSION, "works": [], "propositions": []},
    )
    docsrc = tmp_path / "docsrc"
    (docsrc / "book_a").mkdir(parents=True)
    (docsrc / "book_a" / "index.rst").write_text(":layout: book\n:title: Book Alpha\n\nBook Alpha\n==========\n", encoding="utf-8")
    (docsrc / "book_a" / "ch1").mkdir()
    (docsrc / "book_a" / "ch1" / "index.rst").write_text(
        ":layout: book\n:folios: 0001\n\nCh 1\n====\n\n"
        "For :person:`Duke Guidobaldo <guidobaldo>` and :cite:`De Arch. IV.1 <vitruvius:de-arch:IV.1>`.\n",
        encoding="utf-8",
    )

    reg = load_repo_apparatus_registry(tmp_path, book_slug="book_a")
    assert "legacy-person" not in reg["persons"]
    assert "legacy-work" not in reg["bibliography"]
    assert "vitruvius-de-arch" in reg["bib_lookup"]

    out = assemble_repo_apparatus(tmp_path, write=True)
    assert out["ok"] is True
    vit_rst = (docsrc / "book_a" / "bibliography" / "vitruvius-de-architectura.rst").read_text(encoding="utf-8")
    assert ".. _book_a-cite-vitruvius-de-arch:" in vit_rst

    found = {
        "book_a/ch1/index",
        "book_a/people/guidobaldo-da-montefeltro",
        "book_a/bibliography/vitruvius-de-architectura",
        "people/guidobaldo-da-montefeltro",
        "bibliography/vitruvius-de-architectura",
    }
    labels = {
        "person-guidobaldo": ("people/guidobaldo-da-montefeltro", "person-guidobaldo"),
        "book-a-person-guidobaldo": ("book_a/people/guidobaldo-da-montefeltro", "book-a-person-guidobaldo"),
        "cite-vitruvius-de-arch": ("bibliography/vitruvius-de-architectura", "cite-vitruvius-de-arch"),
        "book-a-cite-vitruvius-de-arch": ("book_a/bibliography/vitruvius-de-architectura", "book-a-cite-vitruvius-de-arch"),
    }

    class _Builder:
        name = "html"
        format = "html"
        current_docname = "book_a/ch1/index"
        env = SimpleNamespace(
            found_docs=found,
            publish_cards={},
            srcdir=str(docsrc),
            domaindata={"std": {"labels": labels, "anonlabels": {}, "objects": {}}},
        )

        def get_relative_uri(self, from_doc: str, to_doc: str) -> str:
            return "../" * from_doc.count("/") + f"{to_doc}.html"

    translator = SimpleNamespace(builder=_Builder())
    p_href, _, _ = _resolve_apparatus_link(translator, "person", "guidobaldo")
    c_href, _, _ = _resolve_apparatus_link(translator, "cite", "vitruvius:de-arch:IV.1")
    assert p_href == "../../book_a/people/guidobaldo-da-montefeltro.html"
    assert c_href == "../../book_a/bibliography/vitruvius-de-architectura.html"
