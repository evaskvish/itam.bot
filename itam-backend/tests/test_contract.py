import json
from pathlib import Path

from itam.main import app


def test_published_contract_matches_runtime():
    published = json.loads((Path(__file__).parents[1] / "docs" / "openapi.json").read_text())
    assert app.openapi() == published
    assert published["paths"]["/api/v1/checkins"]["post"]["security"] == [{"HTTPBearer": []}]
    for path in ("/api/v1/me", "/api/v1/activities", "/api/v1/mentor-requests"):
        assert published["paths"][path]["get"]["security"] == [{"HTTPBearer": []}]
