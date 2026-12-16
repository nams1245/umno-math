"""Private two-player math matches. Match state lives in the shared SQL database."""
import random
import re
import secrets
import time
from decimal import Decimal
from fractions import Fraction

from flask import Blueprint, abort, flash, jsonify, redirect, render_template, request, session, url_for
from flask_login import current_user
from sqlalchemy.exc import IntegrityError
from app import db

duel = Blueprint('duel', __name__, url_prefix='/duel')
DURATION = 240
LOBBY_TTL = 900
RETENTION = 86400
CODE_ALPHABET = 'ABCDEFGHJKLMNPQRSTUVWXYZ23456789'


def now_ms():
    return int(time.time() * 1000)


class DuelRoom(db.Model):
    code = db.Column(db.String(6), primary_key=True)
    created = db.Column(db.BigInteger, nullable=False)
    started = db.Column(db.BigInteger, nullable=True)
    host_token = db.Column(db.String(64), nullable=False, index=True)
    host_name = db.Column(db.String(30), nullable=False)
    guest_token = db.Column(db.String(64), nullable=True)
    guest_name = db.Column(db.String(30), nullable=True)
    tasks = db.Column(db.JSON, nullable=False)
    surrendered = db.Column(db.Integer, nullable=True)
    closed = db.Column(db.Boolean, nullable=False, default=False)


class DuelAnswer(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    room_code = db.Column(db.String(6), db.ForeignKey('duel_room.code'), nullable=False, index=True)
    player = db.Column(db.Integer, nullable=False)
    seq = db.Column(db.Integer, nullable=False)
    value = db.Column(db.String(64), nullable=False)
    correct = db.Column(db.Boolean, nullable=False)
    elapsed = db.Column(db.Integer, nullable=False)
    __table_args__ = (db.UniqueConstraint('room_code', 'player', 'seq'),)


def generate_tasks():
    """Original randomized short-answer practice; no external APIs or answer bank."""
    r = random.SystemRandom()
    items = []
    def add(topic, question, answer, explanation):
        items.append(dict(topic=topic, question=question, answer=str(answer), explanation=explanation))

    a, b = r.choice([(5, 12), (6, 8), (8, 15), (9, 12), (7, 24), (12, 16)])
    add('Планиметрия', f'Катеты прямоугольного треугольника равны {a} и {b}. Найдите его площадь.',
        a*b//2, f'S = ab / 2 = {a} · {b} / 2 = {a*b//2}.')

    total = r.choice([10, 20, 25, 50])
    good = r.randint(2, total-2)
    ans = str(Decimal(good)/Decimal(total))
    add('Вероятность', f'В коробке {total} одинаковых на ощупь шаров, из них {good} синих. Наугад выбирают один шар. Найдите вероятность того, что он синий.',
        ans, f'P = {good}/{total} = {ans.replace(".", ",")}.')

    base, power, shift = r.choice([2, 3, 5]), r.randint(2, 5), r.randint(1, 8)
    add('Уравнения', f'Решите уравнение: {base}^(x + {shift}) = {base**power}.',
        power-shift, f'{base**power} = {base}^{power}, значит x + {shift} = {power}; x = {power-shift}.')

    x, k, c = r.randint(1, 8), r.randint(2, 9), r.randint(1, 9)
    add('Производная', f'Найдите значение производной функции f(x) = {k}x² + {c}x в точке x = {x}.',
        2*k*x+c, f'f′(x) = {2*k}x + {c}; f′({x}) = {2*k*x+c}.')

    price, pct = r.choice([400, 600, 800, 1200, 1500, 2400]), r.choice([10, 15, 20, 25, 30, 40])
    new = price*(100-pct)//100
    add('Прикладные задачи', f'Товар стоил {price} рублей. После снижения цены на {pct}% сколько рублей он стоит?',
        new, f'{price} · (100 − {pct}) / 100 = {new}.')
    r.shuffle(items)
    return items


def normalize_answer(raw):
    value = raw.strip().replace('−', '-').replace(',', '.').replace(' ', '')
    if not re.fullmatch(r'[+-]?(?:\d+(?:\.\d+)?|\d+/\d+)', value) or len(value) > 40:
        return None
    try:
        return Fraction(value)
    except (ValueError, ZeroDivisionError, OverflowError):
        return None


def token():
    if 'duel_token' not in session:
        session['duel_token'] = secrets.token_hex(32)
    return session['duel_token']


def get_slot(room, identity):
    if room.host_token == identity:
        return 0
    if room.guest_token == identity:
        return 1
    return None


def name_from_form():
    name = ' '.join(request.form.get('name', '').split())
    if not name or len(name) > 30 or any(ord(c) < 32 for c in name):
        return None
    return name


def get_answers(room):
    rows = DuelAnswer.query.filter_by(room_code=room.code).order_by(DuelAnswer.seq).all()
    return [[a for a in rows if a.player == slot] for slot in (0, 1)]


def phase(room, answers, t):
    if room.closed or (room.started is None and t >= room.created + LOBBY_TTL*1000):
        return 'closed'
    if room.started is None:
        return 'lobby'
    if room.surrendered is not None or t >= room.started + DURATION*1000 or all(len(a) == len(room.tasks) for a in answers):
        return 'finished'
    if t < room.started:
        return 'countdown'
    return 'playing'


def active_room():
    code = session.get('duel_room')
    room = db.session.get(DuelRoom, code) if code else None
    if room and get_slot(room, token()) is not None and phase(room, get_answers(room), now_ms()) in ('lobby', 'playing', 'countdown'):
        return room
    return None


def own_room(code):
    room = db.session.get(DuelRoom, code)
    if not room or get_slot(room, token()) is None:
        abort(404)
    return room, get_slot(room, token())


def summarize(room, slot):
    t = now_ms()
    answers = get_answers(room)
    status = phase(room, answers, t)
    players = []
    for i, name in enumerate((room.host_name, room.guest_name)):
        players.append(dict(name=name, answered=len(answers[i]), score=sum(a.correct for a in answers[i])))
    state = dict(code=room.code, player=slot, status=status, players=players,
                 total=len(room.tasks), duration=DURATION, server_now=t,
                 starts_at=room.started, ends_at=room.started + DURATION*1000 if room.started is not None else None)
    if status == 'playing' and len(answers[slot]) < len(room.tasks):
        i = len(answers[slot])
        task = room.tasks[i]
        state['question'] = dict(index=i, topic=task['topic'], text=task['question'])
    if status == 'finished':
        scores = [p['score'] for p in players]
        times = [sum(a.elapsed for a in arr if a.correct) for arr in answers]
        if room.surrendered is not None:
            winner = 1 - room.surrendered
        elif scores[0] != scores[1]:
            winner = 0 if scores[0] > scores[1] else 1
        elif scores[0] and times[0] != times[1]:
            winner = 0 if times[0] < times[1] else 1
        else:
            winner = None
        state.update(winner=winner, surrendered=room.surrendered)
        from game import record_duel_result
        state["reward_xp"] = record_duel_result(room, answers, winner)[slot]
        for i in (0, 1):
            players[i]['correct_time'] = times[i]
        by_seq = {a.seq:a for a in answers[slot]}
        state['review'] = [
            dict(topic=q['topic'], question=q['question'], expected=q['answer'], explanation=q['explanation'],
                 answer=by_seq[i].value if i in by_seq else '', correct=by_seq[i].correct if i in by_seq else False)
            for i,q in enumerate(room.tasks)
        ]
    return state


@duel.after_request
def no_cache(response):
    response.headers['Cache-Control'] = 'no-store'
    return response


@duel.get('/')
def home():
    token()
    room = active_room()
    invite = request.args.get('code', '').upper().strip()
    if not re.fullmatch(r'[A-Z2-9]{6}', invite):
        invite = ''
    return render_template('duel_home.html', active=room, invite=invite,
                           default_name=current_user.name[:30] if current_user.is_authenticated else '')


@duel.post('/create')
def create():
    prev = active_room()
    if prev:
        return redirect(url_for('duel.room', code=prev.code))
    name = name_from_form()
    if not name:
        flash('Введи имя длиной от 1 до 30 символов.', 'error')
        return redirect(url_for('duel.home'))
    # Limit room creation by browser and expire old matches to keep storage bounded.
    if DuelRoom.query.filter(DuelRoom.host_token == token(), DuelRoom.created > now_ms()-60000).count() >= 3:
        flash('Слишком много новых комнат. Подожди минуту.', 'error')
        return redirect(url_for('duel.home'))
    old = db.session.query(DuelRoom.code).filter(DuelRoom.created < now_ms()-RETENTION*1000)
    DuelAnswer.query.filter(DuelAnswer.room_code.in_(old)).delete(synchronize_session=False)
    DuelRoom.query.filter(DuelRoom.created < now_ms()-RETENTION*1000).delete(synchronize_session=False)
    db.session.commit()
    for _ in range(5):
        code = ''.join(secrets.choice(CODE_ALPHABET) for _ in range(6))
        db.session.add(DuelRoom(code=code, created=now_ms(), host_token=token(),
                               host_name=name, tasks=generate_tasks(), closed=False))
        try:
            db.session.commit()
            session['duel_room'] = code
            return redirect(url_for('duel.room', code=code))
        except IntegrityError:
            db.session.rollback()
    flash('Не удалось создать комнату. Попробуй ещё раз.', 'error')
    return redirect(url_for('duel.home'))


@duel.post('/join')
def join():
    code = request.form.get('code', '').upper().strip()
    name = name_from_form()
    room = db.session.get(DuelRoom, code) if re.fullmatch(r'[A-Z2-9]{6}', code) else None
    if room and get_slot(room, token()) is not None:
        session['duel_room'] = room.code
        return redirect(url_for('duel.room', code=room.code))
    prev = active_room()
    if prev:
        flash('Сначала заверши текущую дуэль или выйди из неё.', 'error')
        return redirect(url_for('duel.room', code=prev.code))
    if not name or not room:
        flash('Проверь имя и код комнаты.', 'error')
        return redirect(url_for('duel.home', code=code))
    # Conditional update guarantees that simultaneous join requests cannot overfill a room.
    joined = DuelRoom.query.filter(DuelRoom.code == code, DuelRoom.guest_token.is_(None),
                                   DuelRoom.started.is_(None), DuelRoom.closed.is_(False),
                                   DuelRoom.created > now_ms()-LOBBY_TTL*1000).update(
        {DuelRoom.guest_token: token(), DuelRoom.guest_name: name}, synchronize_session=False)
    db.session.commit()
    if not joined:
        flash('Комната уже занята, закрыта или срок ожидания истёк.', 'error')
        return redirect(url_for('duel.home', code=code))
    session['duel_room'] = code
    return redirect(url_for('duel.room', code=code))


@duel.get('/<code>')
def room(code):
    match, slot = own_room(code)
    session['duel_room'] = match.code
    from game import bind_duel_profile
    bind_duel_profile(match, slot)
    return render_template('duel_room.html', match_code=match.code)


@duel.get('/<code>/state')
def state(code):
    match, slot = own_room(code)
    return jsonify(summarize(match, slot))


@duel.post('/<code>/start')
def start(code):
    match, slot = own_room(code)
    if slot != 0:
        abort(403)
    t = now_ms()
    DuelRoom.query.filter(DuelRoom.code == code, DuelRoom.started.is_(None),
                          DuelRoom.closed.is_(False), DuelRoom.guest_token.is_not(None),
                          DuelRoom.created > t-LOBBY_TTL*1000).update(
        {DuelRoom.started: t+3000}, synchronize_session=False)
    db.session.commit()
    return jsonify(summarize(db.session.get(DuelRoom, code), slot))


@duel.post('/<code>/answer')
def answer(code):
    match, slot = own_room(code)
    t = now_ms()
    answers = get_answers(match)
    if phase(match, answers, t) != 'playing':
        return jsonify(summarize(match, slot))
    idx = len(answers[slot])
    if idx >= len(match.tasks) or request.form.get('index') != str(idx):
        return jsonify(summarize(match, slot))
    skip = request.form.get('skip') == '1'
    raw = request.form.get('answer', '').strip()
    value = normalize_answer(raw) if len(raw) <= 64 and not skip else None
    if not skip and value is None:
        return jsonify(error='Введи число (например, 12, −3, 0,25 или 1/4).'), 400
    db.session.add(DuelAnswer(room_code=code, player=slot, seq=idx, value='' if skip else raw,
                              correct=not skip and value == Fraction(match.tasks[idx]['answer']),
                              elapsed=t-match.started))
    try:
        db.session.commit()
    except IntegrityError:
        db.session.rollback()
    return jsonify(summarize(db.session.get(DuelRoom, code), slot))


@duel.post('/<code>/leave')
def leave(code):
    match, slot = own_room(code)
    status = phase(match, get_answers(match), now_ms())
    if status == 'lobby':
        q = DuelRoom.query.filter_by(code=code, started=None, closed=False)
        if slot == 0:
            changed = q.update({DuelRoom.closed: True}, synchronize_session=False)
        else:
            changed = q.filter_by(guest_token=token()).update({DuelRoom.guest_token: None, DuelRoom.guest_name: None}, synchronize_session=False)
        # If Start and Leave arrived together, the departing player forfeits.
        if not changed:
            DuelRoom.query.filter(DuelRoom.code == code, DuelRoom.started.is_not(None),
                                  DuelRoom.surrendered.is_(None), DuelRoom.closed.is_(False)).update(
                {DuelRoom.surrendered: slot}, synchronize_session=False)
    elif status in ('playing', 'countdown'):
        DuelRoom.query.filter_by(code=code, surrendered=None).update({DuelRoom.surrendered: slot}, synchronize_session=False)
    db.session.commit()
    if session.get('duel_room') == code:
        session.pop('duel_room', None)
    return jsonify(ok=True)


def register_duel(app):
    app.register_blueprint(duel)
