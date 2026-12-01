"""Release checks for the shared template and the public-only project showcase."""
from html.parser import HTMLParser
from pathlib import Path
import json
import re

ROOT = Path(__file__).parent


class Page(HTMLParser):
    def __init__(self):
        super().__init__()
        self.tags = []
        self.controls = []
        self.active = None

    def handle_starttag(self, tag, attrs):
        attrs = dict(attrs)
        self.tags.append((tag, attrs))
        if tag in ('a', 'button'):
            self.active = [tag, attrs, '']

    def handle_data(self, data):
        if self.active is not None:
            self.active[2] += data

    def handle_endtag(self, tag):
        if self.active is not None and tag == self.active[0]:
            self.controls.append(self.active)
            self.active = None


def main():
    errors = []
    pages = list((ROOT / 'dist').glob('*.html'))
    forbidden = {'projects-data.js', 'projects-photos.js', 'projects-showcase-data.js', 'projects-showcase-photos.js'}
    for folder in ('static', 'dist'):
        for path in (ROOT / folder).rglob('*'):
            if path.name in forbidden or path.suffix.lower() in ('.xlsx', '.xls', '.docx'):
                errors.append(f'Non-public file: {path.relative_to(ROOT)}')
    for path in pages:
        text = path.read_text(encoding='utf-8')
        page = Page(); page.feed(text)
        for tag, classname in [('header','top'),('footer','eon-footer')]:
            if sum(t==tag and classname in a.get('class','').split() for t,a in page.tags)!=1:
                errors.append(f'{path.name}: shared {tag} missing or duplicated')
        if sum(t=='h1' for t,a in page.tags)!=1:
            errors.append(f'{path.name}: expected one h1')
        for tag, attrs, label in page.controls:
            if re.search(r'отправить запрос|запросить коммерческое|получить расч[её]т|получить консультацию|задать технический вопрос|подобрать систему',label,re.I):
                errors.append(f'{path.name}: sales CTA {label.strip()}')
        if path.stem.startswith('projects'):
            if any(t in ('form','input','select') for t,a in page.tags):
                errors.append(f'{path.name}: project filters in public build')
            if any(a.get('id') in ('results-count','project-search','project-filters') for t,a in page.tags):
                errors.append(f'{path.name}: sales counter/filter')
            if 'EON_PROJECTS' in text or 'projects-data.js' in text:
                errors.append(f'{path.name}: local registry reference')
    showcase=json.loads((ROOT/'data/projects-public.json').read_text(encoding='utf-8'))
    for p in showcase:
        if not (ROOT/'dist'/p['photo']).is_file():
            errors.append(f'Missing showcase photo: {p["photo"]}')
    if errors:
        raise SystemExit('\n'.join(errors))
    print(f'Public release: {len(pages)} pages; shared shell, no sales CTA, no registry/filter files; showcase photos present.')


if __name__ == '__main__':
    main()
