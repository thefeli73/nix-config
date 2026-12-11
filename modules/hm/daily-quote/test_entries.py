import unittest

from entries import parse_html, parse_markdown


class EntryTests(unittest.TestCase):
    def test_markdown_reads_numbered_entries_not_frontmatter_or_question(self):
        markdown = """\
---
## 3 IDEAS FROM ME
I.
“This is metadata, not an idea.”
---
# Synthetic issue
## 3 IDEAS FROM ME
I.

“Keep the [first](https://example.invalid) note.”

\u200bII.

“Fold the paper.

Then use it as a label.”

III.

“Will the label fit?”

## 2 QUOTES FROM OTHERS
I.

Potter Avery Rowan on making a bowl:

“Leave room for the glaze.”

*Source: A Studio Handbook*

## \u200b1 QUESTION FOR YOU
I.
“This statement is still in the question section.”
"""
        self.assertEqual(parse_markdown(markdown), [
            {"text": "Keep the first note.", "author": "James Clear"},
            {"text": "Fold the paper. Then use it as a label.", "author": "James Clear"},
            {"text": "Leave room for the glaze.", "author": "Avery Rowan"},
        ])

    def test_oversize_item_is_not_truncated_to_first_sentence(self):
        at_limit = "A sentence about labels. " * 10 + "Label all."
        self.assertEqual(len(at_limit), 260)
        self.assertEqual(parse_markdown(f"""\
## 3 IDEAS FROM ME
I.
“{at_limit}”
II.
“{at_limit} More.”
III.
“Here is the first sentence. The rest is not closed.
"""), [{"text": at_limit, "author": "James Clear"}])

    def test_guest_source_and_ambiguous_names_are_not_attribution(self):
        for lead in ("", "From an interview with Avery Rowan:",
                     "Avery Rowan quoted Robin Green:", "The Blue Book on patience:",
                     "Avery Rowan, quoting Robin Green, on pottery:"):
            with self.subTest(lead=lead):
                self.assertEqual(parse_markdown(f"""\
## 2 QUOTES FROM OTHERS
I.
{lead}
“Wait for the kiln to cool.”
Source: [Avery Rowan](https://example.invalid)
"""), [])

    def test_markdown_reads_guest_name_when_clipper_loses_inline_spaces(self):
        self.assertEqual(parse_markdown("""\
## 2 QUOTES FROM OTHERS
I.
PotterAvery Johnson on finishing:
“Sand with the grain.”
II.
Robin Green,a bookbinder, on making covers:
“Press the fold firmly.”
"""), [
            {"text": "Sand with the grain.", "author": "Avery Johnson"},
            {"text": "Press the fold firmly.", "author": "Robin Green"},
        ])

    def test_clipped_speaker_boundary_does_not_shorten_an_unrelated_surname(self):
        self.assertEqual(parse_markdown("""\
## 2 QUOTES FROM OTHERS
I.
PotterAvery Rowanexplains how to finish a bowl:
“Sand with the grain.”
II.
PotterRobin Johnson the shape of the handle:
“Press the fold firmly.”
"""), [{"text": "Sand with the grain.", "author": "Avery Rowan"}])

    def test_non_entry_blocks_do_not_become_quotes(self):
        self.assertEqual(parse_markdown("""\
## 3 IDEAS FROM ME
“An unnumbered paragraph is not an entry.”
I.
“Each line here is a separate quote.”
“Do not choose one or merge them.”
II.
“This part has a closing quote but no beginning.
III.
“A clipped thought is still...”
## Other material
I.
“This is an unrelated numbered paragraph.”
"""), [])

    def test_html_uses_issue_body_and_attributes_emphasized_guest(self):
        self.assertEqual(parse_html("""\
<aside><h2>3 IDEAS FROM ME</h2><p>I.</p><p>“Ignore sidebar.”</p></aside>
<div class="page__content page-content-style">
  <h2>3 <em>IDEAS</em> FROM ME</h2>
  <p>I.</p><p>&#8220;Keep <a href="/spare">one spare</a> &amp; leave it dry.&#8221;</p>
  <hr><p>&#8203;<b>II.</b></p><p>“Use the old box.</p><p>Label it clearly.”</p>
  <h2>2 QUOTES FROM OTHERS</h2>
  <p>I.</p><p>Bookbinder <strong>Robin Green</strong> reminds us to make repairs early:</p>
  <p>“Replace the worn hinge.”</p><p><em>Source: A repair manual</em></p>
  <h2>1 QUESTION FOR YOU</h2><p>“Which hinge is worn?”</p>
</div>
<h2>3 IDEAS FROM ME</h2><p>I.</p><p>“Ignore unrelated content.”</p>
"""), [
            {"text": "Keep one spare & leave it dry.", "author": "James Clear"},
            {"text": "Use the old box. Label it clearly.", "author": "James Clear"},
            {"text": "Replace the worn hinge.", "author": "Robin Green"},
        ])

    def test_html_blockquote_with_explicit_signature(self):
        self.assertEqual(parse_html("""\
<h2>2 QUOTES FROM OTHERS</h2><p>I.</p>
<blockquote><p>Brush loose dust away before painting.</p></blockquote>
<p>&mdash; Avery Rowan</p>
"""), [{"text": "Brush loose dust away before painting.", "author": "Avery Rowan"}])


if __name__ == "__main__":
    unittest.main()
