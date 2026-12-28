import json
from unittest.mock import AsyncMock

import pytest

from mcp_neo4j_cypher.server import create_mcp_server


@pytest.mark.asyncio
async def test_schema_preserves_unicode_names():
    schema = {"사람": {"type": "node", "properties": {"이름": {"type": "STRING"}}}}
    driver = AsyncMock()
    driver.execute_query.return_value = [{"value": schema}]
    server = create_mcp_server(driver)
    tool = await server.get_tool("get_neo4j_schema")

    result = await tool.run({})
    text = result.content[0].text

    assert json.loads(text) == schema
    assert "사람" in text
    assert "이름" in text
