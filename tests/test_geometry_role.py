"""Unit tests for the :g: semantic geometry role parser and HTML formatter."""

from __future__ import annotations

from photon_platform.publish.roles.geometry import (
    format_geom_display_html,
    parse_geom_role_text,
)


def test_parse_explicit_display_and_target() -> None:
    assert parse_geom_role_text("AB <0255.g1:/ A B />") == ("AB", "0255.g1:/ A B /")
    assert parse_geom_role_text("ABC <0255.g1:< A B C >>") == ("ABC", "0255.g1:< A B C >")
    assert parse_geom_role_text("A <0309.g1:< K A G )>") == ("A", "0309.g1:< K A G )")
    assert parse_geom_role_text("$A_1$ <g1:A1>") == ("A_1", "g1:A1")


def test_parse_bare_structured_targets() -> None:
    assert parse_geom_role_text("0255.g1:/ A B /") == ("AB", "0255.g1:/ A B /")
    assert parse_geom_role_text("0255.g1:< A B C >") == ("ABC", "0255.g1:< A B C >")
    assert parse_geom_role_text("/ A B /") == ("AB", "/ A B /")
    assert parse_geom_role_text("g1:A'") == ("A'", "g1:A'")


def test_parse_bare_display_tokens_preserve_primes_subscripts_and_greek() -> None:
    assert parse_geom_role_text("Δ_t") == ("Δ_t", "Δ_t")
    assert parse_geom_role_text("BAD'C'") == ("BAD'C'", "BAD'C'")
    assert parse_geom_role_text("CAD''") == ("CAD''", "CAD''")
    assert parse_geom_role_text("(h, k)") == ("(h, k)", "(h, k)")
    assert parse_geom_role_text("α") == ("α", "α")
    assert parse_geom_role_text("$A_1$") == ("A_1", "$A_1$")

    assert format_geom_display_html("Δ_t") == "Δ<sub>t</sub>"
    assert format_geom_display_html("BAD'C'") == "BAD'C'"
    assert format_geom_display_html("(h, k)") == "(h, k)"
    assert format_geom_display_html("$A_1$") == "A<sub>1</sub>"
