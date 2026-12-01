"""Shared AKB shell for approved product pages and data-driven reference pages."""
from pathlib import Path
from copy import deepcopy
from html import escape, unescape
from urllib.parse import urlsplit
import hashlib,re
from seo import canonical_link,og_meta

ROOT=Path(__file__).parent
TEMPLATES=ROOT/'templates'
STATIC=ROOT/'static'
LABELS={'index':'Главная','about':'О компании','buy':'Где купить','support':'Поддержка','docs':'Документация','articles':'Статьи','battery-capacity':'Ёмкость тяговой батареи','calc-generator':'Генератор или накопитель','legal':'Документы сайта','main_old':'Главная','forklift-lineup':'Тяговые батареи'}
INFO_STYLES=['site.css','typography.css','header.css','footer.css','breadcrumbs.css','product-template.css','information-template.css']

def local_links(text):
    return text.replace('https://xn--e1aqc.xn--p1acf/','').replace('https://еон.рус/','')

def common(name):
    text=local_links((TEMPLATES/'shared'/f'{name}.html').read_text(encoding='utf-8'))
    return text.replace('alt=""','alt="" role="presentation" aria-hidden="true"')

def stamp_resources(text):
    def replace(m):
        attr,quote,url=m.groups()
        if url.startswith(('http:','https:','//','data:','#','mailto:','tel:')):return m[0]
        path=urlsplit(unescape(url)).path
        if not path.endswith(('.css','.js')):return m[0]
        file=STATIC/path
        if not file.is_file():file=ROOT/'assets'/path
        if not file.is_file():return m[0]
        digest=hashlib.sha256(file.read_bytes()).hexdigest()[:10]
        return f'{attr}={quote}{path}?v={digest}{quote}'
    return re.sub(r'(href|src)=([\"\'])([^\"\']+)\2',replace,text)

def breadcrumb(slug,title):
    if slug=='index':return ''
    parent='<li><a href="articles.html">Статьи</a></li><li aria-hidden="true">/</li>' if slug in ['battery-capacity','calc-generator'] else ''
    return f'<nav class="breadcrumbs wrap" aria-label="Хлебные крошки"><ol><li><a href="index.html">Главная</a></li><li aria-hidden="true">/</li>{parent}<li aria-current="page">{escape(title)}</li></ol></nav>'

def shell(page,site,body,styles=None,scripts='',bodyclass='information-page'):
    title=page['title']+' | Еон'
    head=''.join(f'<link rel="stylesheet" href="{s}">' for s in (styles or INFO_STYLES))
    seo=canonical_link(site,page['slug'])+'\n'+og_meta(page,site,page['slug'])
    return stamp_resources(f'''<!doctype html><html lang="ru"><head>
<meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">
<meta name="robots" content="noindex, nofollow"><title>{escape(title)}</title>
<meta name="description" content="{escape(page.get('description',page['title']),quote=True)}">
{seo}<link rel="icon" href="favicon.svg" type="image/svg+xml">{head}</head>
<body class="{bodyclass}"><a class="skip" href="#main">Перейти к содержанию</a>{common('header')}
{body}{common('footer')}<script src="site.js" defer></script>{scripts}</body></html>''')

def approved(page,site):
    source=TEMPLATES/'pages'/f"{page['slug']}.html"
    if not source.exists():return None
    text=local_links(source.read_text(encoding='utf-8'))
    text=re.sub(r'<header class="top">.*?</header>',lambda _:common('header'),text,flags=re.S)
    text=re.sub(r'<footer\b.*?</footer>',lambda _:common('footer'),text,flags=re.S)
    text=re.sub(r'<link[^>]+rel="canonical"[^>]*>','',text)
    text=re.sub(r'<meta[^>]+property="og:[^"]+"[^>]*>','',text)
    text=text.replace('</head>',canonical_link(site,page['slug'])+'\n'+og_meta(page,site,page['slug'])+'</head>')
    text=re.sub(r'<img\b[^>]*>',lambda m:m[0].replace('alt=""','alt="" role="presentation" aria-hidden="true"') if 'aria-hidden=' not in m[0] else m[0],text)
    main=re.search(r'<main\b.*?</main>',text,re.S)
    if main:
        fragment=main[0]
        headings=list(re.finditer(r'<h([1-6])\b',fragment))
        if len(headings)>1 and headings[0][1]=='1' and headings[1][1]=='3':
            at=headings[1].start()
            fragment=fragment[:at]+'<h2 style="position:absolute;width:1px;height:1px;overflow:hidden;clip-path:inset(50%);white-space:nowrap">Основные характеристики</h2>'+fragment[at:]
            text=text[:main.start()]+fragment+text[main.end():]
    return stamp_resources(text)

def is_action(link):
    return '#form' in link.get('href','') or bool(re.search(r'запросить|отправить|получить (?:расч|консульта)|задать .*вопрос|подобрать систему|записаться',link.get('label',''),re.I))

def clean(value):
    """Keep content; omit obsolete lead forms and empty image placeholders."""
    if isinstance(value,list):return [clean(v) for v in value]
    if not isinstance(value,dict):return value
    out={k:clean(v) for k,v in value.items()}
    for k in ['link','button']:
        if isinstance(out.get(k),dict) and is_action(out[k]):out.pop(k)
    if 'cta' in out:out['cta']=[x for x in out['cta'] if not is_action(x)]
    if isinstance(out.get('image'),dict) and not out['image'].get('src'):out.pop('image')
    return out

def intro(block,sections):
    title=block.get('h1','')+(' <span>'+block['h1q']+'</span>' if block.get('h1q') else '')
    toc=''.join(f'<a href="#{escape(b["id"])}">{escape(unescape(re.sub("<[^>]+>","",b.get("eyebrow") or b.get("h2") or "Раздел")))}</a>' for b in sections if b.get('type')!='form' and b.get('id') and (b.get('h2') or b.get('eyebrow')))
    aside=f'<nav class="info-toc" aria-label="На этой странице"><h2>На этой странице</h2>{toc}</nav>' if toc else '<aside class="info-contact"><h2>Еон</h2><p>Разработка и производство систем накопления энергии с 2014 года.</p><a href="about.html">О компании</a><a href="docs.html">Документация</a></aside>'
    return f'<section class="info-intro wrap"><div class="info-intro-copy"><p class="eyebrow">{escape(block.get("eyebrow",""))}</p><h1>{title}</h1><p class="info-lead">{block.get("lede","")}</p></div>{aside}</section>'

def contact():
    return '<section id="form" class="info-section"><div class="wrap"><div class="head"><p class="eyebrow">Контакты</p><div><h2>Связь <span class="q">с производителем</span></h2></div></div><div class="info-contacts"><p>НПК Еон, Новосибирская область, Новосибирский район, с. Верх-Тула, бизнес-парк «Лидер».</p><address><a href="tel:+78005559848">8-800-555-98-48</a><a href="mailto:sales@eon.ru">sales@eon.ru</a><span>пн–пт, 10:00–18:00</span></address></div></div></section>'

def render_info(page,site,renderers):
    data=clean(deepcopy(page));blocks=data['blocks'];slug=page['slug']
    if slug=='forklift-lineup':
        blocks=[{'type':'hero','eyebrow':'Тяговые батареи','h1':'Батареи под вашу технику','lede':'Исполнение тяговой батареи определяется напряжением, размерами батарейного отсека и режимом работы техники.'},{'type':'cards','id':'battery','h2':'Тяговые батареи Еон','cols':2,'items':[{'title':'Описание линейки','text':'Конструкция, подбор исполнения и эксплуатация.','link':{'label':'Тяговые батареи','href':'forklift.html'}},{'title':'Реализованные проекты','text':'Примеры внедрения тяговых батарей.','link':{'label':'Проекты с АКБ','href':'projects-forklift.html'}}]}]
    for i,b in enumerate(blocks):
        if b.get('h2') and not b.get('id'):b['id']=f'section-{i}'
    hero=blocks[0] if blocks and blocks[0]['type']=='hero' else {'h1':page['title']}
    body=intro(hero,blocks[1:]);scripts=[]
    for b in blocks[1:]:
        if b['type']=='form':body+=contact();continue
        if b['type']=='circuit':continue
        out=renderers[b['type']](b)
        # A regular section uses the same rail and grid as the AKB page.
        out=re.sub(r'<section(\s[^>]*?)?>',lambda m:'<section'+(m[1] or '')+' data-template="information">',out,count=1)
        body+=out
        if b['type']=='calcgen':scripts.append('calc-generator.js')
        if b['type']=='cases':scripts.append('cases-more.js')
    if not any(b['type']=='form' or b.get('id')=='contacts' for b in blocks) and slug not in ['legal','forklift-lineup']:body+=contact()
    body=local_links(body)
    body=re.sub(r'(<a[^>]*>)\s*([^<]*?)\s*<span>&rarr;</span>',r'\1\2',body)
    body=body.replace('ИБП и сборки под заказ','Сборки под заказ')
    label=LABELS.get(slug,hero.get('eyebrow',page['title']))
    body=f'<main id="main" class="information-template">{breadcrumb(slug,label)}{body}</main>'
    return shell(page,site,body,scripts=''.join(f'<script src="{s}" defer></script>' for s in set(scripts)))
