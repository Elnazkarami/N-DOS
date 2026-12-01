"""The Zenodo record must say what the repository says.

Zenodo reads .zenodo.json at every release and it REPLACES the metadata it
would otherwise derive, rather than merging with it. So a field left out of
that file is not defaulted -- it is dropped. An omitted `creators` publishes
the record with no author at all, silently, under a DOI that cannot be
withdrawn.

That makes .zenodo.json a second place for facts that already live in
CITATION.cff: the title, the author, the licence, the keywords. The second
place is the one that goes stale, so these tests hold the two together.

CITATION.cff is YAML and this project has no YAML dependency, so the reader
below is deliberately small: it handles the handful of shapes this one file
actually uses and nothing else.
"""

import json
import re
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
ZENODO = ROOT / ".zenodo.json"
CITATION = ROOT / "CITATION.cff"

SITE = "https://elnazkarami.github.io/N-DOS/"
REPO = "https://github.com/Elnazkarami/N-DOS"

# CITATION.cff names the licence by SPDX identifier; Zenodo names it by its
# own internal id. They are the same licence spelled two ways, so the mapping
# is written out rather than guessed at, and an unmapped value fails loudly.
SPDX_TO_ZENODO = {"Apache-2.0": "apache2.0"}


def citation() -> dict:
    """Read the few CITATION.cff fields these tests compare against."""
    text = CITATION.read_text(encoding="utf-8")
    found = {}

    title = re.search(r'^title:\s*"(.+)"\s*$', text, re.M)
    if title:
        found["title"] = title.group(1)

    licence = re.search(r"^license:\s*(\S+)\s*$", text, re.M)
    if licence:
        found["license"] = licence.group(1)

    family = re.search(r"^\s+- family-names:\s*(\S+)\s*$", text, re.M)
    given = re.search(r"^\s+given-names:\s*(\S+)\s*$", text, re.M)
    if family and given:
        found["author"] = f"{family.group(1)}, {given.group(1)}"

    keywords = re.search(r"^keywords:\n((?:\s+-\s+.+\n)+)", text, re.M)
    if keywords:
        found["keywords"] = [
            line.strip().lstrip("-").strip()
            for line in keywords.group(1).splitlines()
            if line.strip()
        ]

    return found


class ZenodoRecordTests(unittest.TestCase):
    def setUp(self):
        self.record = json.loads(ZENODO.read_text(encoding="utf-8"))
        self.cff = citation()

    def test_the_reader_found_what_it_needs(self):
        """A regex that silently matches nothing would pass every test below."""
        for field in ("title", "license", "author", "keywords"):
            with self.subTest(field=field):
                self.assertIn(field, self.cff, f"could not read {field} from CITATION.cff")

    def test_the_record_names_an_author(self):
        """An empty creators list publishes an un-authored DOI."""
        creators = self.record.get("creators")
        self.assertTrue(creators, "creators is missing or empty: the release would have no author")
        for creator in creators:
            self.assertTrue(creator.get("name", "").strip(), f"a creator has no name: {creator}")

    def test_the_author_is_the_one_in_the_citation_file(self):
        self.assertEqual([c["name"] for c in self.record["creators"]], [self.cff["author"]])

    def test_the_title_is_the_one_in_the_citation_file(self):
        self.assertEqual(self.record.get("title"), self.cff["title"])

    def test_the_licence_is_the_one_in_the_citation_file(self):
        spdx = self.cff["license"]
        self.assertIn(spdx, SPDX_TO_ZENODO, f"no Zenodo id recorded for the licence {spdx}")
        self.assertEqual(self.record.get("license"), SPDX_TO_ZENODO[spdx])

    def test_no_keyword_is_dropped_on_the_way_to_zenodo(self):
        """The record may add search terms; it may not lose any."""
        missing = [k for k in self.cff["keywords"] if k not in self.record.get("keywords", [])]
        self.assertEqual(missing, [], f"keywords in CITATION.cff but not in .zenodo.json: {missing}")

    def test_the_record_is_a_software_deposit(self):
        self.assertEqual(self.record.get("upload_type"), "software")
        self.assertEqual(self.record.get("access_right"), "open")

    def test_the_description_leads_somewhere(self):
        """The whole reason this file exists.

        The 0.2.0 record was published with a description containing no links
        at all, so the people who found it could not reach the code or the
        documentation. If that happens again this test is how we find out.
        """
        description = self.record.get("description", "")
        self.assertIn(SITE, description, "the description does not link to the documentation site")
        self.assertIn(REPO, description, "the description does not link to the repository")

    def test_the_description_says_how_to_install_it(self):
        self.assertIn("pip install ndos", self.record.get("description", ""))

    def test_every_related_identifier_is_complete(self):
        for related in self.record.get("related_identifiers", []):
            with self.subTest(identifier=related.get("identifier")):
                for field in ("identifier", "relation", "scheme"):
                    self.assertTrue(related.get(field), f"{field} is missing from {related}")


if __name__ == "__main__":
    unittest.main()
