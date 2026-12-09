"""規模区分(大型・中型・小型)と、景気感応(ディフェンシブ・景気敏感)の分類。

- 規模: JPX 上場銘柄一覧の「規模区分」(TOPIX Core30/Large70 → 大型、Mid400 → 中型、Small → 小型)を使う。
  ない銘柄は時価総額で補う(おおよその目安)。
- 景気感応: 33業種ごとの対応表で決める。業種だけでは決められない銘柄(通信大手、化学の中の日用品メーカー等)は、
  tickers.json の "style" で個別に上書きする。
"""
from typing import Optional

LARGE, MID, SMALL = "大型", "中型", "小型"
DEFENSIVE, CYCLICAL, NEUTRAL = "ディフェンシブ", "景気敏感", "中間"

BASIS_TOPIX, BASIS_CAP = "TOPIX", "時価総額"
# 時価総額で補うときの目安(円)。TOPIX の Large70 までが概ね1.5兆円以上、Mid400 が概ね3,000億円以上
LARGE_CAP, MID_CAP = 1.5e12, 3e11


def size_from_jpx(text: Optional[str]) -> Optional[str]:
    """JPX の「規模区分」の文字列から。区分なし("-")や未知の値は None。"""
    if not text:
        return None
    t = str(text)
    if "Core30" in t or "Large70" in t:
        return LARGE
    if "Mid400" in t:
        return MID
    if "Small" in t:
        return SMALL
    return None


def size_from_market_cap(cap: Optional[float]) -> Optional[str]:
    if not cap or cap <= 0:
        return None
    return LARGE if cap >= LARGE_CAP else MID if cap >= MID_CAP else SMALL


def resolve_size(jpx_size: Optional[str], market_cap: Optional[float]):
    """(規模, 判定の根拠)。JPXの区分を優先し、なければ時価総額で補う。"""
    if jpx_size:
        return jpx_size, BASIS_TOPIX
    est = size_from_market_cap(market_cap)
    return (est, BASIS_CAP) if est else (None, None)


# 33業種 → 景気感応。判断が割れる業種は「中間」にして、必要な銘柄だけ個別に上書きする
SECTOR_STYLE = {
    # ディフェンシブ: 景気に左右されにくい(生活必需・公共性・安定需要)
    "水産・農林業": DEFENSIVE, "食料品": DEFENSIVE, "医薬品": DEFENSIVE, "電気・ガス業": DEFENSIVE,
    "陸運業": DEFENSIVE, "小売業": DEFENSIVE,
    # 景気敏感: 景気・市況・設備投資・金利の影響が大きい
    "鉱業": CYCLICAL, "石油・石炭製品": CYCLICAL, "繊維製品": CYCLICAL, "パルプ・紙": CYCLICAL, "化学": CYCLICAL,
    "ゴム製品": CYCLICAL, "ガラス・土石製品": CYCLICAL, "鉄鋼": CYCLICAL, "非鉄金属": CYCLICAL,
    "金属製品": CYCLICAL, "機械": CYCLICAL, "電気機器": CYCLICAL, "輸送用機器": CYCLICAL, "精密機器": CYCLICAL,
    "その他製品": CYCLICAL, "卸売業": CYCLICAL, "海運業": CYCLICAL, "空運業": CYCLICAL, "建設業": CYCLICAL,
    "不動産業": CYCLICAL, "銀行業": CYCLICAL, "証券、商品先物取引業": CYCLICAL, "その他金融業": CYCLICAL,
    # 中間: 銘柄ごとに性格が違う(個別に上書きして使う)
    "保険業": NEUTRAL, "情報・通信業": NEUTRAL, "倉庫・運輸関連業": NEUTRAL, "サービス業": NEUTRAL,
}
STYLES = (DEFENSIVE, CYCLICAL, NEUTRAL)


def style_for(sector: Optional[str], override: Optional[str] = None) -> Optional[str]:
    """上書き指定があればそれを、なければ業種の対応表を使う。業種が不明・未登録なら None。"""
    if override in STYLES:
        return override
    return SECTOR_STYLE.get(sector or "")
