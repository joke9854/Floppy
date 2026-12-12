"""ComicVine synopsis flattening."""

from django.test import SimpleTestCase

from app.providers import comicvine


class ComicVineSynopsisTests(SimpleTestCase):
    """get_synopsis turns the HTML description into plain text."""

    def test_flattens_html(self):
        """Tags are dropped and whitespace collapsed."""
        response = {"description": "<p>A  story</p><p>of Roland.</p>"}
        self.assertEqual(comicvine.get_synopsis(response), "A story of Roland.")

    def test_punctuation_only_is_no_synopsis(self):
        """A description with no letters or digits (ComicVine sends ".") counts as none."""
        for description in (".", "<p>.</p>", " - "):
            with self.subTest(description=description):
                self.assertEqual(
                    comicvine.get_synopsis({"description": description}),
                    "No synopsis available",
                )

    def test_missing_description(self):
        """No description at all keeps the existing fallback."""
        self.assertEqual(comicvine.get_synopsis({}), "No synopsis available")
