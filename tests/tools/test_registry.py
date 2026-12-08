"""Registret i opsagent.tools: navne, skemaer og funktioner skal passe sammen."""
import pytest

from opsagent.tools import TOOL_FUNCTIONS, TOOL_SCHEMAS


def test_schema_names_match_functions():
    schema_names = {schema["name"] for schema in TOOL_SCHEMAS}
    assert schema_names == set(TOOL_FUNCTIONS)


def test_schema_names_are_unique():
    names = [schema["name"] for schema in TOOL_SCHEMAS]
    assert len(names) == len(set(names))


@pytest.mark.parametrize("schema", TOOL_SCHEMAS, ids=lambda s: s["name"])
def test_schema_has_required_keys(schema):
    assert set(schema) == {"name", "description", "input_schema"}


@pytest.mark.parametrize("schema", TOOL_SCHEMAS, ids=lambda s: s["name"])
def test_description_is_non_empty_string(schema):
    # Et komma for meget i parentesen gør beskrivelsen til en tuple.
    assert isinstance(schema["description"], str)
    assert schema["description"].strip()


@pytest.mark.parametrize("schema", TOOL_SCHEMAS, ids=lambda s: s["name"])
def test_required_fields_exist_in_properties(schema):
    input_schema = schema["input_schema"]
    assert input_schema["type"] == "object"
    for field in input_schema.get("required", []):
        assert field in input_schema["properties"]


@pytest.mark.parametrize("schema", TOOL_SCHEMAS, ids=lambda s: s["name"])
def test_every_property_has_description(schema):
    for name, prop in schema["input_schema"]["properties"].items():
        assert prop.get("description"), f"{schema['name']}.{name} mangler en beskrivelse"


@pytest.mark.parametrize("name", sorted(TOOL_FUNCTIONS))
def test_functions_are_callable(name):
    assert callable(TOOL_FUNCTIONS[name])
