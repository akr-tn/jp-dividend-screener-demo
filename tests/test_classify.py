from pipeline.classify import (BASIS_CAP, BASIS_TOPIX, CYCLICAL, DEFENSIVE, LARGE, MID, NEUTRAL, SMALL,
                               SECTOR_STYLE, STYLES, resolve_size, size_from_jpx, size_from_market_cap, style_for)


def test_size_from_jpx_classes():
    assert size_from_jpx("TOPIX Core30") == LARGE and size_from_jpx("TOPIX Large70") == LARGE
    assert size_from_jpx("TOPIX Mid400") == MID
    assert size_from_jpx("TOPIX Small 1") == SMALL and size_from_jpx("TOPIX Small 2") == SMALL
    assert size_from_jpx("-") is None and size_from_jpx(None) is None and size_from_jpx("") is None


def test_size_from_market_cap_boundaries():
    assert size_from_market_cap(2e12) == LARGE and size_from_market_cap(1.5e12) == LARGE
    assert size_from_market_cap(5e11) == MID and size_from_market_cap(3e11) == MID
    assert size_from_market_cap(1e11) == SMALL
    assert size_from_market_cap(None) is None and size_from_market_cap(0) is None


def test_resolve_size_prefers_jpx_then_market_cap():
    assert resolve_size("中型", 9e12) == ("中型", BASIS_TOPIX)
    assert resolve_size(None, 9e12) == (LARGE, BASIS_CAP)
    assert resolve_size(None, None) == (None, None)


def test_style_from_sector_and_override():
    assert style_for("食料品") == DEFENSIVE and style_for("銀行業") == CYCLICAL and style_for("保険業") == NEUTRAL
    assert style_for("情報・通信業", "ディフェンシブ") == DEFENSIVE   # 個別の上書きが優先
    assert style_for("食料品", "不正な値") == DEFENSIVE               # 未知の上書きは無視
    assert style_for(None) is None and style_for("英語の業種名") is None


def test_sector_table_covers_all_33_sectors_with_valid_styles():
    assert len(SECTOR_STYLE) == 33 and set(SECTOR_STYLE.values()) <= set(STYLES)
