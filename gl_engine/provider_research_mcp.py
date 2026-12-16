"""Read-only cricket provider MCP using the existing authorized adapters."""
from .providers.sportscore import SportScoreAdapter
from .providers.sportmonks import SportmonksAdapter
from .providers.thesportsdb import TheSportsDBAdapter


def create_server():
    from mcp.server.fastmcp import FastMCP
    app = FastMCP("DISHA Cricket Provider Evidence")

    @app.tool()
    def cricket_provider_fixtures(day: str, limit: int = 50,
                                  competition: str | None = None,
                                  team: str | None = None,
                                  status: str | None = None) -> dict:
        """Return documented SportScore cricket fixtures with required attribution."""
        return SportScoreAdapter().fixtures(day=day, limit=limit, competition=competition,
                                            team=team, status=status)

    @app.tool()
    def cricket_provider_competitions() -> dict:
        """Return verified TheSportsDB cricket competition metadata only."""
        return TheSportsDBAdapter().cricket_competitions()

    @app.tool()
    def cricket_provider_fixture_detail(fixture_id: int) -> dict:
        """Return authorized Sportmonks fixture detail; never infer missing XI/toss."""
        return SportmonksAdapter().fixture(fixture_id)

    @app.tool()
    def cricket_provider_capabilities() -> dict:
        """Describe actual supported operations, not a fabricated full cricket feed."""
        return {"status": "PROVIDER_EVIDENCE_SCOPE",
                "sportscore": {"fixtures": "WORKING_VERIFIED", "playing_xi": "UPSTREAM_UNAVAILABLE",
                               "toss": "UPSTREAM_UNAVAILABLE", "scorecard": "UPSTREAM_UNAVAILABLE",
                               "attribution": "Powered by SportScore — https://sportscore.com/"},
                "thesportsdb": {"competition_metadata": "WORKING_VERIFIED",
                                "fixtures": "UPSTREAM_UNAVAILABLE"},
                "sportmonks": {"fixtures": "AUTHORIZATION_REQUIRED_WITHOUT_CONFIGURED_TOKEN",
                               "documented_includes": ["lineup", "balls", "batting", "bowling", "tosswon"]}}

    return app


if __name__ == "__main__":
    create_server().run(transport="stdio")
