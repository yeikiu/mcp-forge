import pytest

from mcp_forge.validate import SchemaError, check, validate

OBJECT_SCHEMA = {
    "type": "object",
    "properties": {
        "city": {"type": "string", "minLength": 2},
        "days": {"type": "integer", "minimum": 1, "maximum": 10},
        "units": {"type": "string", "enum": ["c", "f"]},
    },
    "required": ["city"],
    "additionalProperties": False,
}


def test_accepts_a_valid_object():
    validate({"city": "Madrid", "days": 3, "units": "c"}, OBJECT_SCHEMA)


def test_missing_required_property():
    with pytest.raises(SchemaError) as exc:
        validate({"days": 2}, OBJECT_SCHEMA)
    assert "$.city: is required" in str(exc.value)


def test_rejects_unknown_property():
    with pytest.raises(SchemaError) as exc:
        validate({"city": "Madrid", "nope": 1}, OBJECT_SCHEMA)
    assert "not an allowed property" in str(exc.value)


def test_type_mismatch_names_the_path():
    assert check({"city": 42}, OBJECT_SCHEMA) == "$.city: expected string, got int"


def test_bool_is_not_an_integer():
    assert check({"city": "Madrid", "days": True}, OBJECT_SCHEMA) is not None


def test_range_and_enum():
    assert "must be <= 10" in check({"city": "Madrid", "days": 99}, OBJECT_SCHEMA)
    assert "must be one of" in check({"city": "Madrid", "units": "k"}, OBJECT_SCHEMA)


def test_nested_arrays():
    schema = {"type": "object",
              "properties": {"tags": {"type": "array", "minItems": 1,
                                      "items": {"type": "string", "pattern": "^[a-z]+$"}}}}
    validate({"tags": ["alpha", "beta"]}, schema)
    assert "$.tags[1]: does not match pattern" in check({"tags": ["ok", "N0PE"]}, schema)
    assert "needs at least 1 items" in check({"tags": []}, schema)


def test_anyof_and_const():
    schema = {"anyOf": [{"type": "string"}, {"type": "integer"}]}
    validate("text", schema)
    validate(7, schema)
    assert check(1.5, schema) is not None
    assert check("no", {"const": "yes"}) == "$: must be 'yes'"


def test_unknown_keywords_are_ignored():
    validate({"a": 1}, {"type": "object", "patternProperties": {"^a$": {"type": "string"}}})


def test_empty_schema_accepts_anything():
    validate({"whatever": [1, 2]}, None)
    validate("x", {})
