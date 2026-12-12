"""Tests for local book-bound People & Citation Record Hub, EPUB containment, and shelf locators."""

from __future__ import annotations

from pathlib import Path
from types import SimpleNamespace

from docutils import nodes
from docutils.utils import new_document
from photon_platform.publish.bibliography import (
    RoleOccurrence,
    process_bibliography_nodes,
    render_static_citation_formats_html,
)
from photon_platform.publish.cards import Card, CardRegistry
from photon_platform.publish.directives.card import (
    PendingBacklinks,
    PendingCitationFormats,
)
from photon_platform.publish.publish import _stage_epub_backmatter
from photon_platform.publish.roles.geometry import _resolve_apparatus_link


class _DummyBuilder:
    def __init__(self, *, name: str = "epub", current_docname: str = "01/index", found_docs: set[str] | None = None):
        self.name = name
        self.format = name
        self.current_docname = current_docname
        self.env = SimpleNamespace(
            found_docs=found_docs or set(),
            publish_cards={},
            srcdir=current_docname,
        )

    def get_relative_uri(self, from_doc: str, to_doc: str) -> str:
        prefix = "../" * from_doc.count("/")
        return f"{prefix}{to_doc}.xhtml"


def test_resolve_apparatus_link_epub_containment_and_prefix_cite() -> None:
    """EPUB links resolve locally (including cite locus prefixes) and never leak remote cards.json URLs."""
    found = {"people/euclid", "bibliography/aristotle-anal-post", "backmatter_people"}
    builder = _DummyBuilder(name="epub", current_docname="ch1/index", found_docs=found)
    remote_card = Card(
        id="gauss",
        docname="people/gauss",
        type="person",
        title="Gauss",
        url="https://geometor.github.io/gauss/",
    )

    class _FakeReg:
        def resolve_by_role(self, role_type: str, key: str) -> Card | None:
            return remote_card

    builder._photon_card_registry = _FakeReg()
    translator = SimpleNamespace(builder=builder)

    # 1. Local per-entity person resolves cleanly inside EPUB
    href_euclid, _, _ = _resolve_apparatus_link(translator, "person", "euclid")
    assert href_euclid == "../people/euclid.xhtml"

    # 2. Locus-qualified citation matches parent `bibliography/aristotle-anal-post` locally
    href_cite, _, _ = _resolve_apparatus_link(translator, "cite", "aristotle:anal-post:I.2")
    assert href_cite == "../bibliography/aristotle-anal-post.xhtml"

    # 3. Unknown person inside EPUB falls back to backmatter_people if present, or stays unlinked (no https:// leak)
    builder.env.found_docs = {"people/euclid"}
    href_gauss_epub, _, tip = _resolve_apparatus_link(translator, "person", "gauss")
    assert href_gauss_epub is None
    assert "Gauss" in tip or "gauss" in tip

    # 4. Web HTML builder keeps remote cards.json fallback when absent locally
    web_builder = _DummyBuilder(name="html", current_docname="ch1/index", found_docs={"people/euclid"})
    web_builder._photon_card_registry = _FakeReg()
    href_gauss_web, _, _ = _resolve_apparatus_link(SimpleNamespace(builder=web_builder), "person", "gauss")
    assert href_gauss_web == "https://geometor.github.io/gauss/"


def test_stage_epub_backmatter_bundles_per_entity_records(tmp_path: Path) -> None:
    """_stage_epub_backmatter copies referenced people/ and bibliography/ records with an explicit toctree."""
    docsrc = tmp_path / "docsrc"
    book_src = docsrc / "mybook"
    epub_src = tmp_path / "epub_src"
    book_src.mkdir(parents=True)
    (docsrc / "people").mkdir()
    (docsrc / "bibliography").mkdir()

    (book_src / "index.rst").write_text(":layout: book\n\nBook\n====\n\n.. toctree::\n\n   ch1\n", encoding="utf-8")
    (book_src / "ch1.rst").write_text(
        "Chapter 1\n=========\n\nSee :person:`Euclid <euclid>` and :cite:`Euclid Elements <euclid-elements>`.\n",
        encoding="utf-8",
    )
    (docsrc / "people" / "euclid.rst").write_text("Euclid\n======\n\nAlexandrian geometer.\n", encoding="utf-8")
    (docsrc / "people" / "unused.rst").write_text("Unused\n======\n\nShould not be staged.\n", encoding="utf-8")
    (docsrc / "bibliography" / "euclid-elements.rst").write_text(
        ":type: reference\n\nElements\n========\n\nThirteen books.\n", encoding="utf-8"
    )

    entries = _stage_epub_backmatter(docsrc, book_src, epub_src, "mybook")
    assert "bibliography/index" in entries
    assert "people/index" in entries
    assert (epub_src / "people" / "euclid.rst").is_file()
    assert not (epub_src / "people" / "unused.rst").exists()
    assert (epub_src / "bibliography" / "euclid-elements.rst").is_file()
    ppl_idx = (epub_src / "people" / "index.rst").read_text(encoding="utf-8")
    assert ".. toctree::" in ppl_idx
    assert "euclid" in ppl_idx


def test_auto_backlinks_static_epub_cit_and_library_locator(tmp_path: Path) -> None:
    """process_bibliography_nodes emits static citations, auto backlinks, and GEOMETOR Library locator."""
    book_root = tmp_path / "euler"
    srcdir = book_root / "docsrc"
    srcdir.mkdir(parents=True)

    docname = "people/euclid"
    app = SimpleNamespace(
        env=SimpleNamespace(
            srcdir=str(srcdir),
            found_docs={docname, "ch1/index"},
            titles={"ch1/index": nodes.title("", "Four Centers")},
            metadata={
                docname: {
                    "type": "person",
                    "site_url": "https://geometor.github.io/euclid/",
                }
            },
            publish_cards={},
            publish_apparatus_backlinks={
                ("person", "euclid"): [
                    RoleOccurrence(
                        role_type="person",
                        target="euclid",
                        slug="euclid",
                        docname="ch1/index",
                        doc_title="Four Centers",
                        section_title="Four Centers",
                        base_group="ch1",
                        occ_id="occ-person-euclid-1",
                        track_label="EN",
                        index_in_doc=1,
                    )
                ]
            },
        ),
        config=SimpleNamespace(intersphinx_mapping={}),
        builder=_DummyBuilder(name="epub", current_docname=docname, found_docs={docname, "ch1/index"}),
    )
    app.builder.env = app.env
    app.env._photon_card_registry = CardRegistry(app)

    doctree = new_document("<test>")
    doctree.append(nodes.section())
    cit_node = PendingCitationFormats()
    cit_node["address"] = ""
    cit_node["options"] = {}
    doctree[0].append(cit_node)
    app.env.publish_cards[docname] = Card(
        id="euclid",
        docname=docname,
        type="person",
        title="Euclid of Alexandria",
        site_url="https://geometor.github.io/euclid/",
        labels=["person-euclid"],
    )

    process_bibliography_nodes(app, doctree, docname)

    rendered = "".join(n.astext() for n in doctree.findall(nodes.raw))
    assert "onclick" not in rendered
    assert "citation-formats-static" in rendered
    assert "Occurrences in This Work" in rendered
    assert "../ch1/index.xhtml#occ-person-euclid-1" in rendered
    assert "geometor-library-locator" in rendered
    assert "In the GEOMETOR Library" in rendered
    assert "https://geometor.github.io/euclid/" in rendered

    # Explicit PendingBacklinks node does not double-render backlinks
    doctree2 = new_document("<test2>")
    doctree2.append(nodes.section())
    pb = PendingBacklinks()
    pb["key"] = "euclid"
    pb["kind"] = "person"
    pb["options"] = {}
    doctree2[0].append(pb)
    process_bibliography_nodes(app, doctree2, docname)
    rendered2 = "".join(n.astext() for n in doctree2.findall(nodes.raw))
    assert rendered2.count("Occurrences in This Work") == 1
    assert render_static_citation_formats_html(app.env.publish_cards[docname]).count("onclick") == 0


def test_resolve_epub_glossary_mixed_case_and_unicode_anchors() -> None:
    """_resolve_apparatus_link resolves Sphinx mixed-case/ASCII-folded glossary term IDs in EPUB."""
    from photon_platform.publish.roles.geometry import _resolve_apparatus_link

    glossary_id = "term-Centropolyeder-Endospharisches-Polyeder"
    euler_id = "term-EulerGoldberg-Spherical-Obstruction"
    env = SimpleNamespace(
        srcdir=".",
        found_docs={"plate_01/index", "backmatter_glossary"},
        publish_cards={},
        domaindata={
            "std": {
                "objects": {
                    ("term", "centropolyeder (endosphärisches polyeder)"): ("backmatter_glossary", glossary_id),
                    ("term", "euler–goldberg spherical obstruction"): ("backmatter_glossary", euler_id),
                },
                "labels": {
                    "term-custom-explicit": ("backmatter_glossary", "term-custom-explicit", "Custom"),
                },
            }
        },
    )
    translator = SimpleNamespace(
        builder=_DummyBuilder(name="epub", current_docname="plate_01/index", found_docs=env.found_docs)
    )
    translator.builder.env = env

    href1, _, _ = _resolve_apparatus_link(translator, "term", "Centropolyeder (Endosphärisches Polyeder)")
    assert href1 == f"../backmatter_glossary.xhtml#{glossary_id}"

    href2, _, _ = _resolve_apparatus_link(translator, "term", "Euler–Goldberg Spherical Obstruction")
    assert href2 == f"../backmatter_glossary.xhtml#{euler_id}"

    href3, _, _ = _resolve_apparatus_link(translator, "term", "custom-explicit")
    assert href3 == "../backmatter_glossary.xhtml#term-custom-explicit"

    # Unmatched term in EPUB degrades cleanly to glossary page (zero dangling #fragment -> no RSC-012)
    href4, _, _ = _resolve_apparatus_link(translator, "term", "nonexistent-term")
    assert href4 == "../backmatter_glossary.xhtml"


def test_epub_person_and_cite_click_to_record_with_rich_hover() -> None:
    """EPUB :person: and :cite: roles click directly to record pages across Unicode/alias/key forms with clean hover tooltips."""
    from photon_platform.publish.roles.geometry import _resolve_apparatus_link

    durer_card = Card(
        id="durer",
        docname="people/durer",
        type="person",
        title="Albrecht Dürer",
        description="Painter, theorist & geometrician of Nuremberg",
    )
    euler_card = Card(
        id="leonhard-euler",
        docname="people/leonhard-euler",
        type="person",
        title="Leonhard Euler",
        description="Swiss mathematician of Basel, St. Petersburg & Berlin",
    )
    steiner_card = Card(
        id="steiner-1833",
        docname="concordance/steiner-1833",
        type="reference",
        bib={"citation_key": "steiner_1833"},
        title="Die geometrischen Constructionen",
        description="Straightedge & single fixed circle.",
    )
    found = {"ch1/index", "people/durer", "people/leonhard-euler", "concordance/steiner-1833"}
    builder = _DummyBuilder(name="epub", current_docname="ch1/index", found_docs=found)
    builder.env.publish_cards = {
        "people/durer": durer_card,
        "people/leonhard-euler": euler_card,
        "concordance/steiner-1833": steiner_card,
    }
    builder.env.domaindata = {
        "std": {
            "objects": {},
            "labels": {
                "person-euler": ("people/leonhard-euler", "person-euler", "Leonhard Euler"),
            },
        }
    }
    translator = SimpleNamespace(builder=builder)

    href_durer, _, tip_durer = _resolve_apparatus_link(translator, "person", "Dürer")
    assert href_durer == "../people/durer.xhtml"
    assert "Albrecht Dürer" in tip_durer
    assert "Nuremberg" in tip_durer

    href_euler, _, tip_euler = _resolve_apparatus_link(translator, "person", "Euler")
    assert href_euler == "../people/leonhard-euler.xhtml"
    assert "Leonhard Euler" in tip_euler

    href_steiner, _, tip_steiner = _resolve_apparatus_link(translator, "cite", "steiner_1833")
    assert href_steiner == "../concordance/steiner-1833.xhtml"
    assert "Die geometrischen Constructionen" in tip_steiner
    assert "&amp;" not in tip_steiner


def test_stage_epub_backmatter_ascii_folding_and_concordance(tmp_path: Path) -> None:
    """_stage_epub_backmatter matches accented :person: targets and stages referenced concordance/ records."""
    docsrc = tmp_path / "docsrc"
    book_src = docsrc / "mybook"
    epub_src = tmp_path / "epub_src"
    book_src.mkdir(parents=True)
    (docsrc / "people").mkdir()
    (docsrc / "concordance").mkdir()

    (book_src / "index.rst").write_text(":layout: book\n\nBook\n====\n\n.. toctree::\n\n   ch1\n", encoding="utf-8")
    (book_src / "ch1.rst").write_text(
        "Chapter 1\n=========\n\nSee :person:`Albrecht Dürer <Dürer>` and :cite:`Steiner 1833 <steiner_1833>`.\n",
        encoding="utf-8",
    )
    (docsrc / "people" / "durer.rst").write_text("Albrecht Dürer\n==============\n\nGeometer.\n", encoding="utf-8")
    (docsrc / "concordance" / "steiner-1833.rst").write_text(
        ":type: reference\n:citation_key: steiner_1833\n\nSteiner 1833\n============\n\nCited.\n",
        encoding="utf-8",
    )
    (docsrc / "concordance" / "unused-ref.rst").write_text(
        ":type: reference\n:citation_key: unused_ref\n\nUnused\n======\n\nNot cited.\n",
        encoding="utf-8",
    )

    entries = _stage_epub_backmatter(docsrc, book_src, epub_src, "mybook")
    assert "people/index" in entries
    assert "concordance/index" in entries
    assert (epub_src / "people" / "durer.rst").is_file()
    assert (epub_src / "concordance" / "steiner-1833.rst").is_file()
    assert not (epub_src / "concordance" / "unused-ref.rst").exists()
