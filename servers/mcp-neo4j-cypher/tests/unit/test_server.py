from mcp_neo4j_cypher.server import _plan_operators


def test_plan_operators_walks_tree_and_strips_database_suffix():
    plan = {
        "operatorType": "ProduceResults@neo4j",
        "children": [
            {
                "operatorType": "Union@neo4j",
                "children": [
                    {"operatorType": "Projection@neo4j", "children": []},
                    {"operatorType": "LoadCSV@neo4j", "children": None},
                ],
            }
        ],
    }

    assert _plan_operators(plan) == {"ProduceResults", "Union", "Projection", "LoadCSV"}


def test_plan_operators_handles_missing_plan():
    assert _plan_operators(None) == set()
    assert _plan_operators({}) == set()
