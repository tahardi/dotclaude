import json
import os
import subprocess
import unittest

REPO = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
STATUSLINE = os.path.join(REPO, "statusline.sh")


def context_line(context_window):
    env = dict(os.environ, NO_COLOR="1")
    data = json.dumps({"session_id": "", "context_window": context_window})
    result = subprocess.run(
        ["bash", STATUSLINE],
        input=data,
        capture_output=True,
        text=True,
        env=env,
        timeout=10,
        check=True,
    )
    return result.stdout.split("\n")[1]


class TestStatusline(unittest.TestCase):
    def test_context_label(self):
        cases = [
            (
                "60% of the compact window",
                {"context_window_size": 1000000, "total_input_tokens": 300000, "used_percentage": 60},
                "300k/500k",
            ),
            (
                "400k default window",
                {"context_window_size": 1000000, "total_input_tokens": 200000, "used_percentage": 50},
                "200k/400k",
            ),
            (
                "auto-compact off",
                {"context_window_size": 1000000, "total_input_tokens": 300000, "used_percentage": 30},
                "300k/1.000M",
            ),
            (
                "missing used_percentage",
                {"context_window_size": 1000000, "total_input_tokens": 300000},
                "/1.000M",
            ),
            (
                "zero used_percentage",
                {"context_window_size": 1000000, "total_input_tokens": 300000, "used_percentage": 0},
                "300k/1.000M",
            ),
            (
                "caps the window at the context window size",
                {"context_window_size": 1000000, "total_input_tokens": 300000, "used_percentage": 0.05},
                "300k/1.000M",
            ),
            (
                "no context window size skips the cap",
                {"total_input_tokens": 300000, "used_percentage": 60},
                "300k/500k",
            ),
            (
                "whole percentage early in a session snaps up",
                {"context_window_size": 1000000, "total_input_tokens": 52000, "used_percentage": 10},
                "52k/500k",
            ),
            (
                "whole percentage early in a session snaps down",
                {"context_window_size": 1000000, "total_input_tokens": 32000, "used_percentage": 6},
                "32k/500k",
            ),
            (
                "snaps to a 200k window",
                {"context_window_size": 200000, "total_input_tokens": 15500, "used_percentage": 8},
                "15k/200k",
            ),
            (
                "no tokens",
                {"context_window_size": 1000000, "total_input_tokens": 0},
                "--/1.000M",
            ),
            (
                "snaps a decimal percentage",
                {"context_window_size": 1000000, "total_input_tokens": 301234, "used_percentage": 60.25},
                "301k/500k",
            ),
            (
                "falls back to current usage",
                {
                    "context_window_size": 1000000,
                    "used_percentage": 60,
                    "current_usage": {
                        "input_tokens": 1000,
                        "cache_creation_input_tokens": 9000,
                        "cache_read_input_tokens": 290000,
                    },
                },
                "300k/500k",
            ),
            (
                "total input tokens win over current usage",
                {
                    "context_window_size": 1000000,
                    "total_input_tokens": 300000,
                    "used_percentage": 60,
                    "current_usage": {"input_tokens": 1000},
                },
                "300k/500k",
            ),
            (
                "null current usage after compact",
                {"context_window_size": 1000000, "current_usage": None},
                "--/1.000M",
            ),
        ]
        for name, context_window, want in cases:
            with self.subTest(name):
                # given
                given = context_window

                # when
                line = context_line(given)

                # then
                self.assertIn(want, line)


if __name__ == "__main__":
    unittest.main()
