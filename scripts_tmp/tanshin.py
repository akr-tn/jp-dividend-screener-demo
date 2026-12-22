"""使い捨て: TDnet(Yanoshin)の決算短信から、配当予想が取れるかを確認する。マージしない"""
import io, json, re, sys, time, urllib.request, zipfile
from html import unescape

API = "https://webapi.yanoshin.jp/webapi/tdnet/list/{ymd}.json?limit=3000"
UA = "jp-dividend-screener (personal study)"
WATCH = {x["code"] for x in json.load(open("tickers.json"))}
DAYS = ["20261218", "20261215", "20261211", "20261210", "20261114", "20261113"]


def get(url, timeout=60, tries=3):
    for i in range(tries):
        try:
            req = urllib.request.Request(url, headers={"User-Agent": UA})
            with urllib.request.urlopen(req, timeout=timeout) as r:
                return r.read()
        except Exception as e:   # noqa: BLE001
            err = e
            time.sleep(2 * (i + 1))
    print("  GET失敗", url, repr(err)[:120])
    return None


def code4(c):
    c = (c or "").strip().upper()
    return c[:4] if len(c) == 5 and c.endswith("0") else c


def facts(htm):
    """ixbrl の、配当に関する数値の事実を返す。[(name, context, scale, value)]"""
    out = []
    for m in re.finditer(r"<ix:nonFraction\b([^>]*)>(.*?)</ix:nonFraction>", htm, re.S):
        attrs = dict(re.findall(r'([\w:.-]+)="([^"]*)"', m.group(1)))
        name = attrs.get("name", "")
        if "Dividend" not in name:
            continue
        val = re.sub(r"<[^>]+>", "", m.group(2)).strip()
        out.append((name, attrs.get("contextRef", ""), attrs.get("scale", ""), attrs.get("sign", "") + val))
    return out


def main():
    shown = 0
    for day in DAYS:
        raw = get(API.format(ymd=day))
        if not raw:
            continue
        items = [(it.get("Tdnet") or it) for it in json.loads(raw.decode("utf-8")).get("items") or []]
        tan = [d for d in items if "決算短信" in (d.get("title") or "") and "補足" not in (d.get("title") or "")]
        mine = [d for d in tan if code4(d.get("company_code")) in WATCH]
        withx = [d for d in mine if d.get("url_xbrl")]
        print(f"== {day}: 開示{len(items)}件 / 決算短信{len(tan)}件 / うちウォッチ{len(mine)}件 / XBRLのURLあり{len(withx)}件")
        if items and day == DAYS[0]:
            print("  項目のキー:", sorted(items[0].keys()))
            print("  例:", json.dumps({k: (str(v)[:80]) for k, v in (mine or tan)[0].items()}, ensure_ascii=False))
        annual = [d for d in tan if d.get("url_xbrl") and re.search(r"(8|9|10|11)月期\s*決算短信", unescape(d.get("title") or "").translate(str.maketrans("０１２３４５６７８９", "0123456789")))]
        print(f"  通期(8〜11月期)の決算短信: {len(annual)}件")
        for d in (annual[:2] if day != DAYS[0] else annual[:3]) + (withx[:1] if day == DAYS[-1] else []):
            code, title, url = code4(d["company_code"]), d["title"], d["url_xbrl"]
            blob = get(url)
            print(f"-- {code} {d.get('company_name')} | {title[:50]} | {url}")
            if not blob:
                continue
            try:
                z = zipfile.ZipFile(io.BytesIO(blob))
            except Exception as e:   # noqa: BLE001
                print("  zipではない", repr(e)[:100], blob[:60]); continue
            names = z.namelist()
            sums = [n for n in names if "Summary" in n and n.endswith((".htm", ".html", ".xbrl"))]
            print("  ファイル数", len(names), "Summary:", sums[:4])
            for n in sums:
                if not n.endswith((".htm", ".html")):
                    continue
                htm = z.read(n).decode("utf-8", "ignore")
                fs = facts(htm)
                print(f"  {n}: 配当の事実 {len(fs)}件")
                for f in [x for x in fs if x[3] not in ("", "-")][:30]:
                    print("    ", f)
                shown += 1
                break
    print("完了。XBRLを開けた件数:", shown)


main()
