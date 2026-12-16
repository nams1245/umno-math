"""Solo challenge and persistent player achievements, sharing the existing Flask DB."""
import random
import secrets
from fractions import Fraction

from flask import Blueprint, abort, flash, redirect, render_template, request, session, url_for
from flask_login import current_user
from sqlalchemy.exc import IntegrityError
from app import db
from duel import (DuelRoom, get_answers, get_slot, phase, summarize,
                  generate_tasks, normalize_answer, now_ms, token)

game = Blueprint('game', __name__, url_prefix='/game')
SOLO_SECONDS = 300
LIVES = 3
RETENTION_MS = 86400000


class SoloRun(db.Model):
    id = db.Column(db.String(32), primary_key=True)
    profile = db.Column(db.String(70), nullable=False, index=True)
    created = db.Column(db.BigInteger, nullable=False)
    tasks = db.Column(db.JSON, nullable=False)
    abandoned = db.Column(db.Boolean, nullable=False, default=False)


class SoloAnswer(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    run_id = db.Column(db.String(32), db.ForeignKey('solo_run.id'), nullable=False, index=True)
    seq = db.Column(db.Integer, nullable=False)
    raw = db.Column(db.String(64), nullable=False)
    correct = db.Column(db.Boolean, nullable=False)
    elapsed = db.Column(db.Integer, nullable=False)
    __table_args__ = (db.UniqueConstraint('run_id', 'seq'),)


class GameResult(db.Model):
    source = db.Column(db.String(96), primary_key=True)
    profile = db.Column(db.String(70), nullable=False, index=True)
    mode = db.Column(db.String(8), nullable=False)
    correct = db.Column(db.Integer, nullable=False)
    streak = db.Column(db.Integer, nullable=False, default=0)
    xp = db.Column(db.Integer, nullable=False)
    won = db.Column(db.Boolean, nullable=False, default=False)
    perfect = db.Column(db.Boolean, nullable=False, default=False)
    fast = db.Column(db.Boolean, nullable=False, default=False)
    created = db.Column(db.BigInteger, nullable=False)


class DuelProfile(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    match = db.Column(db.String(32), nullable=False, index=True)
    player_token = db.Column(db.String(64), nullable=False)
    profile = db.Column(db.String(70), nullable=False)
    __table_args__ = (db.UniqueConstraint('match', 'player_token'),)


def player_profile():
    return 'u:' + str(current_user.id) if current_user.is_authenticated else 'g:' + token()


def match_id(room):
    return f'{room.code}:{room.created}'


def bind_duel_profile(room, slot):
    """Freeze the player's account/guest identity as soon as the room is entered."""
    identity = room.host_token if slot == 0 else room.guest_token
    if not identity:
        return
    key = match_id(room)
    if DuelProfile.query.filter_by(match=key, player_token=identity).first() is None:
        db.session.add(DuelProfile(match=key, player_token=identity, profile=player_profile()))
        try:
            db.session.commit()
        except IntegrityError:
            db.session.rollback()


def save_result(**values):
    """A match or run can award points only once, including concurrent requests."""
    if db.session.get(GameResult, values['source']) is not None:
        return
    db.session.add(GameResult(**values))
    try:
        db.session.commit()
    except IntegrityError:
        db.session.rollback()


def record_duel_result(room, answers, winner):
    """Award both participants when a duel reaches its authoritative result."""
    key = match_id(room)
    ids = (room.host_token, room.guest_token)
    scores = [sum(a.correct for a in arr) for arr in answers]
    profiles = []
    for identity in ids:
        owner = DuelProfile.query.filter_by(match=key, player_token=identity).first() if identity else None
        profiles.append(owner.profile if owner else ('g:' + identity if identity else None))
    contested = (all(any(a.value for a in arr) for arr in answers)
                 and room.surrendered is None and profiles[0] != profiles[1])
    created = room.created
    rewards = [0, 0]
    for i, identity in enumerate(ids):
        if not identity or not answers[i]:
            continue
        won = bool(contested and winner == i and scores[i] > 0)
        source = f'duel:{key}:{i}'
        save_result(source=source, profile=profiles[i], mode='duel',
                    correct=scores[i], streak=0, xp=10*scores[i]+20*int(won),
                    won=won, perfect=False, fast=False, created=created)
        saved = db.session.get(GameResult, source)
        rewards[i] = saved.xp if saved else 0
    return rewards


def achievements(stats):
    # icon, title, explanation, current, target
    return [
        ('★','Первый шаг','Дай первый верный ответ в игре.',stats['correct'],1),
        ('🔥','На волне','Реши 3 задания подряд без ошибок в соло.',stats['streak'],3),
        ('◆','Идеальная десятка','Заверши соло с результатом 10 из 10.',stats['perfect'],1),
        ('⚡','Молния','Реши все 10 заданий верно за 2 минуты.',stats['fast'],1),
        ('▦','Знаток','Дай 25 верных ответов в игровых режимах.',stats['correct'],25),
        ('⟳','Упорство','Заверши 5 соло-испытаний с ответами.',stats['solo'],5),
        ('⚔','Дуэлянт','Выиграй 1 завершённую дуэль.',stats['wins'],1),
        ('♛','Чемпион','Выиграй 3 завершённые дуэли.',stats['wins'],3),
    ]


def stats_for(profile, exclude=None):
    q = GameResult.query.filter_by(profile=profile)
    if exclude is not None:
        q = q.filter(GameResult.source != exclude)
    rows = q.all()
    solo = [r for r in rows if r.mode=='solo']
    stats = dict(xp=sum(r.xp for r in rows), correct=sum(r.correct for r in rows),
                 streak=max((r.streak for r in solo),default=0),
                 best=max((r.correct for r in solo),default=0),
                 perfect=sum(r.perfect for r in solo), fast=sum(r.fast for r in solo),
                 solo=len(solo), wins=sum(r.won for r in rows), duels=sum(r.mode=='duel' for r in rows))
    stats['level'] = 1 + stats['xp']//100
    stats['level_progress'] = stats['xp'] % 100
    stats['achievements'] = achievements(stats)
    stats['unlocked'] = sum(a[3]>=a[4] for a in stats['achievements'])
    return stats


def solo_tasks():
    """Ten original short-answer tasks, including harder topics in the second half."""
    r = random.SystemRandom()
    items = generate_tasks()
    extra = []
    def add(topic, question, answer, explanation):
        extra.append(dict(topic=topic,question=question,answer=str(answer),explanation=explanation))
    ax,ay,bx,by=[r.choice([-5,-4,-3,-2,-1,1,2,3,4,5]) for _ in range(4)]
    dot=ax*bx+ay*by
    add('Векторы',f'Даны векторы a = ({ax}; {ay}) и b = ({bx}; {by}). Найдите их скалярное произведение.',
        dot,f'a · b = ({ax}) · ({bx}) + ({ay}) · ({by}) = {dot}.')
    a,b,c,d=r.choice([(3,4,12,13),(2,3,6,7),(1,2,2,3),(4,4,7,9),(6,6,7,11)])
    add('Стереометрия',f'Рёбра прямоугольного параллелепипеда равны {a}, {b} и {c}. Найдите его пространственную диагональ.',
        d,f'd = √({a}² + {b}² + {c}²) = √{a*a+b*b+c*c} = {d}.')
    base,power,shift=r.choice([2,3,5]),r.randint(2,5),r.randint(2,12)
    # x + shift is positive at the constructed root.
    add('Логарифмы',f'Решите уравнение: log по основанию {base} от (x + {shift}) = {power}.',
        base**power-shift,f'x + {shift} = {base}^{power} = {base**power}; x = {base**power-shift}.')
    a,b=r.randint(2,10)*2,r.randint(2,10)*2
    add('Тригонометрия',f'Вычислите {a} cos(π/3) + {b} sin(π/6).',
        (a+b)//2,f'cos(π/3) = sin(π/6) = 1/2. Ответ: ({a} + {b})/2 = {(a+b)//2}.')
    h,k=r.randint(1,9),r.randint(-12,12)
    constant=h*h+k
    sign='+' if constant>=0 else '−'
    add('Функции',f'Найдите наименьшее значение функции f(x) = x² − {2*h}x {sign} {abs(constant)}.',
        k,f'f(x) = (x − {h})² + ({k}); минимум равен {k} при x = {h}.')
    r.shuffle(extra)
    return items+extra


def solo_answers(run):
    return SoloAnswer.query.filter_by(run_id=run.id).order_by(SoloAnswer.seq).all()


def run_stats(answers):
    streak=best=xp=correct=wrong=0
    for a in answers:
        if a.correct:
            correct+=1
            streak+=1
            best=max(best,streak)
            xp+=10+(5 if streak>=3 else 0)
        else:
            wrong+=1
            streak=0
    return dict(correct=correct,wrong=wrong,streak=streak,best=best,xp=xp,lives=max(0,LIVES-wrong))


def run_status(run, answers, t):
    if run.abandoned:
        return 'abandoned'
    if len(answers) >= len(run.tasks):
        return 'complete'
    if sum(not a.correct for a in answers)>=LIVES:
        return 'lives'
    if t >= run.created + SOLO_SECONDS*1000:
        return 'timeout'
    return 'playing'


def finish_solo(run, answers, status):
    if status in ('playing','abandoned') or not answers:
        return
    st=run_stats(answers)
    perfect=st['correct']==len(run.tasks)
    save_result(source='solo:'+run.id,profile=run.profile,mode='solo',correct=st['correct'],
                streak=st['best'],xp=st['xp'],won=False,perfect=perfect,
                fast=perfect and answers[-1].elapsed<=120000,created=run.created)


def latest_run(profile):
    return SoloRun.query.filter_by(profile=profile,abandoned=False).order_by(SoloRun.created.desc()).first()


def own_run(id):
    run=db.session.get(SoloRun,id)
    if not run or run.profile!=player_profile():
        abort(404)
    return run


@game.after_request
def no_cache(response):
    response.headers['Cache-Control']='no-store'
    return response


@game.get('/')
def home():
    profile=player_profile()
    run=latest_run(profile)
    active=None
    if run:
        answers=solo_answers(run)
        status=run_status(run,answers,now_ms())
        if status=='playing':
            active=run.id
        else:
            finish_solo(run,answers,status)
    # If this player left a duel page before the timer expired, settle it on their return.
    code=session.get('duel_room')
    room=db.session.get(DuelRoom,code) if code else None
    if room:
        slot=get_slot(room,token())
        if slot is not None and phase(room,get_answers(room),now_ms())=='finished':
            summarize(room,slot)
    return render_template('game_home.html',stats=stats_for(profile),active=active)


@game.post('/start')
def start():
    profile=player_profile()
    prev=latest_run(profile)
    if prev:
        answers=solo_answers(prev)
        status=run_status(prev,answers,now_ms())
        if status=='playing':
            return redirect(url_for('game.play',id=prev.id))
        finish_solo(prev,answers,status)
    if SoloRun.query.filter(SoloRun.profile==profile,SoloRun.created>now_ms()-60000).count()>=5:
        flash('Подожди минуту перед новым испытанием.','error')
        return redirect(url_for('game.home'))
    old=db.session.query(SoloRun.id).filter(SoloRun.created<now_ms()-RETENTION_MS)
    SoloAnswer.query.filter(SoloAnswer.run_id.in_(old)).delete(synchronize_session=False)
    SoloRun.query.filter(SoloRun.created<now_ms()-RETENTION_MS).delete(synchronize_session=False)
    run=SoloRun(id=secrets.token_urlsafe(18),profile=profile,created=now_ms(),tasks=solo_tasks(),abandoned=False)
    db.session.add(run)
    db.session.commit()
    return redirect(url_for('game.play',id=run.id))


@game.get('/solo/<id>')
def play(id):
    run=own_run(id)
    answers=solo_answers(run)
    t=now_ms()
    status=run_status(run,answers,t)
    if status=='abandoned':
        return redirect(url_for('game.home'))
    st=run_stats(answers)
    end=run.created+SOLO_SECONDS*1000
    if status!='playing':
        finish_solo(run,answers,status)
        profile=run.profile
        stats=stats_for(profile)
        before=stats_for(profile,exclude='solo:'+run.id)
        unlocked=[a for a,b in zip(stats['achievements'],before['achievements']) if a[3]>=a[4] and b[3]<b[4]]
        by_seq={a.seq:a for a in answers}
        review=[dict(task=q,answer=by_seq.get(i)) for i,q in enumerate(run.tasks)]
        return render_template('game_result.html',run=run,status=status,stats=stats,st=st,
                               unlocked=unlocked,review=review)
    i=len(answers)
    previous=answers[-1] if answers else None
    return render_template('game_play.html',run=run,st=st,index=i,task=run.tasks[i],
                           previous=previous,previous_task=run.tasks[i-1] if i else None,
                           remaining=max(0,end-t),seconds=SOLO_SECONDS)


@game.post('/solo/<id>/answer')
def answer(id):
    run=own_run(id)
    answers=solo_answers(run)
    t=now_ms()
    i=len(answers)
    if run_status(run,answers,t)!='playing' or request.form.get('index')!=str(i):
        return redirect(url_for('game.play',id=id))
    skip=request.form.get('skip')=='1'
    raw=request.form.get('answer','').strip()
    value=normalize_answer(raw) if len(raw)<=64 and not skip else None
    if value is None and not skip:
        flash('Введи число, например 12, −3, 0,25 или 1/4.','error')
        return redirect(url_for('game.play',id=id))
    db.session.add(SoloAnswer(run_id=id,seq=i,raw='' if skip else raw,
                              correct=not skip and value==Fraction(run.tasks[i]['answer']),elapsed=t-run.created))
    try:
        db.session.commit()
    except IntegrityError:
        db.session.rollback()
    run = own_run(id)
    answers = solo_answers(run)
    finish_solo(run, answers, run_status(run, answers, now_ms()))
    return redirect(url_for('game.play',id=id))


@game.post('/solo/<id>/leave')
def leave(id):
    run=own_run(id)
    answers=solo_answers(run)
    status=run_status(run,answers,now_ms())
    if status=='playing':
        run.abandoned=True
        db.session.commit()
    else:
        finish_solo(run,answers,status)
    return redirect(url_for('game.home'))


def register_game(app):
    app.register_blueprint(game)
