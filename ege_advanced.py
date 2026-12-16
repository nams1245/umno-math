"""Авторские задачи профильного ЕГЭ. Независимый Blueprint, не меняет базу данных."""
import re
from fractions import Fraction
from flask import Blueprint, abort, render_template, request

bp = Blueprint('ege_advanced', __name__)
TASKS = []

def add(key, num, title, body, answer, solution, difficulty='сложный', diagram=None):
    TASKS.append(dict(key=key, num=num, title=title, body=body,
                      answer=str(answer) if answer is not None else None,
                      solution=solution, difficulty=difficulty, diagram=diagram))

# Часть 1: параметрические серии с проверяемыми точными ответами.
for i,(a,b) in enumerate([(3,4),(5,12),(8,15),(7,24),(20,21),(9,40),(12,35),(11,60)],1):
    c=(a*a+b*b)**0.5
    assert c.is_integer()
    add(f'01-{i}',1,'Прямоугольный треугольник',f'Катеты прямоугольного треугольника равны {a} и {b}. Найдите гипотенузу.',int(c),f'По теореме Пифагора c²={a}²+{b}²={a*a+b*b}; c={int(c)}.','средний','triangle')
for i,(n,d,k) in enumerate([(6,2,4),(12,3,2),(9,3,6),(10,5,8),(8,2,3),(15,5,7)],1):
    # height of parallelogram = area/base; question area
    area=n*k
    add(f'02-{i}',2,'Площадь параллелограмма',f'Основание параллелограмма равно {n}, высота, проведённая к этому основанию, равна {k}. Найдите площадь.',area,f'S=ah={n}·{k}={area}.','средний','parallelogram')
for i,(r,h) in enumerate([(3,4),(5,2),(2,9),(7,3),(4,5),(6,7)],1):
    add(f'03-{i}',3,'Объём цилиндра',f'Радиус основания цилиндра {r}, высота {h}. Найдите V/π, где V — объём цилиндра.',r*r*h,f'V=πr²h=π·{r}²·{h}={r*r*h}π, следовательно V/π={r*r*h}.','средний','cylinder')
for i,(red,blue) in enumerate([(3,7),(4,6),(9,11),(2,8),(7,13),(5,15)],1):
    frac=Fraction(red,red+blue)
    add(f'04-{i}',4,'Вероятность',f'В непрозрачном мешке {red} красных и {blue} синих шаров. Наугад достают один шар. Найдите вероятность, что он красный.',str(frac.numerator/frac.denominator),f'Всего {red+blue} шаров, благоприятных {red}. P={red}/{red+blue}={frac}= {frac.numerator/frac.denominator:g}.','средний')
for i,(p,q) in enumerate([(2,3),(3,4),(4,5),(1,6),(5,2),(6,3)],1):
    # 2 independent dice events specified by threshold combinations
    ans=Fraction(p*q,36)
    add(f'05-{i}',5,'Независимые события',f'Бросают два честных шестигранных кубика. Вероятность события A на первом кубике равна {p}/6, события B на втором — {q}/6. Найдите вероятность, что произойдут оба события.',str(float(ans)),f'Броски независимы, поэтому P(A∩B)=({p}/6)·({q}/6)={ans}={float(ans):g}.','сложный')
for i,(x,y) in enumerate([(2,13),(3,15),(4,23),(5,31),(6,39),(7,43)],1):
    # logarithmic equation log2 (t+x)= log2 y
    ans=y-x
    add(f'06-{i}',6,'Логарифмическое уравнение',f'Решите уравнение log₂(x+{x}) = log₂({y}). В ответ запишите x.',ans,f'Область определения: x>−{x}. Из равенства логарифмов x+{x}={y}, x={ans}. Условие ОДЗ выполнено.','сложный')
for i,(a,b) in enumerate([(3,4),(4,5),(6,2),(7,3),(8,4),(5,7)],1):
    # derivative f(x)=a x^2 - 2 a b x + 7; min at b
    add(f'07-{i}',7,'Производная и экстремум',f'Функция f(x)={a}x²−{2*a*b}x+7. Найдите абсциссу её точки минимума.',b,f'f′(x)={2*a}x−{2*a*b}=0 ⇔ x={b}. Поскольку a={a}>0, это точка минимума.','сложный')
for i,(a,b,t) in enumerate([(10,15,2),(12,18,3),(20,30,4),(15,25,3),(18,27,2),(30,45,2)],1):
    # task work together, answer rational
    ans=Fraction(a*b,a+b)
    add(f'08-{i}',8,'Совместная работа',f'Первая бригада выполняет работу за {a} дней, вторая — за {b} дней. За сколько дней они выполнят работу вместе?',str(float(ans)),f'За день выполняют 1/{a}+1/{b}=({a+b})/{a*b} работы. Время T=({a}·{b})/({a+b})={ans}={float(ans):g} дня.','сложный')
for i,(a,b,c) in enumerate([(2,3,5),(3,4,7),(2,5,9),(4,3,8),(5,2,7),(6,1,4)],1):
    # two sides via root of a^2+b^2 and geometric function? Instead calculate function difference
    ans=a*2+b*3+c
    add(f'09-{i}',9,'Значение функции',f'Найдите значение f(2,3), если f(x,y)={a}x+{b}y+{c}.',ans,f'Подставляем: {a}·2+{b}·3+{c}={ans}.','средний')
for i,(a,b) in enumerate([(2,5),(3,4),(4,7),(5,8),(6,11),(7,9)],1):
    # growth arithmetic progression
    ans=a+9*b
    add(f'10-{i}',10,'Арифметическая прогрессия',f'Первый член арифметической прогрессии равен {a}, разность равна {b}. Найдите десятый член.',ans,f'a₁₀=a₁+9d={a}+9·{b}={ans}.','средний')
for i,(a,b) in enumerate([(2,7),(3,8),(4,9),(5,12),(6,13),(7,14)],1):
    ans=a*b
    add(f'11-{i}',11,'Показательное уравнение',f'Решите уравнение {a}ˣ = {a**b}.',b,f'Основание {a} положительное и не равно 1. Показатели равны: x={b}.','сложный')
for i,(a,b) in enumerate([(2,3),(3,5),(4,7),(5,9),(6,11),(7,13)],1):
    ans=2*a+b
    add(f'12-{i}',12,'Производная многочлена',f'Найдите f′(1), если f(x)={a}x²+{b}x−11.',ans,f'f′(x)={2*a}x+{b}; f′(1)={2*a}+{b}={ans}.','сложный')

# Часть 2: образцы задач с развёрнутыми решениями, без ненадёжной автооценки.
advanced = [
(13,'Тригонометрическое уравнение','Решите уравнение 2sin²x−3sin x+1=0. Укажите корни из промежутка [0; 2π].','Положим t=sin x. Тогда 2t²−3t+1=(2t−1)(t−1)=0, поэтому sin x=1/2 или sin x=1. Из [0;2π] получаем x=π/6, π/2, 5π/6.','trig'),
(13,'Тригонометрическое уравнение','Решите уравнение cos 2x = sin x. Найдите корни на [0;2π].','cos 2x=1−2sin²x. При t=sin x получаем 1−2t²=t ⇒ (2t−1)(t+1)=0, t=1/2 или −1. Ответ на [0;2π]: π/6, 5π/6, 3π/2.','trig'),
(14,'Стереометрия: куб','В кубе ABCDA₁B₁C₁D₁ с ребром 6 найдите угол между диагональю AC₁ и плоскостью ABCD.','Проекция AC₁ на основание — AC=6√2. Перпендикуляр C₁C=6. tan φ=C₁C/AC=1/√2, поэтому φ=arctan(1/√2).','cube'),
(14,'Стереометрия: пирамида','В правильной четырёхугольной пирамиде сторона основания 8, высота 3. Найдите боковое ребро.','От центра O основания до вершины A основания OA=8√2/2=4√2. По теореме Пифагора SA²=SO²+OA²=9+32=41. Ответ √41.','pyramid'),
(15,'Показательное неравенство','Решите неравенство 3^(2x)−10·3^x+9 ≤ 0.','Положим t=3^x>0. Тогда t²−10t+9≤0 ⇔ (t−1)(t−9)≤0 ⇔ 1≤t≤9. Поскольку 3^x возрастает, 0≤x≤2.','algebra'),
(15,'Логарифмическое неравенство','Решите неравенство log₂(x−1)+log₂(5−x) ≥ 1.','ОДЗ 1<x<5. Сумма равна log₂((x−1)(5−x)). Получаем (x−1)(5−x)≥2, то есть x²−6x+7≤0. Корни 3±√2 лежат в ОДЗ. Ответ [3−√2;3+√2].','algebra'),
(16,'Экономическая задача','Вклад 100000 рублей ежегодно увеличивается на 10%, после чего вкладчик снимает 11000 рублей. Сколько денег останется через два года, если иных операций нет?','Первый год: 100000·1,1−11000=99000. Второй год: 99000·1,1−11000=97900. Ответ 97900 рублей.','finance'),
(16,'Кредит с равными платежами','Кредит 210000 рублей погашается двумя равными ежегодными платежами. Перед каждым платежом остаток долга увеличивается на 10%. Найдите ежегодный платёж.','Пусть платёж A. Через первый год долг 231000−A. Через второй год до платежа 1,1(231000−A), после — 1,1(231000−A)−A=0. Следовательно 254100=2,1A, A=121000 рублей.','finance'),
(17,'Планиметрия: касательная и секущая','Из точки P к окружности проведены касательная PT и секущая PAB (A ближе к P). Известно PA=4, PB=25. Найдите PT.','По теореме о касательной и секущей PT²=PA·PB=4·25=100. Отрезок PT положительный, поэтому PT=10.','circle'),
(17,'Планиметрия: высота','В прямоугольном треугольнике высота к гипотенузе делит её на отрезки 9 и 16. Найдите высоту и площадь треугольника.','По подобию прямоугольных треугольников h²=9·16=144, h=12. Гипотенуза 25. Площадь S=25·12/2=150.','triangle'),
(18,'Задача с параметром','Для каких значений a уравнение x²−2ax+4=0 имеет ровно один действительный корень?','Квадратное уравнение имеет один действительный корень при нулевом дискриминанте. D=(−2a)²−16=4(a²−4)=0 ⇔ a=±2.','algebra'),
(18,'Задача с параметром','Найдите все a, при которых уравнение |x−2|=a−x имеет ровно одно решение.','Если x≥2, то x−2=a−x ⇒ x=(a+2)/2, что допустимо при a≥2. Если x<2, то 2−x=a−x ⇒ a=2, и при a=2 подходят все x<2, то есть бесконечно много корней. Для a>2 получаем ровно один корень x=(a+2)/2; при a<2 решений нет. Ответ a>2.','algebra'),
(19,'Числа и делимость','Найдите наименьшее натуральное число, делящееся на 12 и 18 и имеющее ровно девять натуральных делителей.','Число кратно НОК(12,18)=36=2²·3². Уже 36 имеет (2+1)(2+1)=9 делителей. Любое меньшее кратное 36 невозможно. Ответ 36.','numbers'),
(19,'Целые числа','Найдите все целые x, для которых x²−5x+6<0.','Разложим: (x−2)(x−3)<0 ⇔ 2<x<3. Целых чисел в этом интервале нет. Ответ: целых решений нет.','numbers'),
]
for i,(n,title,body,solution,diagram) in enumerate(advanced,1):
    add(f'{n}-{i:02}',n,title,body,None,solution,'повышенный',diagram)
from ege_plus import TASKS as EXTRA_EGE_TASKS
TASKS.extend(dict(t) for t in EXTRA_EGE_TASKS)

# Approved EGE format: 12 short-answer types and 7 written-answer types.
# Keep the keys of existing lessons, and classify by their actual contents.
EGE_NUMBERS = tuple(range(1, 20))
SHORT_COUNT = 12

def approved_number(task):
    n = task['num']
    key = task['key']
    if n == 2:  # Existing parallelogram/circle tasks are plane geometry, not vectors.
        return 1
    if n == 7:  # Extremum problems versus finding derivative values.
        return 8 if key.startswith('plus-') else 12
    if n == 8:  # Joint work / motion.
        return 10
    if n == 9:  # Algebraic expression versus substitution in an applied formula.
        return 7 if key.startswith('plus-') else 9
    if n == 10:  # Abstract progression practice kept outside the numbered exam bank.
        return 0
    if n == 11:
        return 6
    if n == 12:
        return 12 if key.startswith('plus-') else 8
    return n

for task in TASKS:
    task['num'] = approved_number(task)

# Retain exercises from the prospective model as extra practice or regroup
# them by their mathematical content; never use them as a fictitious task 20.
for i, (values, probs, expectation) in enumerate([
    ((0,2), ('0,5','0,5'), 1), ((1,5),('0,75','0,25'),2),
    ((2,6),('0,5','0,5'),4), ((0,10),('0,7','0,3'),3),
    ((1,4),('1/3','2/3'),3), ((3,9),('0,5','0,5'),6),
], 1):
    x,y=values;p,q=probs
    add(f'2027-06-{i}',0,'Случайная величина',
        f'Случайная величина X принимает значения {x} и {y} с вероятностями {p} и {q}. Найдите математическое ожидание X.',
        expectation, f'M(X)={x}·({p})+{y}·({q})={expectation}.','средний')

for i, (a,b) in enumerate([(1,2),(2,3),(3,4),(4,1),(5,2),(6,3)],1):
    add(f'2027-12-{i}',12,'График квадратичной функции',
        f'График y=(x−{a})²+{b} — парабола. Найдите её наименьшее значение.',
        b, f'(x−{a})²≥0, равенство достигается при x={a}; минимум равен {b}.','средний')

for i, (principal,percent) in enumerate([(10000,5),(12000,10),(20000,5),(15000,20),(25000,8),(30000,10)],1):
    profit=principal*percent//100
    add(f'2027-13-{i}',10,'Личные финансы',
        f'На банковском вкладе лежит {principal} рублей. За один год банк начисляет {percent}% без дополнительных операций. Сколько рублей процентов начислит банк за год?',
        profit, f'{principal}·{percent}/100={profit} рублей.','средний')

for i,(speed,minutes) in enumerate([(40,30),(60,20),(50,24),(30,40),(80,15),(45,40)],1):
    dist=speed*minutes//60
    add(f'2027-17-{i}',0,'Математическое моделирование',
        f'Автомобиль двигался со скоростью {speed} км/ч в течение {minutes} минут. Постройте модель зависимости пути от времени при постоянной скорости, найдите пройденный путь и объясните размерности.',
        None, f'При постоянной скорости S(t)={speed}t, где t в часах. Время {minutes}/60 часа, путь {speed}·{minutes}/60={dist} км.','повышенный')

# Official type 2 — vectors. Original questions with integer answers.
for i,(ax,ay,bx,by) in enumerate([(2,3,4,-1),(3,-2,5,4),(-4,1,2,-5),(6,2,-3,4),(1,5,7,-2),(-2,-3,4,-5)],1):
    ans=ax*bx+ay*by
    add(f'ege19-02-{i}',2,'Скалярное произведение векторов',
        f'Даны векторы a=({ax}; {ay}) и b=({bx}; {by}). Найдите их скалярное произведение.',
        ans,f'a·b=({ax})·({bx})+({ay})·({by})={ans}.','средний')
for i,(a,b,c) in enumerate([(3,4,5),(5,12,13),(8,15,17)],1):
    add(f'ege19-02-length-{i}',2,'Длина вектора',f'Дан вектор a=({a}; {b}). Найдите его длину.',
        c,f'|a|=√({a}²+{b}²)=√{a*a+b*b}={c}.','средний')

# Official type 11 — reading a function graph using points on it.
for i,(k,b,x0,x) in enumerate([(2,3,4,6),(-3,4,2,5),(4,-2,3,5),(5,1,2,4),(-2,8,2,5),(3,-5,4,7)],1):
    y0=k*x0+b
    ans=k*x+b
    add(f'ege19-11-{i}',11,'График линейной функции',
        f'График линейной функции y=kx+b проходит через точки (0; {b}) и ({x0}; {y0}). Найдите значение функции при x={x}.',
        ans,f'b={b}. k=({y0}−({b}))/{x0}={k}. При x={x}: y=({k})·{x}+({b})={ans}.','средний')

# Each displayed number has tasks of the proper answer format.
assert set(t['num'] for t in TASKS if t['num']) == set(EGE_NUMBERS)
assert all((t['answer'] is not None)==(t['num']<=SHORT_COUNT) for t in TASKS if t['num'])

LOOKUP={t['key']:t for t in TASKS}
assert len(LOOKUP)==len(TASKS)

def same_answer(given, expected):
    s=str(given).strip().replace(' ','').replace(',','.').replace('−','-')
    if len(s)>80 or not re.fullmatch(r'[+-]?(?:\d+(?:\.\d+)?|\.\d+|\d+/\d+)', s):
        return False
    try:
        return abs(Fraction(s)-Fraction(str(expected))) < Fraction(1,100000000)
    except (ValueError, OverflowError, ZeroDivisionError):
        return False

@bp.get('/ege/advanced')
def index():
    num=request.args.get('number',type=int)
    if num is not None and num not in (0, *EGE_NUMBERS): abort(404)
    standard=[t for t in TASKS if t['num'] in EGE_NUMBERS]
    selected=standard if num is None else [t for t in TASKS if t['num']==num]
    return render_template('ege_advanced_index.html', tasks=selected, selected=num,
                           total=len(standard), extra_total=len(TASKS)-len(standard),
                           numbers=EGE_NUMBERS, short_count=SHORT_COUNT)

@bp.route('/ege/advanced/<key>',methods=['GET','POST'])
def detail(key):
    task=LOOKUP.get(key)
    if task is None: abort(404)
    text=''; evaluated=None; reveal=False
    if request.method=='POST':
        text=request.form.get('answer','')[:6000]
        if task['answer'] is not None:
            evaluated=same_answer(text,task['answer'])
            reveal=True
        else:
            reveal=request.form.get('action')=='reveal' and bool(text.strip())
    return render_template('ege_advanced_task.html', task=task, entered=text, evaluated=evaluated, reveal=reveal)

def register_ege(app):
    app.register_blueprint(bp)
