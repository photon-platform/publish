"""Tests for unified Right Margin Rail: :locus:, :margin:, .. margin::, auto-promoted loci, and marginal :just:."""

from __future__ import annotations

from pathlib import Path

from photon_platform.publish.publish import build as publish_build
from photon_platform.publish.rst_renderer import render_rst_to_html


def test_standalone_locus_margin_and_justification_roles() -> None:
    """Verify standalone Docutils rendering (used by `publish folio`) for :locus:, :margin:, .. margin::, and :just:."""
    rst = r"""\
PROPOSITION 1.
==============

:locus:`[1a1]` With centre :g:`A <0255.g1:A>` let the circle be described; :just:`[Post. 3] <I.post.3>`

.. assertion:: [Def. 15] <I.def.15>

   :g:`AC <0255.g1:/ A C />` is equal to :g:`AB <0255.g1:/ A B />`.

Some prose referencing :just:`Prop. I.1 <I.1>` mid-sentence and carrying an inline
marginal gloss\ :margin:`\* See *Table IV*, **Ch. XIV**.` plus a marked gloss :margin:`† <Fol. 115. 117.>`.

.. margin:: Tab. II, Fig. 5
   :folio: 0014

   Marginal diagram note with *italic* text.
"""
    html_out = render_rst_to_html(rst)

    # :locus: strips redundant brackets and renders clickable margin-locus
    assert 'class="margin-locus"' in html_out
    assert 'data-locus="1a1"' in html_out
    assert ">1a1</a>" in html_out

    # Bracketed :just: and .. assertion:: justification receive margin-just
    assert 'class="justification margin-just"' in html_out
    assert "[Post. 3]" in html_out
    assert "[Def. 15]" in html_out

    # Unbracketed mid-sentence :just: stays inline
    assert 'class="justification justification-inline"' in html_out
    assert "Prop. I.1" in html_out

    # Inline :margin: renders valid phrasing markup with toggle + escaped star + emphasis
    assert 'class="margin-note-wrap"' in html_out
    assert 'class="margin-toggle"' in html_out
    assert 'class="margin-toggle is-custom-mark"' in html_out
    assert ">†</button>" in html_out
    assert "* See <em>Table IV</em>, <strong>Ch. XIV</strong>." in html_out
    assert "Fol. 115. 117." in html_out

    # Block .. margin:: renders margin-block-anchor + aside.margin-note-block
    assert 'class="margin-block-anchor"' in html_out
    assert 'class="margin-note margin-note-block"' in html_out
    assert 'data-folio="0014"' in html_out
    assert '<span class="margin-note-label">Tab. II, Fig. 5</span>' in html_out


def test_sphinx_book_auto_promotion_and_margin_rail_classes(tmp_path: Path) -> None:
    """Verify full Sphinx build promotes Engelbart/Aquinas **[tag]**, Aristotle Bekker, Plato Stephanus,
    Euclid justifications, and Kepler marginalia while keeping non-book and table/prose edge cases safe.
    """
    docsrc = tmp_path / "docsrc"
    docs = tmp_path / "docs"
    docsrc.mkdir()
    docs.mkdir()

    (docsrc / "conf.py").write_text(
        """\
from photon_platform.publish.global_conf import *  # noqa: F403
setup_globals("geometor", "GEOMETOR", "margin_demo", "Margin Demo")
intersphinx_mapping = {}
""",
        encoding="utf-8",
    )

    (docsrc / "index.rst").write_text(
        """\
:layout: book
:type: book
:book_title: Margin Apparatus Demo

Margin Apparatus Demo
=====================

.. toctree::
   :hidden:

   engelbart
   aquinas
   aristotle
   aristotle_el
   plato
   euclid
   kepler
   plain
""",
        encoding="utf-8",
    )

    # 1. Engelbart-style Purple Numbers with explicit anchors
    (docsrc / "engelbart.rst").write_text(
        """\
:layout: book
:title: Engelbart Demo

Engelbart Demo
==============

.. _ahi-1a1:

**[1a1]** By augmenting human intellect we mean increasing capability.

.. _ahi-1a2:

**[1a2]** Man's population and gross product are increasing.

**[§1.3 · Long Descriptive Heading]** Should not be floated as a tiny locus tag.
""",
        encoding="utf-8",
    )

    # 2. Aquinas-style **[I q. 84 ...]** without explicit Sphinx anchors
    (docsrc / "aquinas.rst").write_text(
        """\
:layout: book
:title: Aquinas Demo

Aquinas Demo
============

**[I q. 84 a. 6 arg. 1]** We proceed thus to the sixth article.

**[I q. 84 a. 6 co.]** I answer that there was a threefold opinion.
""",
        encoding="utf-8",
    )

    # 3. Aristotle Bekker anchors (single, paired column+line, and multi-line collapse)
    (docsrc / "aristotle.rst").write_text(
        """\
:layout: book
:folio: Bekker 76a
:folios: Bekker 76a, Bekker 76b, Bekker 77a
:title: Aristotle Demo

Aristotle Demo
==============

.. _bekker-76a-anal-post-i-10:
.. _bekker-76a31:

I call the basic truths of every genus those elements.

.. _bekker-76b:
.. _bekker-76b9:
.. _bekker-76b23:
.. _bekker-76b41:

Of the basic truths used in the demonstrative sciences.

.. _bekker-77a:

That which expresses necessary self-grounded fact.
""",
        encoding="utf-8",
    )

    # 4. Aristotle Greek inline [1016b] column break
    (docsrc / "aristotle_el.rst").write_text(
        """\
:layout: book
:folio: Bekker 1016a
:folios: Bekker 1016a, Bekker 1016b
:title: Aristotle Greek Demo

Aristotle Greek Demo
====================

.. _bekker-el-1016a:

ταῦτα δὲ ὁτὲ μὲν οὕτως ἓν λέγεται [1016b] ὅλως δὲ ὧν ἡ νόησις ἀδιαίρετος.
""",
        encoding="utf-8",
    )

    # 5. Plato Stephanus anchors (single, same-page range, cross-page range)
    (docsrc / "plato.rst").write_text(
        """\
:layout: book
:folio: Rep. 509d
:title: Plato Demo

Plato Demo
==========

.. _stephanus-republic-509d:

You have to imagine two ruling powers.

.. _stephanus-republic-509e:
.. _stephanus-republic-510a:

Now take a line cut into two unequal parts.

.. _stephanus-republic-510c:
.. _stephanus-republic-510d:

Students of geometry assume the odd and the even.
""",
        encoding="utf-8",
    )

    # 6. Heath Euclid justifications (marginal bracketed vs inline prose)
    (docsrc / "euclid.rst").write_text(
        """\
:layout: book
:book: I
:title: Euclid Demo

Euclid Demo
===========

With centre A let the circle be described; :just:`[Post. 3] <I.post.3>`

.. assertion:: [Def. 15] <I.def.15>

   AC is equal to AB.

In commentary prose, :just:`Prop. I.1 <I.1>` constructs the equilateral triangle.
""",
        encoding="utf-8",
    )

    # 7. Kepler marginalia (inline :margin: + block .. margin:: + xref inside :margin:)
    (docsrc / "kepler.rst").write_text(
        r"""\
:layout: book
:title: Kepler Demo

Kepler Demo
===========

.. margin:: See above fol. 123.

For I saw with great constancy that the air was disturbed.\ :margin:`Drowsiness of Astrologers.`
Also parallel lines.\ :margin:`2. sexti. <plain-ref>`
""",
        encoding="utf-8",
    )

    # 8. Plain book page with no margin apparatus (must NOT receive has-margin-rail)
    (docsrc / "plain.rst").write_text(
        """\
:layout: book
:title: Plain Chapter

.. _plain-ref:

Plain Chapter
=============

Ordinary book prose with no canonical tags, justifications, or marginalia.
""",
        encoding="utf-8",
    )

    result = publish_build(
        repo=str(tmp_path),
        clean=True,
        jobs=1,
        quiet=True,
    )
    assert result["ok"] is True

    # Verify Engelbart
    eng_html = (docs / "engelbart.html").read_text(encoding="utf-8")
    assert "has-margin-rail" in eng_html
    assert "has-margin-notes" not in eng_html
    assert "margin_notes.js" in eng_html
    assert '<p class="has-margin-locus" id="ahi-1a1"><a class="margin-locus" href="#ahi-1a1" data-locus="1a1"' in eng_html
    assert ">1a1</a>By augmenting" in eng_html
    assert ">1a2</a>Man" in eng_html
    # Guard: long descriptive heading with middot stays bold inline
    assert "<strong>[§1.3 · Long Descriptive Heading]</strong>" in eng_html

    # Verify Aquinas synthesized anchor IDs
    aq_html = (docs / "aquinas.html").read_text(encoding="utf-8")
    assert "has-margin-rail" in aq_html
    assert 'id="locus-i-q-84-a-6-arg-1"' in aq_html
    assert 'href="#locus-i-q-84-a-6-arg-1"' in aq_html
    assert ">I q. 84 a. 6 arg. 1</a>We proceed" in aq_html
    assert ">I q. 84 a. 6 co.</a>I answer" in aq_html

    # Verify Aristotle Bekker collapsing
    ar_html = (docs / "aristotle.html").read_text(encoding="utf-8")
    assert "has-margin-rail" in ar_html
    assert 'href="#bekker-76a31" data-locus="76a31"' in ar_html
    assert ">76a31</a>" in ar_html
    assert 'href="#bekker-76b" data-locus="76b"' in ar_html
    assert ">76b</a>" in ar_html
    assert 'href="#bekker-77a" data-locus="77a"' in ar_html

    # Verify Aristotle Greek inline [1016b]
    ar_el_html = (docs / "aristotle_el.html").read_text(encoding="utf-8")
    ar_el_body = ar_el_html.split('role="main"', 1)[1]
    assert "has-margin-rail" in ar_el_html
    assert 'data-locus="1016a"' in ar_el_body
    assert 'class="margin-locus is-inline-locus"' in ar_el_body
    assert 'data-locus="1016b"' in ar_el_body
    assert "[1016b]" not in ar_el_body

    # Verify Plato Stephanus single & collapsed ranges
    pl_html = (docs / "plato.html").read_text(encoding="utf-8")
    assert "has-margin-rail" in pl_html
    assert 'href="#stephanus-republic-509d" data-locus="509d"' in pl_html
    assert 'href="#stephanus-republic-509e" data-locus="509e\u2013510a"' in pl_html
    assert 'href="#stephanus-republic-510c" data-locus="510c\u2013d"' in pl_html

    # Verify Euclid marginal vs inline justifications
    eu_html = (docs / "euclid.html").read_text(encoding="utf-8")
    assert "has-margin-rail" in eu_html
    assert 'class="justification margin-just"' in eu_html
    assert 'class="justification justification-inline"' in eu_html

    # Verify Kepler marginalia sets both has-margin-rail and has-margin-notes
    kp_html = (docs / "kepler.html").read_text(encoding="utf-8")
    assert "has-margin-rail has-margin-notes" in kp_html
    assert "See above fol. 123." in kp_html
    assert "Drowsiness of Astrologers." in kp_html
    assert 'href="plain.html#plain-ref"' in kp_html
    assert ">2. sexti.</span></a>" in kp_html

    # Verify plain page does NOT activate margin rail
    plain_html = (docs / "plain.html").read_text(encoding="utf-8")
    assert "has-margin-rail" not in plain_html
    assert "has-margin-notes" not in plain_html
