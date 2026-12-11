"""Production loaders must never create substitute historical records."""
from tempfile import TemporaryDirectory
from tests._patch_free import patch
import pytest
from legacy_bbl.data_loader import CricsheetLoader, load_bbl_data
from legacy_bbl.cricsheet_loader import CricsheetLoader as HistoricalLoader, load_historical_cricsheet


def test_real_data_loader_never_falls_back():
    with TemporaryDirectory() as tmp:
        loader=CricsheetLoader(cache_dir=tmp)
        with patch.object(loader,"fetch_zip",return_value=None):
            assert loader.load_bbl_data().empty
        with patch.object(CricsheetLoader,"fetch_zip",return_value=None):
            assert load_bbl_data(cache_dir=tmp).empty


def test_explicit_synthetic_opt_in_is_rejected():
    with TemporaryDirectory() as tmp:
        with pytest.raises(ValueError,match="Synthetic fallback has been removed"):
            CricsheetLoader(cache_dir=tmp).load_bbl_data(use_synthetic_fallback=True)
        with pytest.raises(ValueError,match="Synthetic fallback has been removed"):
            HistoricalLoader(cache_dir=tmp).load_historical(use_synthetic_fallback=True)


def test_historical_convenience_loader_fails_closed():
    with TemporaryDirectory() as tmp:
        with patch.object(HistoricalLoader,"fetch_batter_data",return_value=None):
            assert load_historical_cricsheet(cache_dir=tmp).empty
