import unittest
from gl_engine.intelligence.runtime_routes import route_from_event

class RuntimeRouteTests(unittest.TestCase):
    def test_greedy_route_preserved(self):
        self.assertEqual(route_from_event({"pathParameters": {"proxy": "t20/bayes-quantum"}}), "t20/bayes-quantum")

    def test_literal_fixtures_with_null_query_and_path_parameters(self):
        self.assertEqual(route_from_event({"resource": "/app/fixtures", "path": "/app/fixtures",
                                           "pathParameters": None, "queryStringParameters": None}), "fixtures")

    def test_other_literal_paths_not_promoted(self):
        self.assertEqual(route_from_event({"resource": "/private/workspace", "pathParameters": None}), "")
