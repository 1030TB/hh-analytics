#!/usr/bin/env python3
"""HH Analytics — анализ рынка IT-вакансий по данным Elasticsearch.

Инструмент строит набор аналитических отчётов по индексу вакансий
(проект «Исследование IT-вакансий на рынке труда») и формирует
HTML-отчёт с графиками.
"""
import argparse
import json
import os
import urllib.request
from PIL import Image, ImageDraw, ImageFont

FONT = r"C:\Windows\Fonts\arial.ttf"
FONTB = r"C:\Windows\Fonts\arialbd.ttf"
BG = "white"
CITY = (76, 120, 168)
ACCENT = (228, 87, 86)
GREEN = (84, 162, 75)
ORANGE = (245, 133, 24)
PALETTE = [(76, 120, 168), (228, 87, 86), (84, 162, 75), (245, 133, 24),
           (114, 88, 156), (226, 143, 158), (150, 150, 150), (180, 200, 120)]


def font(size, bold=False):
    return ImageFont.truetype(FONTB if bold else FONT, size)


def es(base, index, body):
    req = urllib.request.Request(
        f"{base}/{index}/_search",
        data=json.dumps(body).encode("utf-8"),
        headers={"Content-Type": "application/json"},
        method="POST",
    )
    with urllib.request.urlopen(req, timeout=120) as r:
        return json.loads(r.read().decode("utf-8"))


def bar_chart(path, title, labels, values, ylabel, color=CITY, horizontal=False):
    W, H = 1300, 760
    img = Image.new("RGB", (W, H), BG)
    d = ImageDraw.Draw(img)
    d.text((W // 2, 22), title, font=font(28, True), fill="#222", anchor="ma")
    left = 340 if horizontal else 110
    right, top, bottom = 1260, 110, 640
    maxv = max(values) if values else 1
    maxv = maxv * 1.15 if maxv else 1
    for k in range(6):
        y = bottom - (bottom - top) * k / 5
        d.line([(left, y), (right, y)], fill="#e6e6e6", width=1)
        d.text((left - 10, y), f"{int(round(maxv * k / 5)):,}".replace(",", " "),
               font=font(16), fill="#444", anchor="rm")

    n = len(labels)
    if horizontal:
        step = (bottom - top) / max(1, n)
        for i, (lab, val) in enumerate(zip(labels, values)):
            y = top + step * i + step * 0.15
            w = (right - left) * val / maxv
            d.rectangle([left, y, left + w, y + step * 0.6], fill=color)
            d.text((left + w + 8, y + step * 0.3), f"{val:,}".replace(",", " "),
                   font=font(16), fill="#222", anchor="lm")
            d.text((left - 10, y + step * 0.3), lab[:26], font=font(16),
                   fill="#222", anchor="rm")
    else:
        step = (right - left) / max(1, n)
        for i, (lab, val) in enumerate(zip(labels, values)):
            x = left + step * i + step * 0.15
            h = (bottom - top) * val / maxv
            d.rectangle([x, bottom - h, x + step * 0.7, bottom], fill=color)
            d.text((x + step * 0.35, bottom - h - 8), f"{val:,}".replace(",", " "),
                   font=font(15), fill="#222", anchor="mb")
            d.text((x + step * 0.35, bottom + 10), lab[:18], font=font(15),
                   fill="#222", anchor="mt")
    img.save(path)


def line_chart(path, title, labels, values, ylabel):
    W, H = 1300, 700
    img = Image.new("RGB", (W, H), BG)
    d = ImageDraw.Draw(img)
    d.text((W // 2, 22), title, font=font(28, True), fill="#222", anchor="ma")
    left, right, top, bottom = 120, 1240, 105, 590
    maxv = max(values) * 1.15 if values else 1
    for k in range(6):
        y = bottom - (bottom - top) * k / 5
        d.line([(left, y), (right, y)], fill="#e6e6e6", width=1)
        d.text((left - 10, y), f"{int(maxv * k / 5):,}".replace(",", " "),
               font=font(16), fill="#444", anchor="rm")

    n = max(1, len(labels) - 1)
    pts = []
    for i, v in enumerate(values):
        x = left + (right - left) * i / n
        y = bottom - (bottom - top) * v / maxv
        pts.append((x, y))
    if len(pts) > 1:
        d.line(pts, fill=CITY, width=4)
    for (x, y), lab in zip(pts, labels):
        d.ellipse([x - 6, y - 6, x + 6, y + 6], fill=ACCENT)
        d.text((x, bottom + 12), lab, font=font(16), fill="#222", anchor="ma")
    img.save(path)


def pie_chart(path, title, labels, values):
    W, H = 1300, 760
    img = Image.new("RGB", (W, H), BG)
    d = ImageDraw.Draw(img)
    d.text((W // 2, 22), title, font=font(28, True), fill="#222", anchor="ma")
    total = sum(values) or 1
    box = [130, 120, 730, 720]
    start = -90
    for i, (lab, val) in enumerate(zip(labels, values)):
        end = start + 360 * val / total
        d.pieslice(box, start=start, end=end, fill=PALETTE[i % len(PALETTE)],
                   outline="white")
        start = end
    y = 150
    for i, (lab, val) in enumerate(zip(labels, values)):
        d.rectangle([800, y, 830, y + 24], fill=PALETTE[i % len(PALETTE)])
        d.text((845, y), f"{lab} — {val:,} ({100 * val / total:.1f}%)".replace(",", " "),
               font=font(19), fill="#222", anchor="lm")
        y += 44
    img.save(path)


def agg_terms(res, name="t"):
    return [(b["key"], b["doc_count"]) for b in res["aggregations"][name]["buckets"]]


def main():
    ap = argparse.ArgumentParser(description="HH Analytics — анализ IT-вакансий")
    ap.add_argument("--es", default="http://localhost:9200", help="URL Elasticsearch")
    ap.add_argument("--index", default="vacancyidx", help="имя индекса")
    ap.add_argument("--out", default="report", help="каталог для отчёта")
    args = ap.parse_args()

    os.makedirs(os.path.join(args.out, "charts"), exist_ok=True)
    charts = os.path.join(args.out, "charts")
    base = args.es.rstrip("/")
    idx = args.index

    total = es(base, idx, {"track_total_hits": True, "size": 0})["hits"]["total"]["value"]

    by_year = es(base, idx, {"size": 0, "aggs": {"t": {"date_histogram": {
        "field": "published_at", "calendar_interval": "year", "min_doc_count": 1}}}})
    years = [(b["key_as_string"][:4], b["doc_count"])
             for b in by_year["aggregations"]["t"]["buckets"]]

    cities = agg_terms(es(base, idx, {"size": 0, "aggs": {"t": {"terms": {
        "field": "address.city.keyword", "size": 10}}}}))
    langs = agg_terms(es(base, idx, {"size": 0, "aggs": {"t": {"terms": {
        "field": "language.keyword", "size": 10, "exclude": "null"}}}}))
    exp = agg_terms(es(base, idx, {"size": 0, "aggs": {"t": {"terms": {
        "field": "experience.name.keyword", "size": 6}}}}))
    employers = agg_terms(es(base, idx, {"size": 0, "aggs": {"t": {"terms": {
        "field": "employer.name.keyword", "size": 10}}}}))
    schedule = agg_terms(es(base, idx, {"size": 0, "aggs": {"t": {"terms": {
        "field": "schedule.name.keyword", "size": 6}}}}))
    currency = agg_terms(es(base, idx, {"size": 0, "aggs": {"t": {"terms": {
        "field": "salary.currency.keyword", "size": 6}}}}))

    sal_lang = es(base, idx, {"size": 0, "query": {"bool": {"filter": [
        {"term": {"salary.currency.keyword": "RUR"}}, {"exists": {"field": "salary.from"}}]}},
        "aggs": {"t": {"terms": {"field": "language.keyword", "size": 8, "exclude": "null"},
                       "aggs": {"m": {"percentiles": {"field": "salary.from",
                                                      "percents": [50]}}}}}})
    salary_by_lang = [(b["key"], int(b["m"]["values"]["50.0"]), b["doc_count"])
                      for b in sal_lang["aggregations"]["t"]["buckets"]
                      if b["m"]["values"]["50.0"] is not None]

    sal_city = es(base, idx, {"size": 0, "query": {"bool": {"filter": [
        {"term": {"salary.currency.keyword": "RUR"}}, {"exists": {"field": "salary.from"}}]}},
        "aggs": {"t": {"terms": {"field": "address.city.keyword", "size": 8},
                       "aggs": {"a": {"avg": {"field": "salary.from"}}}}}})
    salary_by_city = [(b["key"], int(b["a"]["value"])) for b in
                      sal_city["aggregations"]["t"]["buckets"]
                      if b["a"]["value"] is not None]

    skills = ["Java", "Python", "SQL", "Docker", "Kubernetes", "Git", "Linux",
              "PostgreSQL", "REST", "Spring"]
    skill_counts = []
    for s in skills:
        r = es(base, idx, {"track_total_hits": True, "size": 0,
                           "query": {"match_phrase": {"description": s}}})
        skill_counts.append((s, r["hits"]["total"]["value"]))

    monthly = es(base, idx, {"size": 0, "aggs": {"t": {"date_histogram": {
        "field": "published_at", "calendar_interval": "month", "min_doc_count": 1}}}})
    months = [(b["key_as_string"][:7], b["doc_count"])
              for b in monthly["aggregations"]["t"]["buckets"]][-24:]

    bar_chart(os.path.join(charts, "cities.png"), "Топ-10 городов по числу вакансий",
              [c[0] for c in cities], [c[1] for c in cities], "Количество вакансий")
    bar_chart(os.path.join(charts, "languages.png"), "Топ-10 языков программирования",
              [c[0] for c in langs], [c[1] for c in langs], "Количество вакансий")
    pie_chart(os.path.join(charts, "experience.png"), "Распределение вакансий по опыту работы",
              [c[0] for c in exp], [c[1] for c in exp])
    bar_chart(os.path.join(charts, "employers.png"), "Топ-10 работодателей",
              [c[0] for c in employers], [c[1] for c in employers],
              "Количество вакансий", ORANGE, horizontal=True)
    bar_chart(os.path.join(charts, "salary_lang.png"),
              "Медианная зарплата по языкам программирования (RUR)",
              [c[0] for c in salary_by_lang], [c[1] for c in salary_by_lang],
              "Медианная зарплата, руб.", GREEN)
    bar_chart(os.path.join(charts, "salary_city.png"),
              "Средняя зарплата по городам (RUR)",
              [c[0] for c in salary_by_city], [c[1] for c in salary_by_city],
              "Средняя зарплата, руб.", ACCENT)
    bar_chart(os.path.join(charts, "skills.png"),
              "Частота упоминания технологий в описаниях вакансий",
              [c[0] for c in skill_counts], [c[1] for c in skill_counts],
              "Количество вакансий", (114, 88, 156), horizontal=True)
    line_chart(os.path.join(charts, "years.png"), "Динамика числа вакансий по годам",
               [y[0] for y in years], [y[1] for y in years], "Количество вакансий")
    line_chart(os.path.join(charts, "months.png"),
               "Динамика числа вакансий по месяцам (последние 24 месяца)",
               [m[0] for m in months], [m[1] for m in months], "Количество вакансий")

    results = {
        "total": total, "years": years, "cities": cities, "languages": langs,
        "experience": exp, "employers": employers, "schedule": schedule,
        "currency": currency, "salary_by_language": salary_by_lang,
        "salary_by_city": salary_by_city, "skills": skill_counts, "months": months,
    }
    with open(os.path.join(args.out, "results.json"), "w", encoding="utf-8") as f:
        json.dump(results, f, ensure_ascii=False, indent=2)

    def table(rows, head):
        return "<table><tr>" + "".join(f"<th>{h}</th>" for h in head) + "</tr>" + "".join(
            "<tr>" + "".join(f"<td>{c}</td>" for c in row) + "</tr>" for row in rows) + "</table>"

    html = f"""<!DOCTYPE html><html lang="ru"><head><meta charset="utf-8">
<title>Аналитика рынка IT-вакансий</title>
<style>body{{font-family:Arial,sans-serif;margin:40px;color:#222}}
h1{{color:#2c3e50}} h2{{margin-top:40px;border-bottom:2px solid #eee;padding-bottom:6px}}
table{{border-collapse:collapse;margin:12px 0}} td,th{{border:1px solid #ddd;padding:6px 12px}}
th{{background:#f4f6f8}} img{{max-width:100%;border:1px solid #eee;margin:10px 0}}
.meta{{color:#666}}</style></head><body>
<h1>Аналитика рынка IT-вакансий</h1>
<p class="meta">Источник данных: Elasticsearch, индекс {idx}. Всего документов: {total:,}.</p>
<h2>Динамика по годам</h2><img src="charts/years.png">{table(years, ["Год", "Вакансий"])}
<h2>Динамика по месяцам</h2><img src="charts/months.png">
<h2>География</h2><img src="charts/cities.png">{table(cities, ["Город", "Вакансий"])}
<h2>Языки программирования</h2><img src="charts/languages.png">{table(langs, ["Язык", "Вакансий"])}
<h2>Опыт работы</h2><img src="charts/experience.png">{table(exp, ["Опыт", "Вакансий"])}
<h2>Работодатели</h2><img src="charts/employers.png">{table(employers, ["Работодатель", "Вакансий"])}
<h2>Зарплаты по языкам</h2><img src="charts/salary_lang.png">
{table([[a, f"{b:,}".replace(",", " "), c] for a, b, c in salary_by_lang], ["Язык", "Медиана, руб.", "Вакансий"])}
<h2>Зарплаты по городам</h2><img src="charts/salary_city.png">
{table([[a, f"{b:,}".replace(",", " ")] for a, b in salary_by_city], ["Город", "Средняя, руб."])}
<h2>Технологии в описаниях</h2><img src="charts/skills.png">{table(skill_counts, ["Технология", "Вакансий"])}
</body></html>"""
    with open(os.path.join(args.out, "report.html"), "w", encoding="utf-8") as f:
        f.write(html)

    print(json.dumps({"total": total, "out": args.out}, ensure_ascii=False))


if __name__ == "__main__":
    main()
