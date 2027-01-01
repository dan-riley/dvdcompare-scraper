from pathlib import Path

import pytest

from dvdcompare.parser import (
    _extract_format,
    _extract_year,
    format_runtime,
    parse_commentaries,
    parse_extras,
    parse_feature_line,
    parse_film_page,
    parse_runtime,
    parse_search_results,
)
FIXTURES = Path(__file__).parent / "fixtures"


@pytest.fixture
def oppenheimer_html():
    return (FIXTURES / "oppenheimer_4k.html").read_text(encoding="utf-8")


# ---------------------------------------------------------------------------
# parse_runtime
# ---------------------------------------------------------------------------


class TestParseRuntime:
    def test_mm_ss(self):
        assert parse_runtime("87:18") == 87 * 60 + 18

    def test_short_mm_ss(self):
        assert parse_runtime("7:17") == 7 * 60 + 17

    def test_h_mm_ss(self):
        assert parse_runtime("1:30:00") == 5400

    def test_single_digit_seconds(self):
        assert parse_runtime("2:04") == 124


class TestFormatRuntime:
    def test_under_one_hour(self):
        assert format_runtime(87 * 60 + 18) == "1:27:18"

    def test_over_one_hour(self):
        assert format_runtime(5400) == "1:30:00"

    def test_short(self):
        assert format_runtime(71) == "1:11"


# ---------------------------------------------------------------------------
# parse_feature_line
# ---------------------------------------------------------------------------


class TestParseFeatureLine:
    def test_quoted_with_year_type_runtime(self):
        line = (
            '"To End All War: Oppenheimer & the Atomic Bomb"'
            " 2023 documentary (87:18)"
        )
        f = parse_feature_line(line)
        assert f.title == "To End All War: Oppenheimer & the Atomic Bomb"
        assert f.year == 2023
        assert f.feature_type == "documentary"
        assert f.runtime_seconds == 87 * 60 + 18
        assert not f.is_play_all
        assert f.children == []

    def test_play_all_group_with_colon(self):
        line = (
            '"The Story of Our Time: The Making of Oppenheimer"'
            " 2023 documentary (Play All - 72:25):"
        )
        f = parse_feature_line(line)
        assert f.title == "The Story of Our Time: The Making of Oppenheimer"
        assert f.year == 2023
        assert f.feature_type == "documentary"
        assert f.runtime_seconds == 72 * 60 + 25
        assert f.is_play_all

    def test_technical_notes(self):
        line = (
            '"Meet the Press Q&A Panel: Oppenheimer"'
            " 2023 interviews (34:46) [1080i/60]"
        )
        f = parse_feature_line(line)
        assert f.title == "Meet the Press Q&A Panel: Oppenheimer"
        assert f.runtime_seconds == 34 * 60 + 46
        assert f.technical_notes == "1080i/60"
        assert f.year == 2023
        assert f.feature_type == "interviews"

    def test_runtime_with_trailing_annotation(self):
        f = parse_feature_line("Theatrical Trailer (2:17, SD)")
        assert f.title == "Theatrical Trailer"
        assert f.runtime_seconds == 2 * 60 + 17
        assert f.technical_notes == "SD"

    def test_annotated_runtime_keeps_year_and_type(self):
        f = parse_feature_line('"Making Of" 2006 featurette (16:04, SD)')
        assert f.title == "Making Of"
        assert f.year == 2006
        assert f.feature_type == "featurette"
        assert f.runtime_seconds == 16 * 60 + 4
        assert f.technical_notes == "SD"

    def test_annotation_joins_the_bracketed_notes(self):
        f = parse_feature_line("Interviews (34:46, SD) [1080i/60]")
        assert f.runtime_seconds == 34 * 60 + 46
        assert f.technical_notes == "1080i/60; SD"

    def test_semicolon_annotation_on_joined_parts(self):
        f = parse_feature_line("Gallery (2:43 + 18:15; SD)")
        assert f.runtime_seconds is None
        assert f.runtime_parts_seconds == [2 * 60 + 43, 18 * 60 + 15]
        assert f.technical_notes == "SD"

    def test_commentary_annotation_leaves_the_parenthesis(self):
        """Commentary and Play All wording is read by the layers handling it: the parenthesis stands."""
        f = parse_feature_line("Alternate Ending (29:45, with optional commentary by Director)")
        assert f.title == "Alternate Ending (29:45, with optional commentary by Director)"
        assert f.runtime_seconds is None

    def test_play_all_annotation_leaves_the_parenthesis(self):
        f = parse_feature_line("Episodes (154:35, with Play All option)")
        assert f.title == "Episodes (154:35, with Play All option)"
        assert f.runtime_seconds is None
        assert not f.is_play_all

    def test_unquoted_play_all(self):
        f = parse_feature_line("Trailers (Play All - 14:11):")
        assert f.title == "Trailers"
        assert f.runtime_seconds == 14 * 60 + 11
        assert f.is_play_all

    def test_simple_unquoted_with_runtime(self):
        f = parse_feature_line("Teaser (1:11)")
        assert f.title == "Teaser"
        assert f.runtime_seconds == 71

    def test_unquoted_with_number(self):
        f = parse_feature_line("Trailer 2 (2:04)")
        assert f.title == "Trailer 2"
        assert f.runtime_seconds == 124

    def test_simple_quoted_with_runtime(self):
        f = parse_feature_line('"Now I Am Become Death" (7:17)')
        assert f.title == "Now I Am Become Death"
        assert f.runtime_seconds == 7 * 60 + 17
        assert f.year is None
        assert f.feature_type is None

    def test_whitespace_normalized(self):
        f = parse_feature_line('"To End All War:  Oppenheimer" (10:00)')
        assert f.title == "To End All War: Oppenheimer"


# ---------------------------------------------------------------------------
# parse_extras
# ---------------------------------------------------------------------------


class TestParseExtras:
    def test_three_discs(self):
        html = (
            '<b>DISC ONE (Blu-ray 4K)</b><br>* The Film<br><br>'
            '<b>DISC TWO (Blu-ray)</b><br>* The Film<br><br>'
            '<b>DISC THREE (Blu-ray)</b><br>'
            '"Some Feature" (10:00)'
        )
        discs = parse_extras(html)
        assert len(discs) == 3
        assert discs[0].number == 1
        assert discs[0].format == "Blu-ray 4K"
        assert discs[0].is_film is True
        assert discs[1].number == 2
        assert discs[1].is_film is True
        assert discs[2].number == 3
        assert discs[2].is_film is False
        assert len(discs[2].features) == 1

    def test_group_with_children(self):
        html = (
            "<b>DISC ONE (Blu-ray)</b><br>"
            "Making Of (Play All - 20:00):<br>"
            '- "Part 1" (10:00)<br>'
            '- "Part 2" (10:00)<br>'
            '"Standalone Feature" (5:00)'
        )
        discs = parse_extras(html)
        disc = discs[0]
        assert len(disc.features) == 2

        group = disc.features[0]
        assert group.title == "Making Of"
        assert group.is_play_all is True
        assert group.runtime_seconds == 20 * 60
        assert len(group.children) == 2
        assert group.children[0].title == "Part 1"
        assert group.children[1].title == "Part 2"

        standalone = disc.features[1]
        assert standalone.title == "Standalone Feature"
        assert standalone.children == []

    def test_anchor_tags_stripped(self):
        html = (
            '<a name="1"><b>DISC ONE (Blu-ray 4K)</b><br>* The Film<br></a>'
            '<a href="film.php?fid=66398"><b>DISC TWO (Blu-ray)</b></a>'
            "<br>* The Film"
        )
        discs = parse_extras(html)
        assert len(discs) == 2
        assert discs[0].format == "Blu-ray 4K"
        assert discs[0].is_film is True
        assert discs[1].format == "Blu-ray"
        assert discs[1].is_film is True

    def test_quoted_title_disc_headers(self):
        """Boxset variant: DISC ONE \"Film Title\" (Format) splits into discs."""
        html = (
            '<b>DISC ONE "Back to the Future" (Blu-ray 4K)</b><br>'
            '* The Film<br>'
            'Audio Commentary by Director (1:56:00)<br>'
            '<b>DISC TWO "Back to the Future" (Blu-ray)</b><br>'
            '* The Film<br>'
            '<b>DISC THREE "Back to the Future Part II" (Blu-ray 4K)</b><br>'
            '* The Film<br>'
        )
        discs = parse_extras(html)
        assert len(discs) == 3
        assert discs[0].number == 1
        assert discs[0].format == "Blu-ray 4K"
        assert discs[0].title == "Back to the Future"
        assert discs[0].is_film is True
        assert len(discs[0].features) == 1
        assert discs[0].features[0].title == "Audio Commentary by Director"
        assert discs[1].number == 2
        assert discs[1].format == "Blu-ray"
        assert discs[1].title == "Back to the Future"
        assert discs[2].number == 3
        assert discs[2].title == "Back to the Future Part II"

    def test_outer_disc_header_replaced_by_quoted_variant(self):
        """An empty placeholder ``DISC ONE`` is replaced by the inline quoted variant."""
        html = (
            '<b>DISC ONE</b><br>'
            '<b>DISC ONE "Back to the Future" (Blu-ray 4K)</b><br>'
            '* The Film<br>'
        )
        discs = parse_extras(html)
        assert len(discs) == 1
        assert discs[0].number == 1
        assert discs[0].format == "Blu-ray 4K"
        assert discs[0].title == "Back to the Future"
        assert discs[0].is_film is True

    def test_asterisk_variant_with_suffix(self):
        """Asterisk film markers with variant titles set is_film and keep the feature."""
        html = (
            '<b>DISC ONE (Blu-ray 4K)</b><br>'
            '*The Film - Theatrical Cut (2:15:07)<br>'
            '<b>DISC TWO (Blu-ray)</b><br>'
            '* The Film - US TV Cut (1080p/English DTS 5.1)<br>'
        )
        discs = parse_extras(html)
        assert discs[0].is_film is True
        assert len(discs[0].features) == 1
        assert discs[0].features[0].title == "The Film - Theatrical Cut"
        assert discs[0].features[0].runtime_seconds == 2 * 3600 + 15 * 60 + 7
        assert discs[1].is_film is True
        assert len(discs[1].features) == 1
        assert discs[1].features[0].title == 'The Film - US TV Cut (1080p/English DTS 5.1)'

    def test_multi_dash_depth_nesting(self):
        """Dash-run lengths are depths: a piece nests under the nearest shallower one."""
        html = (
            '<b>DISC ONE (Blu-ray)</b><br>'
            'Production Diaries (480i):<br>'
            '-- Production Diaries by Date<br>'
            '--- Play All (3:50:18)<br>'
            '--- Day 1: Welcome (0:33)<br>'
            '--- Day 2: The Set (1:05)<br>'
        )
        discs = parse_extras(html)
        disc = discs[0]
        group = disc.features[0]
        assert group.title == "Production Diaries (480i)"
        # "-- " (depth 2) is the only direct child of the depth-0 heading...
        assert len(group.children) == 1
        by_date = group.children[0]
        assert by_date.title == "Production Diaries by Date"
        # ...and the "--- " (depth 3) pieces nest under it, not under the heading.
        assert [c.title for c in by_date.children] == ["Play All", "Day 1: Welcome", "Day 2: The Set"]
        assert by_date.children[0].runtime_seconds == 3 * 3600 + 50 * 60 + 18
        assert by_date.children[1].runtime_seconds == 33
        assert by_date.children[2].runtime_seconds == 65
        # No leading dashes in any title
        for feature in [group, by_date, *by_date.children]:
            assert not feature.title.startswith("-")

    def test_plain_heading_without_colon_nests(self):
        """Headings of any shape (no colon, quoted) parent the dash pieces below them."""
        html = (
            '<b>DISC ONE (Blu-ray)</b><br>'
            'Trailers<br>'
            '- Teaser Trailer (1:38)<br>'
            '"The Romulan Empire" Featurettes<br>'
            '- Building the Romulan Empire (4:12)<br>'
            '- Phoenix (2:05)<br>'
        )
        discs = parse_extras(html)
        features = discs[0].features
        assert [f.title for f in features] == ["Trailers", "The Romulan Empire"]
        assert [c.title for c in features[0].children] == ["Teaser Trailer"]
        assert [c.title for c in features[1].children] == ["Building the Romulan Empire", "Phoenix"]
        assert features[0].children[0].runtime_seconds == 98

    def test_section_depth_two_under_depth_one(self):
        """Depth-1 sections (Storyboards/Galleries) each collect their own depth-2 pieces."""
        html = (
            '<b>DISC ONE (Blu-ray)</b><br>'
            'Archives<br>'
            '- Storyboards<br>'
            '- - Scorpion Escape<br>'
            '- Galleries<br>'
            '- - Production<br>'
            '- Easter Eggs<br>'
            '- - Bryan Singer (3:00)<br>'
        )
        discs = parse_extras(html)
        archives = discs[0].features[0]
        assert archives.title == "Archives"
        assert [c.title for c in archives.children] == ["Storyboards", "Galleries", "Easter Eggs"]
        assert [c.title for c in archives.children[0].children] == ["Scorpion Escape"]
        assert [c.title for c in archives.children[1].children] == ["Production"]
        assert archives.children[2].children[0].runtime_seconds == 180

    def test_depth_jump_nests_under_nearest_shallower(self):
        """Pages jump depths (1 -> 4 -> 8); a piece parents under the nearest shallower one."""
        html = (
            '<b>DISC ONE (Blu-ray)</b><br>'
            'Featurettes:<br>'
            '- Making Of<br>'
            '---- Behind the Scenes<br>'
            '-------- Deleted Shot (0:45)<br>'
        )
        discs = parse_extras(html)
        featurettes = discs[0].features[0]
        making_of = featurettes.children[0]
        assert making_of.title == "Making Of"
        behind = making_of.children[0]
        assert behind.title == "Behind the Scenes"
        assert behind.children[0].title == "Deleted Shot"
        assert behind.children[0].runtime_seconds == 45

    def test_bare_dash_run_skipped_and_tight_dash_kept(self):
        """A dash run with no content is skipped; a dash glued to text is not nesting."""
        html = (
            '<b>DISC ONE (Blu-ray)</b><br>'
            'Group:<br>'
            '--<br>'
            '- Child (2:00)<br>'
            '-9 Yard Sale (0:30)<br>'
        )
        discs = parse_extras(html)
        features = discs[0].features
        assert [f.title for f in features] == ["Group", "-9 Yard Sale"]
        assert features[1].runtime_seconds == 30
        assert [c.title for c in features[0].children] == ["Child"]
        assert features[0].children[0].runtime_seconds == 120

    def test_disc_range_placeholders_expand(self):
        """``DISCS ONE - FOUR: Season 1`` expands to four placeholder discs
        that share the pointer_fid extracted from the anchor tag."""
        html = (
            '<a href="film.php?fid=66231">'
            '<b>DISCS ONE - FOUR: Season 1</b></a><br>'
            '<a href="film.php?fid=66232">'
            '<b>DISCS FIVE - EIGHT: Season 2</b></a><br>'
            '<b>DISC NINE (Blu-ray)</b><br>'
            '* The Film<br>'
        )
        discs = parse_extras(html)
        # 4 + 4 + 1 = 9
        assert len(discs) == 9
        assert [d.number for d in discs] == [1, 2, 3, 4, 5, 6, 7, 8, 9]
        for d in discs[:4]:
            assert d.pointer_fid == 66231
            assert d.title == "Season 1"
            assert d.features == []
        for d in discs[4:8]:
            assert d.pointer_fid == 66232
            assert d.title == "Season 2"
        assert discs[8].pointer_fid is None
        assert discs[8].is_film is True

    def test_disc_range_with_hyphenated_words(self):
        """``DISCS TWENTY-EIGHT - THIRTY: Season 8`` handles compound words."""
        html = (
            '<a href="/comparisons/film.php?fid=66238">'
            '<b>DISCS TWENTY-EIGHT - THIRTY: Season 8</b></a><br>'
        )
        discs = parse_extras(html)
        assert [d.number for d in discs] == [28, 29, 30]
        for d in discs:
            assert d.pointer_fid == 66238
            assert d.title == "Season 8"

    def test_disc_thirty_one_header_recognized(self):
        """``DISC THIRTY-ONE`` (hyphenated compound past TEN) starts a disc."""
        html = (
            '<b>DISC THIRTY-ONE</b><br>'
            '* The Film (88:10)<br>'
            'Psych 2: Lassie Come Home (88:30)<br>'
        )
        discs = parse_extras(html)
        assert len(discs) == 1
        assert discs[0].number == 31
        assert discs[0].is_film is True
        assert len(discs[0].features) >= 2

    def test_feature_captures_link_target_fid(self):
        """When a bonus feature title is wrapped in ``<a href="film.php?fid=…">``,
        the resulting ``Feature`` carries the target fid/url.

        This is dvdcompare's convention for a bonus feature whose "real
        home" is a different film page — e.g. disc-31 of a Complete Series
        set lists three standalone TV-movie sequels, each linked to its
        own dvdcompare entry.
        """
        html = (
            '<b>DISC THIRTY-ONE</b><br>'
            '* <a href="film.php?fid=66239">Psych: The Movie</a> (88:10)<br>'
            '* <a href="film.php?fid=66240">Psych 2: Lassie Come Home</a> (88:30)<br>'
            '* <a href="film.php?fid=66241">Psych 3: This Is Gus</a> (96:22)<br>'
        )
        discs = parse_extras(html)
        assert len(discs) == 1
        disc = discs[0]
        assert disc.number == 31
        assert len(disc.features) == 3
        assert disc.features[0].title == "Psych: The Movie"
        assert disc.features[0].pointer_fid == 66239
        assert disc.features[0].pointer_url is not None
        assert "fid=66239" in disc.features[0].pointer_url
        assert disc.features[0].runtime_seconds == 88 * 60 + 10
        assert disc.features[1].pointer_fid == 66240
        assert disc.features[2].pointer_fid == 66241

    def test_feature_without_link_has_no_pointer(self):
        """Feature lines without an anchor keep ``pointer_fid=None``."""
        html = (
            '<b>DISC ONE (Blu-ray)</b><br>'
            '* The Film (120:00)<br>'
            'Making Of (30:00)<br>'
        )
        discs = parse_extras(html)
        disc = discs[0]
        for feat in disc.features:
            assert feat.pointer_fid is None
            assert feat.pointer_url is None

    def test_range_placeholder_replaced_by_full_disc_header(self):
        """When a later ``DISC N`` header shows up for a slot that was
        previously seeded by a range placeholder, the placeholder is
        replaced (no duplicate disc number)."""
        html = (
            '<a href="film.php?fid=999">'
            '<b>DISCS ONE - TWO: Season 1</b></a><br>'
            '<b>DISC ONE (Blu-ray)</b><br>'
            '* The Film<br>'
        )
        discs = parse_extras(html)
        # Placeholder 1 replaced by rich header; placeholder 2 remains.
        numbers = [d.number for d in discs]
        assert 1 in numbers
        assert 2 in numbers
        # The disc numbered 1 now has features from the rich header.
        disc_1 = next(d for d in discs if d.number == 1)
        assert disc_1.format == "Blu-ray"
        assert disc_1.is_film is True
        assert disc_1.pointer_fid is None


class TestDiscNumber:
    """The ``_disc_number`` helper must accept hyphenated compounds."""

    def test_single_words(self):
        from dvdcompare.parser import _disc_number

        assert _disc_number("ONE") == 1
        assert _disc_number("TEN") == 10
        assert _disc_number("TWENTY") == 20
        assert _disc_number("THIRTY") == 30

    def test_hyphenated(self):
        from dvdcompare.parser import _disc_number

        assert _disc_number("TWENTY-ONE") == 21
        assert _disc_number("TWENTY-EIGHT") == 28
        assert _disc_number("THIRTY-ONE") == 31

    def test_digits(self):
        from dvdcompare.parser import _disc_number

        assert _disc_number("31") == 31

    def test_unknown_returns_zero(self):
        from dvdcompare.parser import _disc_number

        assert _disc_number("BANANA") == 0
        assert _disc_number("TWENTY-BANANA") == 0


# ---------------------------------------------------------------------------
# parse_film_page  (full integration with fixture)
# ---------------------------------------------------------------------------


class TestParseFilmPage:
    def test_title(self, oppenheimer_html):
        film = parse_film_page(oppenheimer_html)
        assert film.title == "Oppenheimer"

    def test_year(self, oppenheimer_html):
        film = parse_film_page(oppenheimer_html)
        assert film.year == 2023

    def test_format(self, oppenheimer_html):
        film = parse_film_page(oppenheimer_html)
        assert film.format == "Blu-ray 4K"

    def test_director(self, oppenheimer_html):
        film = parse_film_page(oppenheimer_html)
        assert film.director == "Christopher Nolan"

    def test_imdb_id(self, oppenheimer_html):
        film = parse_film_page(oppenheimer_html)
        assert film.imdb_id == "tt15398776"

    def test_imdb_url(self, oppenheimer_html):
        film = parse_film_page(oppenheimer_html)
        assert "imdb.com/title/tt15398776" in film.imdb_url

    def test_film_id(self, oppenheimer_html):
        film = parse_film_page(oppenheimer_html)
        assert film.film_id == 66397

    def test_release_count(self, oppenheimer_html):
        film = parse_film_page(oppenheimer_html)
        assert len(film.releases) == 2

    def test_america_release_name(self, oppenheimer_html):
        film = parse_film_page(oppenheimer_html)
        r = film.releases[0]
        assert "America" in r.name
        assert "Universal Pictures" in r.name

    def test_america_release_year(self, oppenheimer_html):
        film = parse_film_page(oppenheimer_html)
        assert film.releases[0].year == 2023

    def test_japan_release_year(self, oppenheimer_html):
        film = parse_film_page(oppenheimer_html)
        assert film.releases[1].year == 2024

    def test_three_discs(self, oppenheimer_html):
        film = parse_film_page(oppenheimer_html)
        discs = film.releases[0].discs
        assert len(discs) == 3

    def test_disc_one_is_film(self, oppenheimer_html):
        film = parse_film_page(oppenheimer_html)
        d = film.releases[0].discs[0]
        assert d.number == 1
        assert d.format == "Blu-ray 4K"
        assert d.is_film is True
        assert len(d.features) == 0

    def test_disc_two_is_film(self, oppenheimer_html):
        film = parse_film_page(oppenheimer_html)
        d = film.releases[0].discs[1]
        assert d.number == 2
        assert d.format == "Blu-ray"
        assert d.is_film is True

    def test_disc_three_has_five_features(self, oppenheimer_html):
        film = parse_film_page(oppenheimer_html)
        d = film.releases[0].discs[2]
        assert d.number == 3
        assert d.format == "Blu-ray"
        assert d.is_film is False
        assert len(d.features) == 5

    def test_to_end_all_war(self, oppenheimer_html):
        film = parse_film_page(oppenheimer_html)
        f = film.releases[0].discs[2].features[0]
        assert "To End All War" in f.title
        assert "Oppenheimer" in f.title
        assert f.runtime_seconds == 87 * 60 + 18
        assert f.year == 2023
        assert f.feature_type == "documentary"
        assert f.children == []

    def test_making_of_group(self, oppenheimer_html):
        film = parse_film_page(oppenheimer_html)
        f = film.releases[0].discs[2].features[1]
        assert "Story of Our Time" in f.title
        assert f.is_play_all is True
        assert f.runtime_seconds == 72 * 60 + 25
        assert len(f.children) == 7

    def test_making_of_children_titles(self, oppenheimer_html):
        film = parse_film_page(oppenheimer_html)
        children = film.releases[0].discs[2].features[1].children
        expected = [
            "Now I Am Become Death",
            "The Luminaries",
            "The Manhattan Project",
            "The Devil of the Details",
            "Walking a Mile",
            "Can You Hear the Music?",
            "We Can Perform This Miracle",
        ]
        assert [c.title for c in children] == expected

    def test_making_of_first_child_runtime(self, oppenheimer_html):
        film = parse_film_page(oppenheimer_html)
        child = film.releases[0].discs[2].features[1].children[0]
        assert child.runtime_seconds == 7 * 60 + 17

    def test_meet_the_press(self, oppenheimer_html):
        film = parse_film_page(oppenheimer_html)
        f = film.releases[0].discs[2].features[2]
        assert "Meet the Press" in f.title
        assert f.runtime_seconds == 34 * 60 + 46
        assert f.technical_notes == "1080i/60"
        assert f.feature_type == "interviews"

    def test_innovations(self, oppenheimer_html):
        film = parse_film_page(oppenheimer_html)
        f = film.releases[0].discs[2].features[3]
        assert "Innovations in Film" in f.title
        assert f.runtime_seconds == 8 * 60 + 21
        assert f.feature_type == "featurette"

    def test_trailers_group(self, oppenheimer_html):
        film = parse_film_page(oppenheimer_html)
        f = film.releases[0].discs[2].features[4]
        assert f.title == "Trailers"
        assert f.is_play_all is True
        assert f.runtime_seconds == 14 * 60 + 11
        assert len(f.children) == 5

    def test_trailer_children(self, oppenheimer_html):
        film = parse_film_page(oppenheimer_html)
        children = film.releases[0].discs[2].features[4].children
        assert children[0].title == "Teaser"
        assert children[0].runtime_seconds == 71
        assert children[1].title == "Trailer 2"
        assert children[4].title == "Opening Look"
        assert children[4].runtime_seconds == 5 * 60 + 7

    def test_japan_different_trailer_runtime(self, oppenheimer_html):
        film = parse_film_page(oppenheimer_html)
        japan = film.releases[1]
        assert "Japan" in japan.name
        trailers = japan.discs[2].features[4]
        assert trailers.runtime_seconds == 14 * 60 + 12
        # Japan has Opening Look at 5:09 vs 5:07
        assert trailers.children[4].runtime_seconds == 5 * 60 + 9


# ---------------------------------------------------------------------------
# parse_film_page  -- release header: studio + edition separation
# ---------------------------------------------------------------------------


def _film_page_with_header(h3_inner):
    """Minimal film page with one release carrying the given ``<h3>`` content."""
    return f"""<html><body>
<h2>Example Film (2009) (Blu-ray)</h2>
<table border="0" align="center">
<tr><td>
<ul class="dvd">
<h3>{h3_inner}</h3>
</ul>
</td></tr>
</table>
</body></html>"""


class TestParseFilmPageReleaseHeader:
    """The ``<h3>`` carries studio text, an optional year span, and an optional
    ``<i>`` edition; the edition must never land flush against the studio."""

    def test_edition_separated_from_studio(self):
        film = parse_film_page(_film_page_with_header(
            '<a name="1">Example Blu-ray - Example Pictures '
            '<span class="disc-release-year">[2009 Release]</span><br>'
            "<i>Deluxe Edition</i></a>"
        ))
        release = film.releases[0]
        assert release.name == "Example Blu-ray - Example Pictures - Deluxe Edition"
        assert release.year == 2009

    def test_edition_without_year_span(self):
        film = parse_film_page(_film_page_with_header(
            '<a name="1">Example Blu-ray - Example Pictures<br>'
            "<i>Recut & Extended</i></a>"
        ))
        release = film.releases[0]
        assert release.name == "Example Blu-ray - Example Pictures - Recut & Extended"
        assert release.year is None

    def test_review_link_text_excluded(self):
        film = parse_film_page(_film_page_with_header(
            '<a name="1">Example Blu-ray - Example Pictures '
            '<span class="disc-release-year">[2009 Release]</span><br>'
            "<i>Deluxe Edition</i>"
            '<a href="../review.php?rid=1" rel="external">'
            '<img alt="Rewind Review" src="../images/other/review.gif"/></a></a>'
        ))
        assert film.releases[0].name == "Example Blu-ray - Example Pictures - Deluxe Edition"

    def test_uppercase_seam_split_by_dom(self):
        # The studio ends in capitals: no case boundary for a text heuristic to
        # find in "ABCPlatinum"; the DOM edge is what splits it.
        film = parse_film_page(_film_page_with_header(
            '<a name="1">Example Blu-ray - ABC '
            '<span class="disc-release-year">[2009 Release]</span><br>'
            "<i>Platinum Edition</i></a>"
        ))
        assert film.releases[0].name == "Example Blu-ray - ABC - Platinum Edition"

    def test_edition_keeps_internal_punctuation(self):
        film = parse_film_page(_film_page_with_header(
            '<a name="1">Example Blu-ray - Example Pictures '
            '<span class="disc-release-year">[2009 Release]</span><br>'
            "<i>Special Edition - Remastered & Extended</i></a>"
        ))
        assert film.releases[0].name == (
            "Example Blu-ray - Example Pictures - Special Edition - Remastered & Extended"
        )

    def test_no_edition_name_unchanged(self):
        film = parse_film_page(_film_page_with_header(
            '<a name="1">Example Blu-ray - Example Pictures '
            '<span class="disc-release-year">[2009 Release]</span></a>'
        ))
        assert film.releases[0].name == "Example Blu-ray - Example Pictures"

    def test_no_year_span_no_edition_name_unchanged(self):
        film = parse_film_page(_film_page_with_header(
            '<a name="1">Example Blu-ray - Example Pictures</a>'
        ))
        assert film.releases[0].name == "Example Blu-ray - Example Pictures"
        assert film.releases[0].year is None


# ---------------------------------------------------------------------------
# parse_runtime  -- "NNN mins" format
# ---------------------------------------------------------------------------


class TestParseRuntimeMins:
    def test_mins_format(self):
        assert parse_runtime("181 mins") == 181 * 60

    def test_min_singular(self):
        assert parse_runtime("60 min") == 3600

    def test_mins_with_extra_space(self):
        assert parse_runtime("  120 mins  ") == 7200


# ---------------------------------------------------------------------------
# parse_feature_line  -- "with Play All option" pattern
# ---------------------------------------------------------------------------


class TestParseFeatureLinePlayAllOption:
    def test_with_play_all_option_mmss(self):
        f = parse_feature_line("Episodes (with Play All option - 154:35)")
        assert f.title == "Episodes"
        assert f.is_play_all is True
        assert f.runtime_seconds == 154 * 60 + 35

    def test_with_play_all_option_mins(self):
        f = parse_feature_line("Episodes (with Play All option - 181 mins)")
        assert f.title == "Episodes"
        assert f.is_play_all is True
        assert f.runtime_seconds == 181 * 60

    def test_child_with_mins_runtime(self):
        f = parse_feature_line('"Coasts" (61 mins)')
        assert f.title == "Coasts"
        assert f.runtime_seconds == 61 * 60

    def test_behind_the_scenes_montage(self):
        f = parse_feature_line(
            '"Making of Planet Earth III" behind-the-scenes montage (54:15)'
        )
        assert f.title == "Making of Planet Earth III"
        assert f.feature_type == "behind-the-scenes montage"
        assert f.runtime_seconds == 54 * 60 + 15

    def test_split_parenthesis_wording_and_runtime(self):
        """The wording and the runtime live in separate parentheses; both leave the title."""
        f = parse_feature_line("Deleted Scenes (with Play All function) (4:17)")
        assert f.title == "Deleted Scenes"
        assert f.is_play_all is True
        assert f.runtime_seconds == 4 * 60 + 17

    def test_wording_only_function_capitalized(self):
        f = parse_feature_line("TV Spots (with Play All Function)")
        assert f.title == "TV Spots"
        assert f.is_play_all is True
        assert f.runtime_seconds is None

    def test_bare_play_all_parenthesis(self):
        f = parse_feature_line("Trailers (Play All)")
        assert f.title == "Trailers"
        assert f.is_play_all is True

    def test_quoted_heading_wording_only(self):
        f = parse_feature_line('"Access: Inception, Fabrication, Longevity" (with Play All option)')
        assert f.title == "Access: Inception, Fabrication, Longevity"
        assert f.is_play_all is True

    def test_quoted_play_all_with_semicolon_runtime(self):
        f = parse_feature_line('"Interviews" (with "Play All" option; 27:13)')
        assert f.title == "Interviews"
        assert f.is_play_all is True
        assert f.runtime_seconds == 27 * 60 + 13

    def test_quoted_lowercase_play_all_with_dash_runtime(self):
        f = parse_feature_line("\"Documentary\" (with 'Play all' option - 214:06)")
        assert f.title == "Documentary"
        assert f.is_play_all is True
        assert f.runtime_seconds == 214 * 60 + 6

    def test_commentary_wording_is_kept(self):
        """Only Play-All wording is stripped; commentary wording names audio content and stays."""
        f = parse_feature_line("Alternate Ending (with optional commentary by Director) (29:45)")
        assert f.title == "Alternate Ending (with optional commentary by Director)"
        assert f.is_play_all is False
        assert f.runtime_seconds == 29 * 60 + 45

    def test_play_all_heading_with_children_in_extras(self):
        """The Star Trek V shape: a clean heading, flagged play-all, children nested under it."""
        html = (
            "<b>DISC ONE (Blu-ray)</b><br>"
            "TV Spots (with Play All function) (3:14)<br>"
            "- Vacation Is Over (0:32)<br>"
            "- Renegade (0:32)<br>"
        )
        discs = parse_extras(html)
        heading = discs[0].features[0]
        assert heading.title == "TV Spots"
        assert heading.is_play_all is True
        assert heading.runtime_seconds == 3 * 60 + 14
        assert [c.title for c in heading.children] == ["Vacation Is Over", "Renegade"]


# ---------------------------------------------------------------------------
# parse_film_page  -- Planet Earth III fixture
# ---------------------------------------------------------------------------


@pytest.fixture
def planet_earth_html():
    return (FIXTURES / "planet_earth_iii_4k.html").read_text(encoding="utf-8")


class TestParseFilmPagePlanetEarth:
    def test_title(self, planet_earth_html):
        film = parse_film_page(planet_earth_html)
        assert film.title == "Planet Earth III (TV)"

    def test_year(self, planet_earth_html):
        film = parse_film_page(planet_earth_html)
        assert film.year == 2023

    def test_format(self, planet_earth_html):
        film = parse_film_page(planet_earth_html)
        assert film.format == "Blu-ray 4K"

    def test_director(self, planet_earth_html):
        film = parse_film_page(planet_earth_html)
        assert "Nick Easton" in film.director
        assert "Steve Greenwood" in film.director

    def test_imdb_id(self, planet_earth_html):
        film = parse_film_page(planet_earth_html)
        assert film.imdb_id == "tt9805674"

    def test_film_id(self, planet_earth_html):
        film = parse_film_page(planet_earth_html)
        assert film.film_id == 67210

    def test_release_count(self, planet_earth_html):
        film = parse_film_page(planet_earth_html)
        assert len(film.releases) == 2

    def test_america_release(self, planet_earth_html):
        film = parse_film_page(planet_earth_html)
        r = film.releases[0]
        assert "America" in r.name
        assert r.year == 2024

    def test_uk_release(self, planet_earth_html):
        film = parse_film_page(planet_earth_html)
        r = film.releases[1]
        assert "United Kingdom" in r.name
        assert r.year == 2024

    def test_america_six_discs(self, planet_earth_html):
        film = parse_film_page(planet_earth_html)
        discs = film.releases[0].discs
        assert len(discs) == 6

    def test_disc_one_4k_episodes(self, planet_earth_html):
        film = parse_film_page(planet_earth_html)
        d = film.releases[0].discs[0]
        assert d.number == 1
        assert d.format == "Blu-ray 4K"
        assert d.is_film is False
        assert len(d.features) == 1
        ep = d.features[0]
        assert ep.title == "Episodes"
        assert ep.is_play_all is True
        assert ep.runtime_seconds == 154 * 60 + 35
        assert len(ep.children) == 3

    def test_disc_one_episode_titles(self, planet_earth_html):
        film = parse_film_page(planet_earth_html)
        children = film.releases[0].discs[0].features[0].children
        assert children[0].title == "Coasts"
        assert children[0].runtime_seconds == 52 * 60 + 21
        assert children[1].title == "Ocean"
        assert children[1].runtime_seconds == 52 * 60 + 30
        assert children[2].title == "Deserts & Grasslands"
        assert children[2].runtime_seconds == 49 * 60 + 43

    def test_disc_two_episodes(self, planet_earth_html):
        film = parse_film_page(planet_earth_html)
        d = film.releases[0].discs[1]
        assert d.number == 2
        assert d.format == "Blu-ray 4K"
        ep = d.features[0]
        assert ep.runtime_seconds == 154 * 60 + 19
        assert len(ep.children) == 3
        assert ep.children[0].title == "Freshwater"
        assert ep.children[1].title == "Forests"
        assert ep.children[2].title == "Extremes"

    def test_disc_three_episodes_plus_making_of(self, planet_earth_html):
        film = parse_film_page(planet_earth_html)
        d = film.releases[0].discs[2]
        assert d.number == 3
        assert d.format == "Blu-ray 4K"
        assert len(d.features) == 2

        ep = d.features[0]
        assert ep.title == "Episodes"
        assert ep.runtime_seconds == 105 * 60 + 46
        assert len(ep.children) == 2
        assert ep.children[0].title == "Human"
        assert ep.children[1].title == "Heroes"

        making = d.features[1]
        assert making.title == "Making of Planet Earth III"
        assert making.feature_type == "behind-the-scenes montage"
        assert making.runtime_seconds == 54 * 60 + 15


# ---------------------------------------------------------------------------
# _extract_year / _extract_format
# ---------------------------------------------------------------------------


class TestExtractYear:
    def test_trailing_year(self):
        assert _extract_year("King Kong                         (2005)") == 2005

    def test_format_and_year(self):
        assert _extract_year("King Kong (Blu-ray 4K)                           (2005)") == 2005

    def test_no_year(self):
        assert _extract_year("King Kong") is None

    def test_year_in_middle_ignored(self):
        # Year must be at the end
        assert _extract_year("King Kong (2005) extras") is None


class TestExtractFormat:
    def test_bluray_4k(self):
        assert _extract_format("King Kong (Blu-ray 4K)                           (2005)") == "Blu-ray 4K"

    def test_bluray(self):
        assert _extract_format("King Kong (Blu-ray)                              (2005)") == "Blu-ray"

    def test_dvd(self):
        assert _extract_format("King Kong (DVD)                                  (2005)") == "DVD"

    def test_hd_dvd(self):
        assert _extract_format("King Kong (HD DVD)                               (2005)") == "HD DVD"

    def test_no_format(self):
        assert _extract_format("King Kong                         (2005)") is None

    def test_non_format_parens_ignored(self):
        # "(TV)" is not a known format
        assert _extract_format("King of Christmas (The) AKA Julekongen (TV)  (2012)") is None


class TestParseFilmPagePlanetEarthDiscs:
    """Remaining Planet Earth disc tests (continuation)."""

    def test_disc_four_bluray_mins(self, planet_earth_html):
        film = parse_film_page(planet_earth_html)
        d = film.releases[0].discs[3]
        assert d.number == 4
        assert d.format == "Blu-ray"
        ep = d.features[0]
        assert ep.is_play_all is True
        assert ep.runtime_seconds == 181 * 60
        assert len(ep.children) == 3
        assert ep.children[0].title == "Coasts"
        assert ep.children[0].runtime_seconds == 61 * 60
        assert ep.children[1].runtime_seconds == 60 * 60
        assert ep.children[2].runtime_seconds == 60 * 60

    def test_disc_five_bluray(self, planet_earth_html):
        film = parse_film_page(planet_earth_html)
        d = film.releases[0].discs[4]
        assert d.number == 5
        assert d.format == "Blu-ray"
        ep = d.features[0]
        assert ep.runtime_seconds == 179 * 60
        assert len(ep.children) == 3

    def test_disc_six_bluray(self, planet_earth_html):
        film = parse_film_page(planet_earth_html)
        d = film.releases[0].discs[5]
        assert d.number == 6
        assert d.format == "Blu-ray"
        ep = d.features[0]
        assert ep.runtime_seconds == 120 * 60
        assert len(ep.children) == 2

    def test_uk_disc_four_different_runtimes(self, planet_earth_html):
        film = parse_film_page(planet_earth_html)
        uk = film.releases[1]
        d = uk.discs[3]
        assert d.number == 4
        ep = d.features[0]
        assert ep.runtime_seconds == 173 * 60 + 54
        assert ep.children[0].title == "Coasts"
        assert ep.children[0].runtime_seconds == 58 * 60 + 25

    def test_uk_disc_six(self, planet_earth_html):
        film = parse_film_page(planet_earth_html)
        uk = film.releases[1]
        d = uk.discs[5]
        ep = d.features[0]
        assert ep.runtime_seconds == 115 * 60 + 1
        assert ep.children[1].title == "Heroes"
        assert ep.children[1].runtime_seconds == 57 * 60 + 49


# ---------------------------------------------------------------------------
# parse_feature_line  -- "+"-joined multi-runtime entries
# ---------------------------------------------------------------------------


class TestParseFeatureLineMultiRuntime:
    def test_plus_joined_runtimes_become_parts(self):
        f = parse_feature_line(
            "Photo Gallery with Audio Introduction by Photographer Neal Preston (2:43 + 18:15)"
        )
        assert f.title == "Photo Gallery with Audio Introduction by Photographer Neal Preston"
        assert f.runtime_seconds is None
        assert f.runtime_parts_seconds == [2 * 60 + 43, 18 * 60 + 15]

    def test_three_parts(self):
        f = parse_feature_line("Gallery (1:00 + 2:00 + 3:00)")
        assert f.title == "Gallery"
        assert f.runtime_parts_seconds == [60, 120, 180]

    def test_mixed_units(self):
        f = parse_feature_line("Gallery (2:43 + 18 mins)")
        assert f.runtime_parts_seconds == [2 * 60 + 43, 18 * 60]

    def test_h_mm_ss_part(self):
        f = parse_feature_line("Gallery (1:30:00 + 2:43)")
        assert f.runtime_parts_seconds == [5400, 2 * 60 + 43]

    def test_single_runtime_has_no_parts(self):
        f = parse_feature_line("Teaser (1:11)")
        assert f.runtime_seconds == 71
        assert f.runtime_parts_seconds == []

    def test_parts_entry_with_quoted_title_year_and_type(self):
        f = parse_feature_line('"Gallery" 2001 featurette (2:43 + 18:15)')
        assert f.title == "Gallery"
        assert f.year == 2001
        assert f.feature_type == "featurette"
        assert f.runtime_parts_seconds == [163, 1095]

    def test_grouped_entry_among_flat_extras(self):
        """The fid 31379 shape: a flat combined entry among flat lines; siblings untouched."""
        html = (
            "<b>DISC ONE (Blu-ray)</b><br>"
            "Photo Gallery with Audio Introduction (2:43 + 18:15)<br>"
            "Mask Test (3:23)<br>"
        )
        discs = parse_extras(html)
        entry = discs[0].features[0]
        assert entry.title == "Photo Gallery with Audio Introduction"
        assert entry.runtime_parts_seconds == [163, 1095]
        assert entry.runtime_seconds is None
        assert discs[0].features[1].title == "Mask Test"


# ---------------------------------------------------------------------------
# parse_commentaries
# ---------------------------------------------------------------------------


class TestParseCommentaries:
    def test_flat_line(self):
        feats = parse_commentaries(
            "Audio Commentary by director Cameron Crowe and composer Nancy Wilson"
        )
        assert len(feats) == 1
        assert feats[0].title == (
            "Audio Commentary by director Cameron Crowe and composer Nancy Wilson"
        )

    def test_parenthetical_stays_in_title(self):
        feats = parse_commentaries(
            "Audio Commentary by director (featuring a phone conversation with Tom Cruise)"
        )
        assert feats[0].title == (
            "Audio Commentary by director (featuring a phone conversation with Tom Cruise)"
        )

    def test_multiple_lines(self):
        feats = parse_commentaries("Commentary by A<br>Commentary by B<br>")
        assert [f.title for f in feats] == ["Commentary by A", "Commentary by B"]

    def test_dashed_pieces_nest_under_heading(self):
        feats = parse_commentaries("Commentary:<br>- Track One<br>- Track Two<br>")
        assert len(feats) == 1
        assert feats[0].title == "Commentary"
        assert [c.title for c in feats[0].children] == ["Track One", "Track Two"]

    def test_empty_section(self):
        assert parse_commentaries("") == []
        assert parse_commentaries("&nbsp;") == []


# ---------------------------------------------------------------------------
# parse_film_page  -- labeled sections beyond Extras
# ---------------------------------------------------------------------------


def _film_page_with_sections(section_lis):
    """Minimal film page with one release carrying the given ``(label, description)`` li's."""
    lis = "\n".join(
        f'<li><div class="label">{label}</div><div class="description">{desc}</div></li>'
        for label, desc in section_lis
    )
    return f"""<html><body>
<h2>Example Film (2009) (Blu-ray)</h2>
<table border="0" align="center">
<tr><td>
<ul class="dvd">
<li><div class="label">&nbsp;</div><div class="description"><h3>Example Blu-ray - Example Pictures</h3></div></li>
{lis}
</ul>
</td></tr>
</table>
</body></html>"""


class TestParseFilmPageSections:
    def test_commentaries_section_becomes_feature_list(self):
        film = parse_film_page(_film_page_with_sections([
            ("Commentaries:", "Audio Commentary by director Cameron Crowe"),
        ]))
        release = film.releases[0]
        assert [c.title for c in release.commentaries] == [
            "Audio Commentary by director Cameron Crowe"
        ]
        assert "Commentaries" not in release.sections

    def test_spec_sections_kept_as_raw_text(self):
        film = parse_film_page(_film_page_with_sections([
            ("Subtitles:", "English HoH, French (Canadian)"),
            ("Aspect Ratio:", "1.78:1"),
            ("Notes:", "Line one<br>Line two"),
        ]))
        sections = film.releases[0].sections
        assert sections["Subtitles"] == "English HoH, French (Canadian)"
        assert sections["Aspect Ratio"] == "1.78:1"
        assert sections["Notes"] == "Line one\nLine two"

    def test_extras_still_become_discs(self):
        film = parse_film_page(_film_page_with_sections([
            ("Extras:", "<b>DISC ONE (Blu-ray)</b><br>* The Film<br>Gag Reel (5:27)<br>"),
        ]))
        release = film.releases[0]
        assert len(release.discs) == 1
        assert release.discs[0].is_film is True
        assert [f.title for f in release.discs[0].features] == ["Gag Reel"]
        assert "Extras" not in release.sections

    def test_header_li_labels_are_skipped(self):
        film = parse_film_page(_film_page_with_sections([]))
        assert film.releases[0].sections == {}
        assert film.releases[0].commentaries == []

    def test_repeated_label_first_wins(self):
        film = parse_film_page(_film_page_with_sections([
            ("Notes:", "First"),
            ("Notes:", "Second"),
        ]))
        assert film.releases[0].sections["Notes"] == "First"

    def test_oppenheimer_subtitles_captured(self, oppenheimer_html):
        film = parse_film_page(oppenheimer_html)
        assert film.releases[0].sections["Subtitles"] == (
            "English HoH, French (Canadian), Spanish (Latin)"
        )
        assert film.releases[1].sections == {}

    def test_commentaries_empty_when_page_has_none(self, oppenheimer_html):
        film = parse_film_page(oppenheimer_html)
        assert all(r.commentaries == [] for r in film.releases)


# ---------------------------------------------------------------------------
# parse_film_page  -- commentaries stated under Extras
# ---------------------------------------------------------------------------


class TestParseExtrasCommentaryAttachment:
    """Commentaries stated under a disc's Extras listing ride that disc, not the release:
    a combo's discs can state different commentaries, and one often rides a single disc
    alone, so a release-level roll-up would lose which disc states which."""

    def test_extras_commentary_lines_ride_the_disc_that_states_them(self):
        film = parse_film_page(_film_page_with_sections([
            ("Extras:", "<b>DISC ONE (Blu-ray)</b><br>* The Film<br>"
                        "Audio commentary by Casey Mercer<br>"
                        "Text Commentary by Robin Vale<br>"
                        "Gag Reel (5:27)<br>"),
        ]))
        release = film.releases[0]
        assert release.commentaries == []
        disc = release.discs[0]
        assert [c.title for c in disc.commentaries] == [
            "Audio commentary by Casey Mercer",
            "Text Commentary by Robin Vale",
        ]
        assert [f.title for f in disc.features] == ["Gag Reel"]

    def test_commentaries_section_wins_and_rides_a_single_disc(self):
        film = parse_film_page(_film_page_with_sections([
            ("Commentaries:", "Audio commentary by Casey Mercer"),
            ("Extras:", "<b>DISC ONE (Blu-ray)</b><br>* The Film<br>"
                        "Audio commentary by Casey Mercer<br>Gag Reel (5:27)<br>"),
        ]))
        release = film.releases[0]
        # The section wins: the Extras commentary line stays a listed feature, and the
        # section's own entry rides the disc — a single disc is the whole release.
        assert release.commentaries == []
        assert [c.title for c in release.discs[0].commentaries] == ["Audio commentary by Casey Mercer"]
        assert [f.title for f in release.discs[0].features] == [
            "Audio commentary by Casey Mercer",
            "Gag Reel",
        ]

    def test_a_multi_disc_sections_entries_stand_on_the_release(self):
        # The section states no discs: with more than one disc there is none to attribute
        # the entries to, and they stand on the release.
        film = parse_film_page(_film_page_with_sections([
            ("Commentaries:", "Audio commentary by Casey Mercer"),
            ("Extras:", "<b>DISC ONE (Blu-ray)</b><br>* The Film<br>Gag Reel (5:27)<br>"
                        "<b>DISC TWO (Blu-ray)</b><br>* The Film<br>"),
        ]))
        release = film.releases[0]
        assert [c.title for c in release.commentaries] == ["Audio commentary by Casey Mercer"]
        assert release.discs[0].commentaries == []
        assert release.discs[1].commentaries == []

    def test_bonus_commentary_note_stays_a_feature(self):
        film = parse_film_page(_film_page_with_sections([
            ("Extras:", "<b>DISC ONE (Blu-ray)</b><br>* The Film<br>"
                        "Alternate Ending (with optional commentary by Casey Mercer)<br>"
                        "Gag Reel (5:27)<br>"),
        ]))
        release = film.releases[0]
        assert release.commentaries == []
        assert release.discs[0].commentaries == []
        assert [f.title for f in release.discs[0].features] == [
            "Alternate Ending (with optional commentary by Casey Mercer)",
            "Gag Reel",
        ]

    def test_each_disc_keeps_the_commentaries_it_states(self):
        """A collection states other works' commentaries on its non-film discs and the
        work's own on its film disc: each disc keeps its own, so the attribution survives."""
        film = parse_film_page(_film_page_with_sections([
            ("Extras:", "<b>DISC ONE (Blu-ray)</b><br>"
                        "Audio commentary by Ash Lindqvist<br>"
                        "<b>DISC TWO (Blu-ray)</b><br>* The Film<br>"
                        "Audio commentary by Casey Mercer<br>Gag Reel (5:27)<br>"),
        ]))
        release = film.releases[0]
        assert release.commentaries == []
        assert [c.title for c in release.discs[0].commentaries] == ["Audio commentary by Ash Lindqvist"]
        assert release.discs[0].features == []
        assert [c.title for c in release.discs[1].commentaries] == ["Audio commentary by Casey Mercer"]
        assert [f.title for f in release.discs[1].features] == ["Gag Reel"]

    def test_no_film_disc_stating_leaves_each_disc_with_its_own(self):
        film = parse_film_page(_film_page_with_sections([
            ("Extras:", "<b>DISC ONE (Blu-ray)</b><br>Gag Reel (5:27)<br>"
                        "<b>DISC TWO (Blu-ray)</b><br>Audio commentary by Casey Mercer<br>"),
        ]))
        release = film.releases[0]
        assert release.commentaries == []
        assert [f.title for f in release.discs[0].features] == ["Gag Reel"]
        assert release.discs[0].commentaries == []
        assert [c.title for c in release.discs[1].commentaries] == ["Audio commentary by Casey Mercer"]
        assert release.discs[1].features == []

    def test_combo_repeats_stay_on_each_disc(self):
        """When a combo's discs state the same commentary, each disc keeps its own copy:
        which disc carries it is the page's own attribution, and deduping would erase it."""
        film = parse_film_page(_film_page_with_sections([
            ("Extras:", "<b>DISC ONE (Blu-ray 4K)</b><br>* The Film<br>"
                        "Audio commentary by Casey Mercer<br>"
                        "<b>DISC TWO (Blu-ray)</b><br>* The Film<br>"
                        "Audio commentary by Casey Mercer<br>Gag Reel (5:27)<br>"),
        ]))
        release = film.releases[0]
        assert release.commentaries == []
        assert [c.title for c in release.discs[0].commentaries] == ["Audio commentary by Casey Mercer"]
        assert release.discs[0].features == []
        assert [c.title for c in release.discs[1].commentaries] == ["Audio commentary by Casey Mercer"]
        assert [f.title for f in release.discs[1].features] == ["Gag Reel"]

    def test_combo_states_the_commentary_on_one_disc_only(self):
        """Combos often state the commentary on only one disc — the 4K lists none and
        the Blu-ray does: the disc that states none carries none."""
        film = parse_film_page(_film_page_with_sections([
            ("Extras:", "<b>DISC ONE (Blu-ray 4K)</b><br>* The Film<br>"
                        "Gag Reel (5:27)<br>"
                        "<b>DISC TWO (Blu-ray)</b><br>* The Film<br>"
                        "Audio commentary by Casey Mercer<br>"),
        ]))
        release = film.releases[0]
        assert release.commentaries == []
        assert release.discs[0].commentaries == []
        assert [f.title for f in release.discs[0].features] == ["Gag Reel"]
        assert [c.title for c in release.discs[1].commentaries] == ["Audio commentary by Casey Mercer"]
        assert release.discs[1].features == []

    def test_combo_discs_stating_different_commentaries_keep_their_own(self):
        """A combo's discs can state different commentaries: each disc keeps its own,
        so a rip of either disc sees only what it carries."""
        film = parse_film_page(_film_page_with_sections([
            ("Extras:", "<b>DISC ONE (Blu-ray 4K)</b><br>* The Film<br>"
                        "Audio commentary by Casey Mercer<br>"
                        "<b>DISC TWO (Blu-ray)</b><br>* The Film<br>"
                        "Audio commentary by Robin Vale<br>Gag Reel (5:27)<br>"),
        ]))
        release = film.releases[0]
        assert release.commentaries == []
        assert [c.title for c in release.discs[0].commentaries] == ["Audio commentary by Casey Mercer"]
        assert release.discs[0].features == []
        assert [c.title for c in release.discs[1].commentaries] == ["Audio commentary by Robin Vale"]
        assert [f.title for f in release.discs[1].features] == ["Gag Reel"]


# ---------------------------------------------------------------------------
# parse_search_results
# ---------------------------------------------------------------------------


class TestParseSearchResults:
    def test_multi_result_links(self):
        html = """<html><body>
        <a href="film.php?fid=100">Film A (2020)</a>
        <a href="film.php?fid=200">Film B (2021)</a>
        </body></html>"""
        results = parse_search_results(html)
        assert len(results) == 2
        assert results[0].film_id == 100
        assert results[1].film_id == 200

    def test_relative_links_use_response_origin(self):
        html = '<a href="film.php?fid=100">Film A (2020)</a>'

        results = parse_search_results(
            html,
            base_url="http://www.dvdcompare.net",
        )

        assert results[0].url == (
            "http://www.dvdcompare.net/comparisons/film.php?fid=100"
        )

    def test_js_redirect_single_result(self):
        html = """<html><body>
        <SCRIPT LANGUAGE="Javascript">
        <!--
        location.href="film.php?fid=23028";
        //--></SCRIPT>
        <h2>Search results for <i>X-Men The Animated Series</i></h2>
        </body></html>"""
        results = parse_search_results(html)
        assert len(results) == 1
        assert results[0].film_id == 23028
        assert results[0].title == "X-Men The Animated Series"
        assert "fid=23028" in results[0].url

    def test_js_redirect_uses_response_origin(self):
        html = """<html><body>
        <SCRIPT>location.href="film.php?fid=23028";</SCRIPT>
        <h2>Search results for <i>X-Men The Animated Series</i></h2>
        </body></html>"""

        results = parse_search_results(
            html,
            base_url="http://www.dvdcompare.net",
        )

        assert results[0].url == (
            "http://www.dvdcompare.net/comparisons/film.php?fid=23028"
        )

    def test_js_redirect_not_used_when_links_present(self):
        html = """<html><body>
        <SCRIPT>location.href="film.php?fid=999";</SCRIPT>
        <a href="film.php?fid=100">Film A</a>
        </body></html>"""
        results = parse_search_results(html)
        assert len(results) == 1
        assert results[0].film_id == 100

    def test_no_results(self):
        html = """<html><body><h2>Search results</h2>
        Found 0 result(s).</body></html>"""
        results = parse_search_results(html)
        assert results == []


# ---------------------------------------------------------------------------
# parse_film_page  -- the CUTS section
# ---------------------------------------------------------------------------


def _film_page_with_cuts(release_headers, cuts_lines):
    """Minimal film page with the given release ``<h3>``s in the table, then the page-level
    CUTS section carrying the given lines."""
    rows = "\n".join(f'<tr><td><ul class="dvd"><h3>{header}</h3></ul></td></tr>' for header in release_headers)
    items = "\n".join(f"<li>{line}</li>" for line in cuts_lines)
    return f"""<html><body>
<h2>Example Film (2009) (Blu-ray)</h2>
<table border="0" align="center">
{rows}
</table>
<ul class="dvd">
<li><div class="label">&nbsp;</div><div class="description">
<h3>CUTS:</h3><ul style="margin-top:0;margin-bottom:2em">{items}</ul>
</div></li>
</ul>
</body></html>"""


class TestParseCutsSection:
    """The page-level CUTS section: one line per release, tied to its release by the release's
    words, each stated cut carrying the runtime the section gives it."""

    def test_the_stated_cuts_ride_the_release_they_are_worded_for(self):
        film = parse_film_page(_film_page_with_cuts(
            ["Example Blu-ray ALL America- Example Pictures"],
            ["Example Blu-ray ALL America- Example Pictures - No cuts - includes the theatrical "
             "cut (109:56) and the director's cut (113:21)."],
        ))
        assert [(c.name, c.runtime_seconds) for c in film.releases[0].cuts] == [
            ("theatrical cut", 6596),
            ("director's cut", 6801),
        ]

    def test_a_bare_release_runtime_names_no_cut(self):
        film = parse_film_page(_film_page_with_cuts(
            ["Example Blu-ray ALL America- Example Pictures"],
            ["Example Blu-ray ALL America- Example Pictures - No cuts (116:30)."],
        ))
        assert film.releases[0].cuts == []

    def test_a_single_stated_cut(self):
        film = parse_film_page(_film_page_with_cuts(
            ["Example Blu-ray ALL America- Example Pictures"],
            ["Example Blu-ray ALL America- Example Pictures - No cuts - Theatrical Cut (135:58)."],
        ))
        assert [(c.name, c.runtime_seconds) for c in film.releases[0].cuts] == [
            ("Theatrical Cut", 8158),
        ]

    def test_every_runtime_parenthesis_contributes_its_name_phrase(self):
        film = parse_film_page(_film_page_with_cuts(
            ["Example Blu-ray ALL America- Example Pictures"],
            ["Example Blu-ray ALL America- Example Pictures - No cuts - includes The Final Cut "
             "in 4K (117:31), as well as the following cuts in 1080p: The Final Cut (117:36), "
             "the US theatrical version (117:16), the International theatrical version "
             "(117:25), the Director's Cut (116:34) and a Workprint version (110:05)."],
        ))
        assert [(c.name, c.runtime_seconds) for c in film.releases[0].cuts] == [
            ("Final Cut in 4K", 7051),
            ("Final Cut", 7056),
            ("US theatrical version", 7036),
            ("International theatrical version", 7045),
            ("Director's Cut", 6994),
            ("Workprint version", 6605),
        ]

    def test_a_closing_paren_and_a_joining_word_bound_a_name(self):
        film = parse_film_page(_film_page_with_cuts(
            ["Example Blu-ray ALL America- Example Pictures"],
            ["Example Blu-ray ALL America- Example Pictures - No cuts - includes the Theatrical "
             "Version (147:11) the Redux Version (196:03), and the Final Cut (181:58)."],
        ))
        assert [(c.name, c.runtime_seconds) for c in film.releases[0].cuts] == [
            ("Theatrical Version", 8831),
            ("Redux Version", 11763),
            ("Final Cut", 10918),
        ]

    def test_two_joining_words_together_still_bound_a_name(self):
        film = parse_film_page(_film_page_with_cuts(
            ["Example Blu-ray ALL America- Example Pictures"],
            ["Example Blu-ray ALL America- Example Pictures - No cuts - includes the Theatrical "
             "Cut (136:03) and with the Alternate Ending (141:33)."],
        ))
        assert [(c.name, c.runtime_seconds) for c in film.releases[0].cuts] == [
            ("Theatrical Cut", 8163),
            ("Alternate Ending", 8493),
        ]

    def test_the_edition_position_in_the_words_does_not_matter(self):
        # The release name carries the edition last (the header builder appends it); the
        # section's line carries it mid-prefix. The words alone tie the two.
        film = parse_film_page(_film_page_with_cuts(
            ["Example Blu-ray ALL America- Example Pictures <i>Special Edition</i>"],
            ["Example Blu-ray ALL Special Edition  America- Example Pictures - No cuts - "
             "The Final Cut (117:31)."],
        ))
        assert [(c.name, c.runtime_seconds) for c in film.releases[0].cuts] == [
            ("Final Cut", 7051),
        ]

    def test_a_line_worded_for_no_release_is_dropped(self):
        film = parse_film_page(_film_page_with_cuts(
            ["Example Blu-ray ALL America- Example Pictures"],
            ["Example DVD ALL France- Other Pictures - No cuts - Theatrical Cut (100:00)."],
        ))
        assert film.releases[0].cuts == []

    def test_releases_sharing_their_words_take_lines_in_page_order(self):
        film = parse_film_page(_film_page_with_cuts(
            [
                '<a name="1">Example Blu-ray America- Example Pictures</a> '
                '<span class="disc-release-year">[2010 Release]</span>',
                '<a name="2">Example Blu-ray America- Example Pictures</a> '
                '<span class="disc-release-year">[2015 Release]</span>',
            ],
            [
                "Example Blu-ray America- Example Pictures - No cuts - Theatrical Cut (100:00).",
                "Example Blu-ray America- Example Pictures - No cuts - Extended Cut (120:00).",
            ],
        ))
        assert [c.name for c in film.releases[0].cuts] == ["Theatrical Cut"]
        assert [c.name for c in film.releases[1].cuts] == ["Extended Cut"]

    def test_a_censored_line_is_skipped_without_breaking_the_release(self):
        # A "Cuts:" desc lists deleted scenes, whose runtimes name the scenes, not cut
        # versions; the line is dropped and the release's other lines still tie.
        film = parse_film_page(_film_page_with_cuts(
            ["Example Blu-ray ALL America- Example Pictures"],
            [
                "Example Blu-ray ALL America- Example Pictures - Cuts: 1 scene deleted (2:43).",
                "Example Blu-ray ALL America- Example Pictures - No cuts - Theatrical Cut (135:58).",
            ],
        ))
        assert [(c.name, c.runtime_seconds) for c in film.releases[0].cuts] == [
            ("Theatrical Cut", 8158),
        ]

    def test_a_page_without_the_section_states_no_cuts(self):
        film = parse_film_page(_film_page_with_sections([]))
        assert film.releases[0].cuts == []
