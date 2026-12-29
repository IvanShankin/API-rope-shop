import pytest

from src.modules.auth.google_oauth_service import GoogleOAuthService


class TestSafeNextPath:
    @pytest.mark.parametrize(
        "raw",
        [
            None,
            "",
            "   ",
            "https://evil.com",
            "http://evil.com/account/",
            "//evil.com",
            "///evil.com",
            "/\\evil.com",
            "\\/evil.com",
            "/\t/evil.com",
            "/\r/evil.com",
            "/\n/evil.com",
            "/\x00/evil.com",
            "/\x0b/evil.com",
            "/\x7f/evil.com",
            "\t/account/",
            "/account/\r\nSet-Cookie: a=b",
            "javascript:alert(1)",
            "account/",
        ],
    )
    def test_rejects_unsafe_next_paths(self, raw):
        assert GoogleOAuthService.build_safe_next_path(raw) == "/account/"

    @pytest.mark.parametrize(
        "raw,expected",
        [
            ("/account/", "/account/"),
            ("/catalog/?category=ropes&lang=de#top", "/catalog/?category=ropes&lang=de#top"),
            (" /configurator/ ", "/configurator/"),
            ("/account/?tab=security", "/account/?tab=security"),
        ],
    )
    def test_allows_safe_relative_paths(self, raw, expected):
        assert GoogleOAuthService.build_safe_next_path(raw) == expected
