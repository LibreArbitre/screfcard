"""The /convert pages: an Elite Dangerous bindings file in, a Star Citizen
layout file out, with its cards and the list of what is left to bind.

    GET  /convert            the form
    POST /convert            converts, draws the cards, redirects to the result
    GET  /convert/<card id>  the result: download, cards, what was not converted

The layout written by sc.convert goes through the site's ordinary upload
(web.generate), as if the player had sent it: same checks, same storage,
same cards, and a card page of its own (/binds/<id>). Rather than copying
that code, this module hands it the layout as the uploaded file and reads the
result from the page it renders. The card is unlisted: a profile nobody has
flown yet does not belong in the public catalogue.

Next to the card's files, in the configs volume:
    <id>-convert.json   the conversion report shown by the result page
    <id>-elite.xml      the bindings file that was sent (never served)
"""
import datetime
import inspect
import json
from contextlib import contextmanager
from io import BytesIO

from flask import abort, current_app, redirect, render_template, request, template_rendered, url_for
from werkzeug.datastructures import FileStorage, ImmutableMultiDict

from . import convert as converter

# Endpoints whose pages speak of Elite Dangerous on purpose (site.rewrite leaves them alone)
ENDPOINTS = frozenset({'sc_convert', 'sc_convert_result'})
MAX_BYTES = 512000
REPORT_VERSION = 1

# Why a binding is not in the layout, in the reader's words
REASONS = {
    converter.NO_EQUIVALENT: 'No equivalent in Star Citizen.',
    converter.CONTEXT: 'Star Citizen has a single set of flight controls: nothing separate for landing '
                       'or for alternate controls.',
    converter.MODIFIER: 'Uses a held button as a modifier. Star Citizen only knows Shift, Ctrl and Alt '
                        'held with a key.',
    converter.SLOT_TAKEN: 'Star Citizen keeps one joystick binding and one keyboard or mouse binding per '
                          'action. The other binding of this command was kept.',
    converter.SAME_ACTION: 'Its Star Citizen action already went to another of your commands.',
    converter.HALF_AXIS: 'Half an axis used as a button: Star Citizen cannot do that.',
    converter.MOUSE_AXIS: 'Mouse axes are not converted: Star Citizen already flies with the mouse.',
    converter.GAMEPAD: 'Gamepad bindings are not converted yet.',
    converter.UNKNOWN_KEY: 'This key has no known name in Star Citizen.',
}


def texts():
    """Every text of the conversion tables shown on the pages (for the translations)."""
    return set(REASONS.values()) | set(converter.table()['notes'].values())


def _error(message, status=400):
    return render_template('convert.html', error=message), status


def _namer(device):
    """Name of a controller: its published photo card, else its built-in card."""
    try:
        from scripts import database
        row = database.get_controller_mapping_by_device_id(device)
        if row and row['device_name']:
            return row['device_name']
    except Exception:
        pass
    return converter.engine_name(device)


def _keypads():
    """(ids of the keypads whose joystick bindings are only Elite's default preset,
    ids of those with a joystick of their own, converted after the real sticks)."""
    from scripts import transpose
    from scripts.utils import logError
    try:
        found = transpose.keypads()
        return {d for d, name in found.items() if not name}, {d for d, name in found.items() if name}
    except Exception as e:   # the conversion is still worth having
        logError(f'convert: cannot load the keypads: {e}\n')
        return set(), set()


@contextmanager
def _uploaded(filename, data, form):
    """The current request, as if it had uploaded this file with this form."""
    req = request._get_current_object()
    saved = {name: req.__dict__[name] for name in ('form', 'files') if name in req.__dict__}
    req.form = ImmutableMultiDict(form)
    req.files = ImmutableMultiDict({'bindings': FileStorage(BytesIO(data), filename=filename)})
    try:
        yield
    finally:
        for name in ('form', 'files'):
            req.__dict__.pop(name, None)
        req.__dict__.update(saved)


def _rendered(view, *args):
    """(what the view returned, context of the card page it rendered or None)."""
    seen = []
    mine = request._get_current_object()

    def record(sender, template, context, **extra):
        # Flask signals the pages of every request, and a worker serves several at
        # once (threads): without this check, another visitor's card could be taken.
        if request and request._get_current_object() is mine:
            seen.append((template.name, context))

    with template_rendered.connected_to(record, current_app._get_current_object()):
        response = view(*args)
    cards = [context for name, context in seen if name == 'refcard.html']
    return response, (cards[-1] if cards else None)


def _plain(view):
    """A view of the shared site without its own rate limits (these pages have theirs)."""
    return inspect.unwrap(view)


def _report_path(run_id):
    from scripts.models import Config
    return Config(run_id).pathWithNameAndSuffix('convert', '.json')


def load_report(run_id):
    """The stored report of a converted card, None when there is none."""
    from scripts.models import Config
    if not Config.isValidName(run_id):
        return None
    try:
        return json.loads(_report_path(run_id).read_text('utf-8'))
    except (OSError, ValueError):
        return None


def convert_page():
    from i18n import _
    if request.method == 'GET':
        return render_template('convert.html', error=None)

    file = request.files.get('bindings')
    if not file or not file.filename:
        return _error(_('No file received: choose your Elite Dangerous .binds file.'))
    if not file.filename.lower().endswith('.binds'):
        return _error(_('Only .binds files are accepted here.'))
    data = file.read(MAX_BYTES + 1)
    if len(data) > MAX_BYTES:
        return _error(_('File too large. Maximum size is 500KB.'))
    try:
        text = data.decode('utf-8-sig')
        if text.count('<!ENTITY') > 0:
            raise converter.NotBindings('entities')
        keypads, last = _keypads()
        result = converter.convert(text, profile_name=request.form.get('profile'), namer=_namer,
                                   keyboard=request.form.get('keyboard') == 'on', keypads=keypads,
                                   last=last)
    except (UnicodeDecodeError, converter.NotBindings):
        return _error(_('This does not look like an Elite Dangerous bindings file.'))
    report = result.report
    if not report['converted']:
        return _error(_('Nothing to convert: none of the commands bound in this file has a Star '
                        'Citizen equivalent this page can write.'))

    from scripts.utils import slugify
    import web
    stem = file.filename[:-len('.binds')]
    name = report['preset'] if report['preset'] not in ('', 'Custom') else stem
    form = {'description': f'Converted from Elite Dangerous: {name}'[:190],
            'styling': 'group', 'keyboard_display': 'text'}
    with _uploaded(f'{slugify(stem) or "elite"}-sc.xml', result.xml.encode('utf-8'), form):
        response, card = _rendered(_plain(web.generate))
    if card is None or not card.get('run_id'):
        return response   # the upload's own error page
    run_id = card['run_id']

    from scripts.models import Config
    from scripts.utils import logError
    try:
        stored = {'version': REPORT_VERSION, 'created': datetime.date.today().isoformat(),
                  'source': file.filename[:120], **report}
        _report_path(run_id).write_text(json.dumps(stored), 'utf-8')
        Config(run_id).pathWithNameAndSuffix('elite', '.xml').write_bytes(data)
    except OSError as e:
        logError(f'{run_id}: conversion report not stored: {e}\n')
        return _error(_('The conversion could not be stored. Please try again.'), 500)
    return redirect(url_for('sc_convert_result', run_id=run_id), code=303)


def result_page(run_id):
    report = load_report(run_id)
    if report is None:
        abort(404)
    card, pending = None, False
    try:
        import web
        # GET never draws (web.show_binds): without its images, the page asks for them (POST)
        response, card = _rendered(_plain(web.show_binds), run_id)
        if getattr(response, 'status_code', None) == 303:
            return response   # drawn: back to this address
        pending = card is None and request.method == 'GET'
    except Exception as e:   # the report is still worth showing without its cards
        from scripts.utils import logError
        logError(f'{run_id}: cards of the converted profile not shown: {e}\n')

    by_group = {}
    for entry in report['none']:
        by_group.setdefault(entry['group'], []).append(entry)
    response = current_app.make_response(render_template(
        'convert_result.html', run_id=run_id, report=report, card=card, pending=pending,
        none_groups=sorted(by_group.items(), key=lambda item: -len(item[1])),
        reasons=REASONS, notes=converter.table()['notes'],
        layout_url=url_for('web.serve_config', path=f'{run_id[:2]}/{run_id}.binds'),
        layout_name=f"layout_{report['profile']}_exported.xml"))
    response.headers['X-Robots-Tag'] = 'noindex'
    return response


def register(app):
    from extensions import limiter
    app.add_url_rule('/convert', 'sc_convert',
                     limiter.limit('10 per hour', methods=['POST'])(convert_page),
                     methods=['GET', 'POST'])
    app.add_url_rule('/convert/<run_id>', 'sc_convert_result',
                     limiter.limit('60 per minute')(
                         limiter.limit('20 per minute', methods=['POST'])(result_page)),
                     methods=['GET', 'POST'])
