"""Practice ЕГЭ mock in the approved 19-task format; no DB migrations."""
from decimal import Decimal, InvalidOperation
from flask import Blueprint, render_template, request
from ege_advanced import TASKS, same_answer, EGE_NUMBERS, SHORT_COUNT

bp=Blueprint('ege_mock',__name__)
NUMBERS=list(EGE_NUMBERS)

def short_exam_answer(task):
    """Use only short answers with a finite, reasonably short decimal representation."""
    if task['answer'] is None:
        return False
    try:
        a=Decimal(task['answer'])
        return a.is_finite() and a.normalize().as_tuple().exponent>=-6
    except (InvalidOperation, ValueError):
        return False

def tasks_for_variant(v):
    tasks=[]
    for n in NUMBERS:
        candidates=sorted((t for t in TASKS if t['num']==n and
            (short_exam_answer(t) if n<=SHORT_COUNT else t['answer'] is None)),key=lambda t:t['key'])
        assert candidates, f'No suitable task for number {n}'
        tasks.append(candidates[(v-1)%len(candidates)])
    return tasks

@bp.route('/ege/mock',methods=['GET','POST'])
def home():
    v=request.values.get('variant',type=int) or 1
    if v not in (1,2,3):v=1
    tasks=tasks_for_variant(v)
    results=None
    if request.method=='POST':
        results=[]
        for t in tasks:
            answer=request.form.get('answer_'+str(t['num']),'').strip()[:3000]
            is_correct=(same_answer(answer,t['answer']) if t['answer'] is not None else None)
            results.append({'task':t,'given':answer,'correct':is_correct})
    return render_template('ege_mock.html',tasks=tasks,variant=v,results=results,
                           short_count=SHORT_COUNT, total=len(NUMBERS))

def register_ege_mock(app):
    app.register_blueprint(bp)
