#!/usr/bin/env python3
"""
Сборщик сайта еон.рус.

Содержание страниц лежит в content/*.json, вёрстка — здесь.
Сборка кладёт готовую статику в dist/.

Запуск:  python3 build.py
"""
import hashlib, json, html, pathlib, re, shutil, sys
import unified
import public_projects

from seo import canonical_link, og_meta, origin, page_lastmod, page_url, sitemap_xml

ROOT = pathlib.Path(__file__).parent
CONTENT = ROOT / "content"
ASSETS = ROOT / "assets"
DIST = ROOT / "dist"

# ─────────────────────────────── утилиты ───────────────────────────────

def e(s):
    """Экранирование текста. Данные из content/ — это текст, не разметка."""
    return html.escape(str(s), quote=True)

def raw(s):
    """Поля, которым разрешена разметка: только &nbsp;, <br> и <em>."""
    return str(s)

def attr(d, k, default=""):
    return e(d.get(k, default))

def cls(*parts):
    return " ".join(p for p in parts if p)


# ─────────────────────────────── блоки ───────────────────────────────
# Каждый блок — словарь с полем "type". Ниже рендер каждого типа.
# Новый тип блока добавляется сюда и становится доступен всем страницам.

def b_hero(b):
    if b.get("tabs") or b.get("items"):
        # Первый экран в формате модельного ряда (решение Ирины 29.10.2026):
        # слева заголовок, лид и карточки по две, справа вкладки линейки,
        # фото и паспорт — те же классы lu-*, чтобы страницы линейки совпадали.
        aside = _tabs(b) + _shot(b.get("image"), eager=True) + (_plate(b["plate"]) if b.get("plate") else "")
        карточки = "".join(_card(c) for c in b.get("items", []))
        i = f' id="{attr(b, "id")}"' if b.get("id") else ""
        return f"""<section{_pad(b)}{i}>
  <div class="wrap"><div class="lu-top">
    <div class="lu-main">
      <div class="eyebrow">{e(b["eyebrow"])}</div>
      <h1>{raw(b["h1"])}{f' <span class="q">{raw(b["h1q"])}</span>' if b.get("h1q") else ''}</h1>
      <p class="lede">{raw(b["lede"])}</p>
      {f'<h2 class="vh">{raw(b["h2"])}</h2>' if b.get("h2") else ""}
      <div class="grid g2">{карточки}</div>
      {f'<p class="lede lu-after">{raw(b["lede2"])}</p>' if b.get("lede2") else ""}
    </div>
    <aside class="lu-aside">{aside}</aside>
  </div></div>
</section>"""
    cta = "".join(
        f'<a class="pill{" ghost" if c.get("ghost") else ""}" href="{attr(c,"href")}">{e(c["label"])}</a>'
        for c in b.get("cta", [])
    )
    plate = _shot(b.get("image"), eager=True) + (_plate(b["plate"]) if b.get("plate") else "")
    plate = f'<div>{plate}</div>' if plate else ""
    i = f' id="{attr(b, "id")}"' if b.get("id") else ""
    return f"""<section class="hero"{i}>
  <div class="wrap hero-grid">
    <div>
      <div class="eyebrow">{e(b["eyebrow"])}</div>
      <h1>{raw(b["h1"])}{f' <span class="q">{raw(b["h1q"])}</span>' if b.get("h1q") else ''}</h1>
      <p class="lede">{raw(b["lede"])}</p>
      <div class="cta">{cta}</div>
    </div>
    {plate}
  </div>
</section>"""


def b_figs(b):
    n = len(b["items"])
    items = "".join(
        f'<div class="fig"><b>{e(i["value"])}</b><small>{e(i["label"])}</small></div>'
        for i in b["items"]
    )
    extra = " f3" if n == 3 else ""
    return f"""<section{_pad(b)}>
  <div class="wrap">{_head(b)}<div class="figs{extra}">{items}</div></div>
</section>"""


def _card(c):
    parts = []
    if c.get("chip"):
        parts.append(f'<span class="chip{" calc" if c.get("chip_accent") else ""}">{e(c["chip"])}</span>')
    if c.get("image"):
        parts.append(_shot(c["image"]))
    parts.append(f'<h3>{e(c["title"])}</h3><div class="rule"></div>')
    if c.get("text"):
        parts.append(f'<p>{raw(c["text"])}</p>')
    if c.get("spec"):
        parts.append(f'<div class="spec">{raw(c["spec"])}</div>')
    if c.get("link"):
        parts.append(f'<a class="more" href="{attr(c["link"],"href")}">{e(c["link"]["label"])} <span>&rarr;</span></a>')
    return f'<div class="{cls("card", c.get("fill") and "fill-" + c["fill"])}">{"".join(parts)}</div>'


def b_cards(b):
    g = {2: "g2", 3: "g3", 4: "g4"}.get(b.get("cols", len(b["items"])), "g3")
    out = [_card(c) for c in b["items"]]
    return f'<section{_pad(b)}><div class="wrap">{_head(b)}<div class="grid {g}">{"".join(out)}</div></div></section>'


def b_points(b):
    items = "".join(f'<li><b>{e(i["term"])}</b><span>{raw(i["text"])}</span></li>' for i in b["items"])
    return f'<section{_pad(b)}><div class="wrap">{_head(b)}<ul class="points">{items}</ul></div></section>'


def b_steps(b):
    items = "".join(
        f'<div class="step"><div class="n">{i+1:02d}</div><h3>{e(s["title"])}</h3><p>{raw(s["text"])}</p></div>'
        for i, s in enumerate(b["items"])
    )
    return f'<section{_pad(b)}><div class="wrap">{_head(b)}<div class="steps">{items}</div></div></section>'


def b_cases(b):
    """Карточки внедрений. С полем «шаг» показывает первые N, остальные
    открываются кнопкой — на той же странице, без перезагрузки.

    Скрытые карточки остаются в разметке: поисковик их видит, а посетитель
    не получает страницу в сотню экранов.
    """
    шаг = b.get("шаг")
    items = []
    for n, c in enumerate(b["items"]):
        скрыта = " hidden" if шаг and n >= шаг else ""
        items.append(
            f'<div class="case"{скрыта}>{_shot(c.get("image"))}<div class="meta">{e(c["meta"])}</div>'
            f'<h3>{e(c["title"])}</h3><p>{raw(c["text"])}</p></div>'
        )
    сетка_id = f'{b.get("id", "cases")}-grid'
    кнопка = ""
    осталось = len(b["items"]) - (шаг or len(b["items"]))
    if осталось > 0:
        показать = min(шаг, осталось)
        кнопка = (f'<div class="more-wrap"><button class="pill ghost" type="button" '
                  f'data-more="{сетка_id}">Показать ещё {показать} '
                  f'<span class="more-left">из {осталось}</span></button></div>')
    return (f'<section{_pad(b)}><div class="wrap">{_head(b)}'
            f'<div class="grid g3" id="{сетка_id}" data-step="{шаг or 0}">{"".join(items)}</div>'
            f'{кнопка}</div></section>')


def b_plates(b):
    body = "".join(_plate(p) if p.get("rows") is not None else _plate_card(p) for p in b["items"])
    return f'<section{_pad(b)}><div class="wrap">{_head(b)}<div class="grid g2">{body}</div></div></section>'


def b_doc(b):
    """Длинный юридический текст: разделы с заголовками и абзацами.

    Нужен для оферты и политики: ни карточки, ни таблички для договора
    не годятся, а резать его на блоки — значит потерять нумерацию пунктов.
    """
    out = []
    if b.get("meta"):
        out.append(f'<p class="doc-meta">{raw(b["meta"])}</p>')
    for sec in b.get("sections", []):
        if sec.get("h"):
            out.append(f'<h3>{e(sec["h"])}</h3>')
        for p in sec.get("items", []):
            out.append(f'<p>{raw(p)}</p>')
    return (f'<section{_pad(b)}><div class="wrap">{_head(b)}'
            f'<div class="doc">{"".join(out)}</div></div></section>')


def b_calcgen(b):
    """Калькулятор «генератор или накопитель».

    Единственный интерактивный блок на сайте. Арифметика открыта
    и расписана на странице: читатель должен иметь возможность
    проверить нас, а не поверить на слово.
    """
    fields = "".join(
        f'<label for="{attr(f,"id")}">{e(f["label"])}'
        f'<input id="{attr(f,"id")}" type="number" inputmode="decimal" '
        f'value="{attr(f,"value")}" step="{attr(f,"step")}" min="0">'
        f'<small>{e(f.get("hint",""))}</small></label>'
        for f in b["fields"]
    )
    data = "".join(f' data-{k}="{attr(b["consts"], k)}"' for k in b["consts"])
    return f"""<section{_pad(b)}><div class="wrap">{_head(b)}
  <div class="calcgen" id="calcgen"{data}>
    <div class="cg-in">{fields}</div>
    <div class="cg-out">
      <div class="cg-card"><small>Генератор</small><b id="cg-gen">—</b><span>за киловатт-час</span></div>
      <div class="cg-card accent"><small>Накопитель</small><b id="cg-sto">—</b><span>за киловатт-час</span></div>
      <div class="cg-card"><small>Разница</small><b id="cg-ratio">—</b><span>во столько раз дороже генератор</span></div>
    </div>
    <p class="cg-note" id="cg-note"></p>
    <p class="cg-detail" id="cg-detail"></p>
  </div>
</div></section>"""


def b_faq(b):
    items = "".join(
        f'<details><summary>{e(q["q"])}</summary><p>{raw(q["a"])}</p></details>'
        for q in b["items"]
    )
    return f'<section{_pad(b)}><div class="wrap">{_head(b)}<div class="faq">{items}</div></div></section>'


def b_circuit(b):
    sym = {
        "saw": '<svg width="74" height="16" viewBox="0 0 74 16"><path d="M0 8h16l4-6 8 12 8-12 8 12 4-6h26" fill="none" stroke="currentColor" stroke-width="1"/></svg>',
        "cap": '<svg width="34" height="16" viewBox="0 0 34 16"><path d="M0 8h14M20 8h14" stroke="currentColor" stroke-width="1" fill="none"/><path d="M14 1v14M20 1v14" stroke="currentColor" stroke-width="1"/></svg>',
        "dot": '<svg width="24" height="16" viewBox="0 0 24 16"><path d="M0 8h7M17 8h7" stroke="currentColor" stroke-width="1"/><circle cx="12" cy="8" r="4" fill="none" stroke="currentColor" stroke-width="1"/></svg>',
    }
    parts = ["<i></i>"]
    for k in b.get("symbols", ["saw", "cap", "dot"]):
        parts.append(sym[k])
        parts.append("<i></i>")
    return f'<div class="wrap"><div class="circuit" aria-hidden="true">{"".join(parts)}</div></div>'


def b_form(b, site=None):
    """Форма заявки.

    Единственное место на сайте, где посетитель становится заказчиком.
    Поведением управляет assets/form.js; сюда попадают только адреса:
    куда отправлять (form_endpoint из site.json — пусто значит «макет»)
    и запасной путь, почта с телефоном, если отправка не удалась.
    """
    site = site or {}
    b = dict(b); b.setdefault("id", "form")
    ep = attr(site, "form_endpoint")
    data = (f' data-endpoint="{ep}" data-email="{attr(site, "email")}"'
            f' data-tel="{attr(site, "phone_tel")}"'
            f' data-tel-label="{attr(site, "phone")}"')
    return f"""<section{_pad(b, attr_only=True)}>
  <div class="wrap">{_head(b)}
    <form class="form" id="zayavka" novalidate{data}>
      <div><label for="f-name">Имя</label><input id="f-name" name="name" autocomplete="name" aria-required="true" placeholder="Как к вам обращаться"></div>
      <div><label for="f-tel">Телефон</label><input id="f-tel" name="tel" inputmode="tel" autocomplete="tel" placeholder="+7"></div>
      <div class="full"><label for="f-mail">Электронная почта</label><input id="f-mail" name="email" type="email" autocomplete="email" placeholder="для спецификации"></div>
      <div class="full"><label for="f-task">Задача</label><textarea id="f-task" name="task" placeholder="{attr(b,'placeholder')}"></textarea></div>
      <div class="hp" aria-hidden="true"><label>Не заполняйте это поле<input name="website" tabindex="-1" autocomplete="off"></label></div>
      <div class="full agree"><input id="f-ok" name="agree" type="checkbox" aria-required="true"><label for="f-ok">Согласен на <a href="legal.html#consent">обработку персональных данных</a></label></div>
      <div class="full" style="display:flex; gap:16px; align-items:center; flex-wrap:wrap">
        <button class="pill" type="submit">Отправить заявку</button>
      </div>
      <p class="form-status" id="form-status" role="status"></p>
    </form>
  </div>
</section>"""


def b_table(b):
    """Каталожная таблица: колонки из columns, строки — в groups[].rows или прямо в rows.

    Настоящий <table>, чтобы таблица оставалась таблицей для экранных читалок:
    первая колонка — заголовок строки, заголовок группы — строка <th> в начале
    своего <tbody>. Узкий экран прокручивает таблицу внутри .tbl, а не страницу.
    """
    cols = b["columns"]

    def c(col):
        k = cls("r" if col.get("align") == "right" else "", "m" if col.get("mono") else "")
        return f' class="{k}"' if k else ""

    def cell(row, n, col):
        v = row.get(col["key"])
        v = "" if v is None else v
        if n == 0:
            return f'<th scope="row"{c(col)}>{e(v)}</th>'
        return f'<td{c(col)}>{e(v)}</td>'

    head = "".join(f'<th scope="col"{c(col)}>{e(col["label"])}</th>' for col in cols)
    groups = b["groups"] if b.get("groups") else [{"rows": b["rows"]}]
    body = []
    for g in groups:
        title = (f'<tr class="tbl-group"><th colspan="{len(cols)}" scope="rowgroup">{e(g["title"])}</th></tr>'
                 if g.get("title") else "")
        rows = "".join(f'<tr>{"".join(cell(r, n, col) for n, col in enumerate(cols))}</tr>' for r in g["rows"])
        body.append(f"<tbody>{title}{rows}</tbody>")
    # Подпись области прокрутки для читалок: заголовок раздела без разметки.
    label = " ".join(str(b.get(k, "")) for k in ("h2", "h2q")).strip() or b.get("eyebrow") or "Таблица"
    label = e(" ".join(html.unescape(re.sub(r"<[^>]*>", " ", label)).split()))
    return (f'<section{_pad(b)}><div class="wrap">{_head(b)}'
            f'<div class="tbl" role="region" aria-label="{label}" tabindex="0">'
            f'<table><thead><tr>{head}</tr></thead>{"".join(body)}</table></div></div></section>')


def b_subnav(b, slug):
    """Полоса подразделов: где посетитель сейчас и куда ещё может уйти.

    Живёт под шапкой, отдельно от кнопок первого экрана. Подпись слева —
    ссылка на страницу раздела: она же объясняет, куда ведут остальные
    ссылки. Без неё «Хранитель» в полосе не отличить от «Хранителя»
    в шапке, который ведёт на страницу товара, а не на внедрения.
    """
    items = []
    for i in b["items"]:
        cur = ' aria-current="page"' if i.get("href") == slug + ".html" else ""
        items.append(f'<li><a href="{attr(i, "href")}"{cur}>{e(i["label"])}</a></li>')
    return f"""<nav class="subnav" aria-label="{attr(b, "label", "Навигация по разделу")}">
  <div class="wrap">
    <a class="subnav-t" href="{attr(b, "href")}">{e(b["title"])}</a>
    <ul>{"".join(items)}</ul>
  </div>
</nav>"""


def _tabs(b):
    """Кнопки навигации по линейке над фото в правой колонке."""
    if not b.get("tabs"):
        return ""
    return ('<nav class="lu-tabs" aria-label="Навигация по линейке">' + "".join(
        f'<a href="{attr(t, "href")}"' + (' aria-current="page"' if t.get("current") else "")
        + f'>{e(t["label"])}</a>' for t in b["tabs"]) + "</nav>")


def b_lineup(b):
    """Модельный ряд: подбор, карточки и сравнение выбранного.

    Таблица как витрина отвечает на вопрос «какие бывают», а покупатель
    приходит с вопросом «какая мне». Поэтому сверху фильтры, в середине
    карточки с местом под фото, а таблица остаётся — но как инструмент
    сравнения того, что покупатель отобрал сам.

    Фильтры честные: это настоящие графы ТТХ, а не придуманные нами
    категории нагрузки. Подписи поясняют, что стоит за цифрой.
    """
    фильтры = "".join(
        f'<div class="lf"><span class="lf-t">{e(f["label"])}</span><div class="lf-b">' +
        "".join(
            f'<button type="button" class="chip-b{" on" if n == 0 else ""}" '
            f'data-key="{attr(f, "key")}" data-val="{attr(o, "value")}">{e(o["label"])}</button>'
            for n, o in enumerate(f["options"])
        ) + '</div></div>'
        for f in b["filters"]
    )
    карточки = []
    for i in b["items"]:
        данные = "".join(f' data-{k}="{e(str(v))}"' for k, v in i.get("data", {}).items())
        строки = "".join(
            f'<div class="ls-r"><span>{e(s["k"])}</span><b>{raw(s["v"])}</b></div>'
            for s in i["specs"]
        )
        карточки.append(
            f'<article class="lcard"{данные}>{_shot(i.get("image"))}'
            f'<h3>{e(i["title"])}</h3><div class="rule"></div>'
            f'<div class="ls">{строки}</div>'
            f'<label class="lcmp"><input type="checkbox" value="{attr(i, "title")}"> '
            f'<span>в сравнение</span></label></article>'
        )
    фильтры = f'<div class="lfilters">{фильтры}<button type="button" class="lf-reset" hidden>Сбросить</button></div>'
    lid = attr(b, "id", "lineup")
    счёт = f'<p class="lcount" id="{lid}-grid" aria-live="polite"></p>'
    if b.get("h1"):
        # Страница начинается сразу с подбора (решение Ирины 29.10.2026): слева заголовок,
        # фильтры и карточки по две, справа колонка с общим фото, табличкой и описанием
        # линейки — она остаётся рядом, пока посетитель листает карточки.
        # Навигация по линейке — над фото в правой колонке, а не отдельной
        # полосой под шапкой: указание Ирины от 29.10.2026, экономит экран.
        aside = _tabs(b) + _shot(b.get("image"), eager=True) + (_plate(b["plate"]) if b.get("plate") else "")
        if b.get("note"):
            aside += f'<p class="lu-note">{raw(b["note"])}</p>'
        go = (f'<a class="pill" href="#{lid}-grid">{e(b["go"])}</a>' if b.get("go") else "")
        тело = f"""<div class="lu-top">
      <div class="lu-main">
        <div class="lu-title"><h1>{raw(b["h1"])}</h1><h2>{raw(b["h2"])}</h2></div>
        <p class="lede">{raw(b["lede"])}</p>
        {фильтры}
        <div class="cta">{go}</div>
        {счёт}
        <div class="grid g2 lgrid">{"".join(карточки)}</div>
      </div>
      <aside class="lu-aside">{aside}</aside>
    </div>"""
    else:
        тело = _head(b) + фильтры + счёт + f'<div class="grid g3 lgrid">{"".join(карточки)}</div>'
    return f"""<section{_pad(b)} id="{lid}">
  <div class="wrap">{тело}
    <div class="lcmp-bar" hidden>
      <div class="wrap">
        <span class="lcmp-n"></span>
        <button type="button" class="pill" data-cmp-show>Сравнить</button>
        <button type="button" class="pill ghost" data-cmp-clear>Очистить</button>
      </div>
    </div>
    <div class="lcmp-out" hidden></div>
  </div>
</section>"""


def b_strip(b):
    """Полоса документов с прокруткой вбок, как на лендинге хранитель.рус.

    Решение Ирины 29.10.2026: сертификатов десять, сеткой по четыре они
    занимали три экрана. В полосе видно пять-шесть сканов, остальные —
    прокруткой или стрелками. Скан целиком открывается щелчком по нему,
    подпись «Открыть скан» не нужна.
    """
    sid = f'{attr(b, "id", "strip")}-row'
    items = "".join(
        f'<a class="strip-i" href="{attr(i["image"], "src")}" target="_blank" rel="noopener">'
        f'{_shot(i["image"])}<span>{e(i["title"])}</span></a>'
        for i in b["items"]
    )
    nav = (f'<div class="strip-nav"><button type="button" class="strip-b" data-strip="{sid}" data-dir="-1" '
           f'aria-label="Назад">&larr;</button><button type="button" class="strip-b" data-strip="{sid}" '
           f'data-dir="1" aria-label="Вперёд">&rarr;</button></div>')
    return (f'<section{_pad(b)}><div class="wrap">{_head(b)}{nav}'
            f'<div class="strip" id="{sid}" tabindex="0">{items}</div></div></section>')


BLOCKS = {
    "hero": b_hero, "figs": b_figs, "cards": b_cards, "points": b_points,
    "steps": b_steps, "cases": b_cases, "plates": b_plates, "doc": b_doc, "calcgen": b_calcgen,
    "faq": b_faq,
    "circuit": b_circuit, "form": b_form, "table": b_table, "subnav": b_subnav,
    "lineup": b_lineup, "strip": b_strip,
}

# ───────────────────────── вспомогательная вёрстка ─────────────────────────

def _pad(b, attr_only=False):
    """Атрибуты раздела: якорь, тёмная подложка, снятый верхний отступ."""
    i = f' id="{attr(b, "id")}"' if b.get("id") else ""
    s = ' style="padding-top:0"' if b.get("tight") else ""
    if b.get("dark") and not attr_only:
        return f'{i} class="dark"{s}'
    return f'{i}{s}'


def _head(b):
    # strip(): поле из одних пробелов — это «заголовка нет», а не заголовок
    # из пробела. Раньше такой h2 рисовался пустым <h2> </h2>: проверка данных
    # считала, что заголовка нет, а в разметке он был.
    def f(k):
        v = b.get(k)
        return v if isinstance(v, str) and v.strip() else None

    if not f("eyebrow") and not f("h2"):
        return ""
    if not f("h2"):
        return f'<div class="eyebrow">{e(b["eyebrow"])}</div>' if f("eyebrow") else ""
    q = f' <span class="q">{raw(b["h2q"])}</span>' if f("h2q") else ""
    lede = f'<p class="lede">{raw(b["lede"])}</p>' if f("lede") else ""
    eb = f'<div class="eyebrow">{e(b["eyebrow"])}</div>' if f("eyebrow") else "<div></div>"
    return f'<div class="head">{eb}<div><h2>{raw(b["h2"])}{q}</h2>{lede}</div></div>'


def _shot(img, eager=False):
    """Изображение или подписанное пустое место под него.

    Поля: src (путь к файлу), alt (альтернативный текст), caption (подпись),
    need (что именно должно быть на снимке — показывается, пока файла нет),
    doc (true — скан документа: лист целиком, без обрезки по рамке).

    eager=True — для снимка первого экрана. Ленивая загрузка откладывает
    картинку до приближения к экрану, и для героя это значит «загрузить
    последней»: главный кадр страницы появлялся бы позже всего.
    """
    if not img:
        return ""
    if img.get("src"):
        load = ('loading="eager" fetchpriority="high"' if eager
                else 'loading="lazy"')
        inner = f'<img src="{attr(img, "src")}" alt="{attr(img, "alt")}" {load}>'
        cls = "shot doc" if img.get("doc") else "shot"
        box = f'<div class="{cls}">{inner}</div>'
    else:
        need = e(img.get("need", "место под изображение"))
        box = f'<div class="shot empty"><span><b>фото</b>{need}</span></div>'
    if img.get("caption"):
        return f'<figure class="shot-wrap">{box}<figcaption>{e(img["caption"])}</figcaption></figure>'
    return box


def _plate(p):
    rows = "".join(
        f'<div class="row"><span class="k">{e(r["k"])}</span><span class="dots"></span>'
        f'<span class="v{" good" if r.get("good") else ""}">{raw(r["v"])}</span></div>'
        for r in p["rows"]
    )
    btn = ""
    if p.get("button"):
        btn = (f'<div style="margin-top:16px"><a class="pill ghost" href="{attr(p["button"],"href")}">'
               f'{e(p["button"]["label"])}</a></div>')
    return f'<div class="plate"><div class="plate-head">{e(p["head"])}</div>{rows}{btn}</div>'


def _plate_card(p):
    btns = "".join(
        f'<a class="pill{" ghost" if c.get("ghost") else ""}" href="{attr(c,"href")}">{e(c["label"])}</a>'
        for c in p.get("cta", [])
    )
    wrap = f'<div style="display:flex; gap:12px; flex-wrap:wrap; margin-top:6px">{btns}</div>' if btns else ""
    return (f'<div class="card" style="justify-content:center"><h3>{e(p["title"])}</h3>'
            f'<div class="rule"></div><p>{raw(p["text"])}</p>{wrap}</div>')


# ─────────────────────────── шапка, подвал, каркас ───────────────────────────

def stamp(name):
    """Короткий отпечаток содержимого файла для адреса.

    Браузер кеширует style.css и скрипты по имени. Пока имя не менялось,
    вернувшийся посетитель видит вчерашние стили, даже если мы их сегодня
    переписали. Отпечаток меняется вместе с содержимым — и только вместе
    с ним, так что кеш работает как задумано, но не врёт.
    """
    f = ASSETS / name
    if not f.exists():
        return name
    h = hashlib.sha1(f.read_bytes()).hexdigest()[:8]
    return f"{name}?v={h}"


def page_title(page):
    """Заголовок вкладки: всегда «Еон. …».

    Указание Ирины от 29.10.2026: во вкладке браузера первым словом
    должно стоять название компании, потом всё остальное. Поэтому
    в content/*.json title пишется без бренда, а «Еон. » добавляется здесь.
    """
    t = page["title"]
    return t if t.startswith("Еон") else f"Еон. {t}"


def logo_defs(site):
    """Контуры логотипа один раз на страницу, в скрытом <symbol>.

    Логотип стоит дважды — в шапке и в подвале, — и раньше оба раза
    выводился целиком: два килобайта одинаковых контуров на каждой странице.
    Теперь контуры объявляются один раз, а оба места ссылаются на них.
    """
    # У знака (первый контур) окошки — это вложенные контуры. В исходнике
    # CorelDRAW у него fill-rule:evenodd; без этого правила окошки
    # заливаются цветом и знак превращается в сплошной круг с прорезью.
    paths = "".join((f'<path fill-rule="evenodd" d="{d}"/>' if i == 0 else f'<path d="{d}"/>')
                    if d.startswith("M") else f'<polygon points="{d}"/>'
                    for i, d in enumerate(site["logo"]))
    return (f'<svg width="0" height="0" style="position:absolute" aria-hidden="true">'
            f'<symbol id="eon-logo" viewBox="{site["logo_viewbox"]}">{paths}</symbol></svg>')


def logo(site):
    # viewBox нужен и здесь: без него у svg нет своих пропорций
    # и width:auto схлопывается. fill задаётся на самом svg —
    # контуры лежат в <symbol>, и селектор .logo path до них не достаёт.
    return (f'<svg class="logo" viewBox="{site["logo_viewbox"]}" role="img" aria-label="ЕОН">'
            f'<use href="#eon-logo"/></svg>')


def header(site, current):
    nav = []
    for item in site["nav"]:
        if item.get("children"):
            subs = []
            for c in item["children"]:
                sub = f'<span class="sub">{e(c["sub"])}</span>' if c.get("sub") else ""
                subs.append(f'<li><a href="{attr(c, "href")}">{e(c["label"])}{sub}</a></li>')
            nav.append(
                f'<li class="drop"><button type="button" aria-haspopup="true">{e(item["label"])}</button>'
                f'<ul>{"".join(subs)}</ul></li>'
            )
        else:
            cur = ' aria-current="page"' if item.get("href") == current else ""
            nav.append(f'<li><a href="{attr(item, "href")}"{cur}>{e(item["label"])}</a></li>')
    return f"""<header class="top">
  <div class="top-in">
    <div class="top-row">
      <a class="brand" href="index.html" aria-label="ЕОН, на главную">{logo(site)}</a>
      <span class="brand-tag">{e(site["tagline"])}</span>
      <ul class="nav" aria-label="Основная навигация">{"".join(nav)}</ul>
      <div class="top-c">
        <a href="mailto:{e(site["email"])}">{e(site["email"])}</a>
        <a href="tel:{e(site["phone_tel"])}">{e(site["phone"])}</a>
      </div>
      <a class="pill" href="{e(site.get("form_href", "#form"))}">{e(site["cta"])}</a>
    </div>
  </div>
</header>"""


def footer(site):
    cols = []
    for col in site["footer"]:
        items = []
        for i in col["items"]:
            if i.get("href"):
                items.append(f'<li><a href="{attr(i, "href")}">{e(i["label"])}</a></li>')
            elif i.get("muted"):
                items.append(f'<li style="color:#7D8795">{e(i["label"])}</li>')
            else:
                items.append(f'<li>{e(i["label"])}</li>')
        extra = ""
        if col.get("head2"):
            sub = "".join(
                f'<li><a href="{attr(i, "href")}">{e(i["label"])}</a></li>' for i in col["items2"]
            )
            extra = f'<h2 style="margin-top:20px">{e(col["head2"])}</h2><ul>{sub}</ul>'
        cols.append(f'<div><h2>{e(col["head"])}</h2><ul>{"".join(items)}</ul>{extra}</div>')
    return f"""<footer>
  <div class="wrap">
    <div class="f-top">
      <div>
        <a class="brand" href="index.html" aria-label="ЕОН">{logo(site)}</a>
        <p class="f-about">{e(site["about"])}</p>
      </div>
      {"".join(cols)}
    </div>
    <div class="f-bot"><span>{e(site["legal"])}</span><span>{e(site["stamp"])}</span></div>
  </div>
</footer>"""


# Прежний обработчик «это макет» жил здесь; теперь всё поведение формы
# в assets/form.js, который подключается только на страницах с формой.
SCRIPT = ""

PAGE = """<!doctype html>
<html lang="ru">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1, viewport-fit=cover">
<meta name="robots" content="noindex, nofollow">
<title>{title}</title>
<meta name="description" content="{descr}">
{seo}
<link rel="icon" href="favicon.ico" sizes="32x32">
<link rel="icon" href="favicon.svg" type="image/svg+xml">
<link rel="apple-touch-icon" href="apple-touch-icon.png">
<link rel="preconnect" href="https://fonts.googleapis.com">
<link rel="preconnect" href="https://fonts.gstatic.com" crossorigin>
<link rel="stylesheet" href="https://fonts.googleapis.com/css2?family=Manrope:wght@400;500;600;700;800&family=IBM+Plex+Mono:wght@400;500;600&display=swap">
<link rel="stylesheet" href="{css}">
</head>
<body>
{logo_defs}
<div class="draft">{draft}</div>
{header}
{body}
{footer}
{script}
</body>
</html>
"""

# ─────────────────────────────── сборка ───────────────────────────────

# Скрипт подключается только на тех страницах, где он нужен:
# калькулятор лежит в отдельном файле и не грузится на остальных
# семнадцати страницах, которым он ни к чему.
BLOCK_SCRIPTS = {"calcgen": "calc-generator.js", "form": "form.js", "cases": "cases-more.js", "lineup": "lineup.js", "strip": "strip.js"}


def render(page, site):
    projects = public_projects.render(page, site)
    if projects is not None:
        return projects
    approved = unified.approved(page, site)
    if approved is not None:
        return approved
    return unified.render_info(page, site, BLOCKS)


def render_legacy(page, site):
    body = []
    needed = []
    for b in page["blocks"]:
        src = BLOCK_SCRIPTS.get(b["type"])
        if src and src not in needed:
            needed.append(src)
    extra_scripts = "".join(f'\n<script src="{stamp(s)}" defer></script>' for s in needed)
    for b in page["blocks"]:
        fn = BLOCKS.get(b["type"])
        if fn is None:
            raise SystemExit(f'{page["slug"]}: неизвестный тип блока "{b["type"]}"')
        if b["type"] == "form":
            body.append(fn(b, site))
        elif b["type"] == "subnav":
            body.append(fn(b, page["slug"]))   # полосе нужно знать, где она стоит
        else:
            body.append(fn(b))
    return PAGE.format(
        title=e(page_title(page)), descr=e(page.get("description", "")),
        css=stamp("style.css"),
        seo=canonical_link(site, page["slug"]) + "\n" + og_meta(page, site, page["slug"]),
        draft=site["draft"], logo_defs=logo_defs(site),
        header=header(site, page["slug"] + ".html"),
        body="\n".join(body), footer=footer(site),
        script=SCRIPT + extra_scripts,
    )


def main():
    site = json.loads((CONTENT / "site.json").read_text(encoding="utf-8"))
    # A clean output prevents removed private/test assets surviving a rebuild.
    if DIST.resolve() != (ROOT.resolve() / 'dist'):
        raise SystemExit('Unexpected build destination')
    if DIST.exists():
        shutil.rmtree(DIST)
    DIST.mkdir(exist_ok=True)
    # Копируем assets/ целиком, вместе с подпапками: фотографии лежат
    # в assets/img/. Плоское копирование падало на первой же папке,
    # и сломал бы сборку тот, кто просто принёс снимок.
    for f in ASSETS.rglob("*"):
        if f.is_dir():
            continue
        dst = DIST / f.relative_to(ASSETS)
        dst.parent.mkdir(parents=True, exist_ok=True)
        shutil.copy2(f, dst)
    for f in (ROOT / 'static').rglob('*'):
        if f.is_file():
            dst = DIST / f.relative_to(ROOT / 'static')
            dst.parent.mkdir(parents=True, exist_ok=True)
            shutil.copy2(f, dst)
    built, entries = [], []
    for src in sorted(CONTENT.glob("*.json")):
        if src.name == "site.json":
            continue
        page = json.loads(src.read_text(encoding="utf-8"))
        page.setdefault("slug", src.stem)
        out = DIST / (page["slug"] + ".html")
        out.write_text(render(page, site), encoding="utf-8")
        entries.append((page_url(site["domain"], page["slug"]), page_lastmod(src)))
        built.append(f'{out.name} — {len(out.read_text(encoding="utf-8")):,} байт')
    (DIST / "sitemap.xml").write_text(sitemap_xml(entries), encoding="utf-8")
    # Закрытость и карта сайта — в одном месте: при выпуске здесь убирается
    # только строка Disallow, а Sitemap остаётся.
    (DIST / "robots.txt").write_text(
        "User-agent: *\n"
        "Disallow: /\n"
        f"Sitemap: {origin(site['domain'])}/sitemap.xml\n", encoding="utf-8")
    print("Собрано:")
    for b in built:
        print("  " + b)


if __name__ == "__main__":
    main()
