"""Public project showcase. Never load the local sales registry."""
import json
from html import escape
from pathlib import Path
import unified

LINES = {
    'guardian': ('khranitel', 'Хранитель', 'guardian', 'guardian-lineup'),
    'ups-boiler': ('ups-boiler', 'ИБП для котла', 'ups_boiler', 'ups-boiler-lineup'),
    'forklift': ('forklift', 'Тяговые батареи', 'forklift', None),
    'energyflow': ('energyflow', 'Энергопоток', 'energyflow', 'energyflow-lineup'),
    'skif': ('skif', 'Скиф', 'skif', 'skif-lineup'),
    'skif-home': ('skif', 'Скиф для дома', 'skif-home', 'skif-home-lineup'),
    'substations': ('substations', 'Резервные подстанции', 'substations', None),
    'mobile': ('mobile', 'Транспортируемая электростанция', 'mobile', None),
    'damping': ('damping', 'Демпфирующие накопители', 'damping', None),
    'custom': ('custom', 'Сборки под заказ', 'custom', 'custom-lineup'),
}


def render(page, site):
    slug = page['slug']
    if slug != 'projects' and (not slug.startswith('projects-') or slug.removeprefix('projects-') not in LINES):
        return None
    line = LINES.get(slug.removeprefix('projects-'))
    projects = json.loads((Path(__file__).parent / 'data/projects-public.json').read_text(encoding='utf-8'))
    if line:
        projects = [p for p in projects if p['category'] == line[0]]
    title = f'{escape(line[1])} <span>Проекты</span>' if line else 'Наши <span>работы</span>'
    nav = ''
    if line:
        nav = f'<nav class="product-nav" aria-label="Разделы линейки"><a href="{line[2]}.html">Описание</a>'
        if line[3]:
            nav += f'<a href="{line[3]}.html">Модельный ряд</a>'
        nav += f'<a href="{slug}.html" aria-current="page">Проекты</a></nav>'
    links = ''.join(f'<a href="projects-{key}.html">{escape(info[1])}</a>' for key, info in LINES.items())
    aside = f'<aside class="works-sidebar"><nav aria-label="Проекты по линейкам"><h2>Разделы проектов</h2><a href="projects.html">Все работы</a>{links}</nav></aside>'
    cards = []
    for p in projects:
        place = ' · '.join(str(p[k]) for k in ('region', 'year') if p.get(k))
        details = ''.join(f'<div><dt>{label}</dt><dd>{escape(str(p[key]))}</dd></div>' for key, label in [('model','Модель'),('equipment','Оборудование'),('loads','Потребители'),('result','Результат')] if p.get(key))
        cards.append(f'''<article class="project-card">
<figure class="project-photo"><img src="{escape(p['photo'],quote=True)}" alt="{escape(p['title'],quote=True)}" width="800" height="600" loading="lazy"></figure>
<h2>{escape(p['title'])}</h2><p class="project-region">{escape(place)}</p>
<p class="project-task">{escape(p['task'])}</p>
<details class="public-project-details"><summary>Подробнее о проекте</summary><p>{escape(p.get('description',''))}</p><dl>{details}</dl></details></article>''')
    body = f'''<main id="main" class="product-template projects-template public-projects">
{unified.breadcrumb(slug, (line[1]+' — проекты') if line else 'Наши работы')}
<div class="works-layout wrap"><header class="works-page-title"><h1>{title}</h1></header>{nav}{aside}
<section class="works-results" aria-label="Реализованные проекты"><div class="projects-grid">{''.join(cards)}</div>
<p class="catalog-note">Время автономной работы в описаниях — расчётное, при указанной средней нагрузке. Фактическое время зависит от состава потребителей и режима работы оборудования.</p></section></div></main>'''
    return unified.shell(page, site, body, styles=['site.css','typography.css','header.css','footer.css','breadcrumbs.css','product-template.css','projects.css','projects-template.css','public-projects.css'],bodyclass='works-page')
