import pytest

from gl_engine.intelligence.bbl_identity import IdentityRegistry


PEOPLE = b"""identifier,name,unique_name,key_cricinfo,key_cricinfo_2\na,A Alpha,Alice Alpha,101,201\nb,B Beta,Bob Beta,102,202\nc,C Gamma,Alice Alpha,103,203\n"""


def test_register_id_mapping_does_not_merge_by_name():
    registry = IdentityRegistry(PEOPLE)
    result = registry.resolve(provider_id=101, expected_name="Provider Alias")
    assert result["cricsheet_id"] == "a"
    assert result["provider_display_name"] == "Provider Alias"
    with pytest.raises(ValueError, match="Unresolved provider"):
        registry.resolve(provider_id=999)


def test_mismatch_and_missing_ids_fail_closed():
    registry = IdentityRegistry(PEOPLE)
    with pytest.raises(ValueError, match="mismatch"):
        registry.resolve(cricsheet_id="a", provider_id=102)
    with pytest.raises(ValueError, match="Unknown canonical"):
        registry.resolve(cricsheet_id="missing")


def test_ambiguous_external_identifier_is_rejected():
    csv = PEOPLE + b"d,D Delta,Dora Delta,101,204\n"
    registry = IdentityRegistry(csv)
    with pytest.raises(ValueError, match="Ambiguous"):
        registry.resolve(provider_id=101)
