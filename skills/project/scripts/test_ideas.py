import unittest

from ideas import list_ideas, remove_idea, strip_tool_header

NOTE = "# Ideas  (Ideas.md)\n- First\n- Second\n\t- detail\n\t\t- deeper\n- Third"
TAGGED_NOTE = "# Ideas  (Ideas.md)\ntags: ideas, inbox\n- First\n- Second\n\t- detail\n\t\t- deeper\n- Third"


class TestIdeas(unittest.TestCase):
    def test_list_ideas(self):
        # given
        note = NOTE

        # when
        got = list_ideas(note)

        # then
        self.assertEqual(got, ["1. First", "2. Second", "3. Third"])

    def test_strip_tool_header(self):
        cases = [
            ("happy path - no header", "- First", "- First"),
            ("happy path - header only", "# Ideas  (Ideas.md)\n- First", "- First"),
            ("happy path - header and tags line", "# Ideas  (Ideas.md)\ntags: ideas, inbox\n- First", "- First"),
            ("happy path - tags line without a header", "tags: x\n- First", "tags: x\n- First"),
        ]
        for name, text, want in cases:
            with self.subTest(name):
                # given
                note = text

                # when
                got = strip_tool_header(note)

                # then
                self.assertEqual(got, want)

    def test_strip_tool_header_parts(self):
        cases = [
            (
                "error - tagged note in parts",
                "# Ideas  (Ideas.md)\ntags: ideas, inbox\npart 1 of 3, pass part=2 for the next\n- First",
            ),
            ("error - untagged note in parts", "# Ideas  (Ideas.md)\npart 1 of 3, pass part=2 for the next\n- First"),
        ]
        for name, text in cases:
            with self.subTest(name):
                # given
                note = text

                # when / then
                with self.assertRaises(SystemExit):
                    strip_tool_header(note)

    def test_remove_idea(self):
        cases = [
            ("happy path - removes idea with sub-bullets", NOTE, 2, "- First\n- Third"),
            ("happy path - removes first idea", NOTE, 1, "- Second\n\t- detail\n\t\t- deeper\n- Third"),
            ("happy path - removes last idea", NOTE, 3, "- First\n- Second\n\t- detail\n\t\t- deeper"),
            ("happy path - drops the tags line", TAGGED_NOTE, 2, "- First\n- Third"),
        ]
        for name, text, n, want in cases:
            with self.subTest(name):
                # given
                note = text

                # when
                got = remove_idea(note, n)

                # then
                self.assertEqual(got, want)

    def test_remove_idea_out_of_range(self):
        # given
        note = NOTE

        # when / then
        with self.assertRaises(SystemExit):
            remove_idea(note, 4)


if __name__ == "__main__":
    unittest.main()
