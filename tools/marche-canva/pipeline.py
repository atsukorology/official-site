"""Google Calendar -> transparent monthly calendar -> Canva Autofill. Python 3.10+."""
import argparse
import calendar
import hashlib
import json
import os
from pathlib import Path
import re
import time
from datetime import date, datetime, timedelta, timezone
from urllib.parse import urlencode, quote
from urllib.request import Request, urlopen
from urllib.error import HTTPError

JST = timezone(timedelta(hours=9))
ROOT = Path(__file__).resolve().parent
DEFAULT_CALENDAR = 'primary'
CANVA = 'https://api.canva.com/rest/v1'


def request(url, token=None, body=None, headers=None):
    headers = dict(headers or {})
    if token:
        headers['Authorization'] = 'Bearer ' + token
    if isinstance(body, dict):
        body = json.dumps(body).encode()
        headers['Content-Type'] = 'application/json'
    try:
        with urlopen(Request(url, data=body, headers=headers), timeout=60) as response:
            return json.load(response)
    except HTTPError as error:
        # Do not dump request headers or tokens into logs.
        raise RuntimeError(f'API request failed: HTTP {error.code} ({error.reason})') from None


def month_bounds(month):
    if not re.fullmatch(r'\d{4}-\d{2}', month):
        raise ValueError('month must be YYYY-MM')
    year, number = map(int, month.split('-'))
    first = date(year, number, 1)
    next_month = (first.replace(day=28) + timedelta(days=4)).replace(day=1)
    return first, next_month


def fetch_events(month, calendar_id=DEFAULT_CALENDAR):
    from oauth import access_token
    token = access_token('google')
    first, end = month_bounds(month)
    params = dict(timeMin=f'{first}T00:00:00+09:00', timeMax=f'{end}T00:00:00+09:00',
                  singleEvents='true', orderBy='startTime', maxResults=250, timeZone='Asia/Tokyo')
    events = []
    while True:
        result = request('https://www.googleapis.com/calendar/v3/calendars/' +
                         quote(calendar_id, safe='') + '/events?' + urlencode(params), token)
        events.extend(result.get('items', []))
        if not result.get('nextPageToken'):
            return events
        params['pageToken'] = result['nextPageToken']


def event_boundary(value):
    # Accept both Google REST objects and the connected Calendar tool's strings.
    if isinstance(value, dict):
        value = value.get('dateTime') or value.get('date')
    if not value:
        raise ValueError('Event is missing its start or end')
    if len(value) == 10:
        return datetime.combine(date.fromisoformat(value), datetime.min.time(), JST)
    result = datetime.fromisoformat(value.replace('Z', '+00:00'))
    if result.tzinfo is None:
        raise ValueError('Timed events must include a timezone offset')
    return result.astimezone(JST)


def short_label(event, aliases):
    description = re.sub(r'<[^>]+>', '\n', event.get('description') or '')
    explicit = re.search(r'(?:^|\n)\s*CanvaLabel\s*[:：]\s*([^\n]+)', description, re.I)
    if explicit:
        return explicit.group(1).strip()
    location = event.get('location') or ''
    for match, label in aliases.items():
        if match in location:
            return label
    city = re.search(r'(?:東京都|北海道|(?:京都|大阪)府|[^\s、（(,]+県)([^\s、（(,]+?[市区町村])', location)
    if city:
        return city.group(1).removesuffix('市')
    return re.split(r'[（(,、]', location)[0].strip() or event.get('summary') or '出店'


def build_month(month, events, aliases=None):
    first, end = month_bounds(month)
    aliases = aliases or {}
    days = {}
    seen = set()
    for event in events:
        if event.get('status') == 'cancelled':
            continue
        start_at, end_at = event_boundary(event.get('start')), event_boundary(event.get('end'))
        if end_at <= start_at:
            raise ValueError(f'Invalid event duration: {event.get("id", "unknown")}')
        identity = (event.get('id'), start_at.isoformat())
        if event.get('id') and identity in seen:
            continue
        seen.add(identity)
        # End is exclusive for both all-day events and events ending at midnight.
        current = max(start_at.date(), first)
        last = min((end_at - timedelta(microseconds=1)).date(), end - timedelta(days=1))
        if current > last:
            continue
        label = short_label(event, aliases)
        if '\n' in label or len(label) > 8:
            raise ValueError('Label is too long for this design. Add a short CanvaLabel: in the event description.')
        while current <= last:
            days.setdefault(current.isoformat(), [])
            if label not in days[current.isoformat()]:
                days[current.isoformat()].append(label)
            current += timedelta(days=1)
    if any(len(labels) > 2 for labels in days.values()):
        raise ValueError('More than two different labels on one day; review the layout before generating.')
    return dict(month=month, year=str(first.year), month_label=calendar.month_abbr[first.month].upper(),
                offset=first.weekday(), day_count=(end-first).days, days=dict(sorted(days.items())))


def render(model, destination, with_grid=False):
    from PIL import Image, ImageDraw, ImageFont
    # Match the original 753.737 x 912.484 table. Render at 2x for sharp text.
    scale, width, height, header = 2, 754, 912, 60
    image = Image.new('RGBA', (width*scale, height*scale))
    draw = ImageDraw.Draw(image)
    font_dir = Path(os.environ.get('CALENDAR_FONT_DIR', 'C:/Windows/Fonts'))

    def font(name, size):
        path = font_dir / name
        if not path.exists():
            raise ValueError(f'Missing font {path}; set CALENDAR_FONT_DIR to a folder with these fonts.')
        return ImageFont.truetype(str(path), round(size*scale))

    def text(x, y, value, f, color):
        draw.text((round(x*scale), round(y*scale)), value, font=f, fill=color, anchor='mm')

    column, row = width/7, (height-header)/6
    if with_grid:
        for index in range(8):
            x = round(index*column*scale)
            draw.line([(x, 0), (x, height*scale-1)], fill='#26221f', width=2)
        for y in [0, header] + [header+i*row for i in range(1, 7)]:
            draw.line([(0, round(y*scale)), (width*scale-1, round(y*scale))], fill='#26221f', width=2)
    for index, name in enumerate(['MON', 'TUE', 'WED', 'THU', 'FRI', 'SAT', 'SUN']):
        text((index+.5)*column, header/2, name, font('timesi.ttf', 27),
             '#255581' if index == 5 else '#a53838' if index == 6 else '#25211e')
    for day in range(1, model['day_count']+1):
        slot = model['offset']+day-1
        column_index, row_index = slot % 7, slot // 7
        x, y = (column_index+.5)*column, header+(row_index+.5)*row
        color = '#255581' if column_index == 5 else '#a53838' if column_index == 6 else '#25211e'
        text(x, y, str(day), font('times.ttf', 32), color)
        labels = model['days'].get(f'{model["month"]}-{day:02}', [])
        if labels:
            for shift, stroke in [(0, 4), (3, 2)]:
                box = ((x-47+shift)*scale, (y-43)*scale, (x+47)*scale, (y+41+shift)*scale)
                draw.arc(box, 8+shift*7, 359-shift*2, fill='#ef2429', width=stroke)
            for index, label in enumerate(labels):
                size = min(27, 105/max(len(label), 1))
                text(x, y+(53 if len(labels) == 1 else 33+index*25), label, font('NotoSansJP-Regular.ttf', size), '#ef2429')
    image.save(destination, format='PNG')


def poll(resource, token, timeout=180):
    deadline = time.monotonic()+timeout
    while True:
        result = request(CANVA+resource, token)['job']
        if result['status'] == 'success':
            return result
        if result['status'] == 'failed':
            raise RuntimeError('Canva job failed: ' + json.dumps(result.get('error', {})))
        if time.monotonic() >= deadline:
            raise TimeoutError(f'Job still running: {resource}. Check its status before retrying; do not submit twice.')
        time.sleep(3)


def autofill(model, image_path, design_id, token, state=None, checkpoint=None):
    """Resume acknowledged jobs; never retry a POST whose outcome is unknown."""
    state = state if state is not None else {}
    checkpoint = checkpoint or (lambda _: None)

    def record(stage, **values):
        state.update(stage=stage, **values)
        checkpoint(state)

    if state.get('stage') == 'complete':
        return state['result']
    if state.get('stage') in {'upload_submitting', 'autofill_submitting'}:
        raise RuntimeError('Previous POST outcome is unknown. Inspect Canva before retrying; automatic resubmission is disabled.')
    # Once a job is acknowledged, only poll it. Later template edits must not prevent recovery.
    if state.get('autofill_job_id'):
        result = poll('/autofills/'+state['autofill_job_id'], token)
        record('complete', result=result)
        return result
    dataset = request(CANVA+'/designs/'+quote(design_id, safe='')+'/dataset', token)['dataset']
    expected = {'MONTH': 'text', 'YEAR': 'text', 'CALENDAR_GRID': 'image'}
    if {key: value.get('type') for key, value in dataset.items()} != expected:
        raise ValueError('Template schema must be exactly MONTH:text, YEAR:text, CALENDAR_GRID:image; review the template before filling.')
    if not state.get('asset_id'):
        if not state.get('upload_job_id'):
            import base64
            metadata = base64.b64encode(image_path.name.encode()).decode()
            record('upload_submitting')
            upload = request(CANVA+'/asset-uploads', token, image_path.read_bytes(),
                             {'Content-Type': 'application/octet-stream', 'Asset-Upload-Metadata': json.dumps({'name_base64': metadata})})
            record('upload_submitted', upload_job_id=upload['job']['id'])
        asset = poll('/asset-uploads/'+state['upload_job_id'], token)['asset']['id']
        record('asset_uploaded', asset_id=asset)
    record('autofill_submitting')
    result = request(CANVA+'/autofills', token, dict(type='create_from_design', design_id=design_id,
        title=f'マルシェ出店予定 {model["month"]}', data={
            'MONTH': {'type': 'text', 'text': model['month_label']},
            'YEAR': {'type': 'text', 'text': model['year']},
            'CALENDAR_GRID': {'type': 'image', 'asset_id': state['asset_id']}}))
    record('autofill_submitted', autofill_job_id=result['job']['id'])
    result = poll('/autofills/'+state['autofill_job_id'], token)
    record('complete', result=result)
    return result


def load_events(source):
    if isinstance(source, list):
        events = source
    elif isinstance(source, dict) and ('events' in source or 'items' in source):
        events = source.get('events', source.get('items'))
    else:
        raise ValueError('Events JSON must be an array or an object containing an events/items array')
    if not isinstance(events, list) or any(not isinstance(event, dict) for event in events):
        raise ValueError('Events must be an array of event objects')
    return events


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--month', required=True, help='YYYY-MM')
    parser.add_argument('--events', type=Path, help='Google events JSON; omit to fetch live')
    parser.add_argument('--calendar-id', default=os.environ.get('GOOGLE_CALENDAR_ID'), help='Google Calendar ID for live reads')
    parser.add_argument('--aliases', type=Path, default=ROOT/'aliases.json')
    parser.add_argument('--output', type=Path, default=ROOT/'output')
    parser.add_argument('--design-id', default=os.environ.get('CANVA_TEMPLATE_DESIGN_ID'), help='Autofill template with MONTH/YEAR/CALENDAR_GRID')
    parser.add_argument('--generate', action='store_true', help='Create a new Canva design; never overwrites source')
    parser.add_argument('--resume', action='store_true', help='Resume the previous acknowledged jobs for the same input')
    args = parser.parse_args()
    if args.resume and not args.generate:
        parser.error('--resume requires --generate')
    if not args.events and not args.calendar_id:
        parser.error('live reads require --calendar-id or GOOGLE_CALENDAR_ID')
    month_bounds(args.month)
    source = json.loads(args.events.read_text(encoding='utf-8-sig')) if args.events else fetch_events(args.month, args.calendar_id)
    events = load_events(source)
    aliases = json.loads(args.aliases.read_text(encoding='utf-8-sig')) if args.aliases.exists() else {}
    model = build_month(args.month, events, aliases)
    args.output.mkdir(parents=True, exist_ok=True)
    image_path = args.output/f'{args.month}-overlay.png'
    render(model, image_path)
    render(model, args.output/f'{args.month}-preview.png', with_grid=True)
    (args.output/f'{args.month}-model.json').write_text(json.dumps(model, ensure_ascii=False, indent=2), encoding='utf-8')
    payload = {'design_id': args.design_id, 'title': f'マルシェ出店予定 {args.month}', 'data': {
        'MONTH': {'type': 'text', 'text': model['month_label']},
        'YEAR': {'type': 'text', 'text': model['year']},
        'CALENDAR_GRID': {'type': 'image', 'asset_id': '<upload overlay PNG first>'}}}
    (args.output/f'{args.month}-autofill.json').write_text(json.dumps(payload, ensure_ascii=False, indent=2), encoding='utf-8')
    if args.generate:
        from oauth import access_token
        if not args.design_id:
            raise ValueError('--generate requires --design-id or CANVA_TEMPLATE_DESIGN_ID')
        token = access_token('canva')
        # Include rendered bytes so a deliberate visual change has a different identity.
        digest = hashlib.sha256(json.dumps([args.design_id, model], sort_keys=True).encode()+image_path.read_bytes()).hexdigest()
        receipt = args.output/f'{digest}.local.json'
        lock = receipt.with_suffix('.lock')
        # Persistent lock on an abrupt process exit requires operator review, never blind restart.
        with lock.open('x', encoding='utf-8') as file:
            file.write(str(os.getpid()))
        try:
            if receipt.exists():
                if not args.resume:
                    raise ValueError(f'Generation already attempted. Use --resume with the same input. Receipt: {receipt}')
                state = json.loads(receipt.read_text(encoding='utf-8'))
            else:
                if args.resume:
                    raise ValueError('No previous receipt found for these inputs; use the original input and template ID')
                state = {'stage': 'prepared', 'design_id': args.design_id, 'digest': digest}

            def checkpoint(values):
                temporary = receipt.with_suffix('.tmp')
                temporary.write_text(json.dumps(values, ensure_ascii=False, indent=2), encoding='utf-8')
                temporary.replace(receipt)

            checkpoint(state)
            result = autofill(model, image_path, args.design_id, token, state, checkpoint)
        finally:
            lock.unlink()
        print(json.dumps(result, ensure_ascii=False))
    else:
        print(f'Prepared {args.month}: {len(model["days"])} event days. Output: {args.output}')


if __name__ == '__main__':
    main()
