import unittest
from io import BytesIO
from json import dumps
from unittest.mock import patch
from urllib.error import HTTPError

from discovery.pipeline import discover
from discovery.sources import LeverSource
from portals import lever


def posting(host="jobs.lever.co"):
    posting_id = "12345678-1234-1234-1234-123456789abc"
    url = f"https://{host}/example/{posting_id}"
    return {
        "id": posting_id,
        "text": "Developer",
        "hostedUrl": url,
        "applyUrl": url + "/apply",
        "descriptionPlain": "React, 3 years, INR 12 LPA",
        "categories": {"location": "Pune", "commitment": "Full Time"},
    }


class LeverDiscoveryTests(unittest.TestCase):
    def test_regions_paging_and_normalization(self):
        profile = {"skills": ["react"], "experience_years": 3}
        for region, host in (("us", "jobs.lever.co"), ("eu", "jobs.eu.lever.co")):
            with self.subTest(region=region), patch.object(lever, "PAGE_SIZE", 1):
                item = posting(host)
                with patch.object(lever, "build_opener") as opener:
                    transport = opener.return_value.open
                    transport.side_effect = [
                        BytesIO(dumps(page).encode()) for page in ([item], [item], [])
                    ]
                    result = discover([LeverSource("example", "Example", region=region)], profile)
                    api_host = "api.lever.co" if region == "us" else "api.eu.lever.co"
                    for offset, call in enumerate(transport.call_args_list):
                        request = call.args[0]
                        self.assertEqual(request.full_url, f"https://{api_host}/v0/postings/example?mode=json&skip={offset}&limit=1")
                        self.assertEqual(request.get_method(), "GET")
                        self.assertEqual(call.kwargs["timeout"], 20)
                self.assertEqual(transport.call_count, 3)
                self.assertEqual(result["errors"], [])
                self.assertEqual(result["duplicates"], 1)
                row, = result["jobs"]
                job = row["job"]
                self.assertFalse(row["eligible"])
                self.assertEqual(job["location"], "Pune")
                self.assertEqual(job["employment_type"], "full-time")
                self.assertEqual(job["application_url"], item["applyUrl"])
                self.assertEqual(job["requisition_id"], item["id"])
                self.assertEqual(job["description"], item["descriptionPlain"])
                self.assertIsNone(job["annual_salary_min_inr"])
                self.assertIsNone(job["minimum_experience"])
                self.assertEqual(job["required_skills"], [])

    def test_invalid_payloads_fail_closed(self):
        source = LeverSource("example", "Example")
        item = posting()
        for page in ({}, [None], [{**item, "id": "../invalid"}],
                     [{**item, "applyUrl": "https://example.invalid"}],
                     [{**item, "hostedUrl": "https://jobs.eu.lever.co/example/other"}],
                     [{**item, "categories": []}]):
            with self.subTest(page=page), patch.object(lever, "_read_json", return_value=page):
                with self.assertRaises(ValueError):
                    source.fetch()

    def test_invalid_source_configuration(self):
        with self.assertRaises(ValueError):
            LeverSource("../example", "Example")
        with self.assertRaises(ValueError):
            LeverSource("example", "Example", region="unknown")

    def test_pagination_stops_at_bound(self):
        with patch.object(lever, "PAGE_SIZE", 1), patch.object(lever, "MAX_PAGES", 2):
            with patch.object(lever, "_read_json", return_value=[posting()]) as read:
                with self.assertRaisesRegex(ValueError, "pagination limit"):
                    LeverSource("example", "Example").fetch()
                self.assertEqual(read.call_count, 2)

    def test_read_size_and_redirect_policy(self):
        with patch.object(lever, "build_opener") as opener:
            response = opener.return_value.open.return_value
            response.__enter__.return_value.read.return_value = b"x" * 11
            with self.assertRaisesRegex(ValueError, "response too large"):
                lever._read_json("https://api.lever.co", 10)
            response.__enter__.return_value.read.assert_called_once_with(11)
            redirect_handler = opener.call_args.args[0]
            self.assertIsNone(redirect_handler.redirect_request(None, None, 302, "", {}, "https://other.invalid"))

    def test_rate_limit_is_reported_without_retry(self):
        profile = {"skills": [], "experience_years": 0}
        with patch.object(lever, "build_opener") as opener:
            transport = opener.return_value.open
            transport.side_effect = HTTPError(
                "https://api.lever.co", 429, "Too Many Requests", {"Retry-After": "60"}, BytesIO()
            )
            result = discover([LeverSource("example", "Example")], profile)
        transport.assert_called_once()
        self.assertEqual(result["jobs"], [])
        self.assertEqual(result["errors"], [{"source": "lever:us:example", "error": "LeverRateLimited"}])
