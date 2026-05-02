from flask import Flask, render_template, request, redirect, session, url_for, jsonify
from models import db, User, Pet, StudyTask, Record, Cat, Notebook, Inventory,Checkin
from pet_data import PETS, get_available_pets
from werkzeug.security import generate_password_hash, check_password_hash
from datetime import datetime, date, timedelta
import random
import string
import json
import os
import uuid
from sqlalchemy import func
from openai import OpenAI
from items import LOOT_TABLE, DROP_RATE, ITEM_IMAGE_MAP

app = Flask(__name__)
app.secret_key = 'study-pet-secret-key-2024'

app.config['SQLALCHEMY_DATABASE_URI'] = 'sqlite:///study_pet.db'
app.config['SQLALCHEMY_TRACK_MODIFICATIONS'] = False


# 在文件顶部创建全局客户端（你的豆包API Key）
ai_client = OpenAI(
    api_key="1daf3bb608994c95bb03716a10e68856.QQ7eiYUzKOJP3lod",
    base_url="https://open.bigmodel.cn/api/paas/v4/"
)

db.init_app(app)

ALLOWED_EXTENSIONS = {'png', 'jpg', 'jpeg', 'gif', 'webp'}

PRESET_TASKS = [
    {'subject': '语文', 'task_name': '课文朗读', 'target_minutes': 15, 'icon': '📖', 'pet_image': 'reading'},
    {'subject': '语文', 'task_name': '古诗词背诵', 'target_minutes': 20, 'icon': '📜', 'pet_image': 'memorizing'},
    {'subject': '语文', 'task_name': '阅读理解', 'target_minutes': 25, 'icon': '📝', 'pet_image': 'writing'},
    {'subject': '语文', 'task_name': '作文练习', 'target_minutes': 30, 'icon': '✏️', 'pet_image': 'writing'},
    {'subject': '数学', 'task_name': '口算练习', 'target_minutes': 10, 'icon': '🔢', 'pet_image': 'calculating'},
    {'subject': '数学', 'task_name': '应用题训练', 'target_minutes': 25, 'icon': '📐', 'pet_image': 'thinking'},
    {'subject': '数学', 'task_name': '几何绘图', 'target_minutes': 20, 'icon': '📏', 'pet_image': 'drawing'},
    {'subject': '英语', 'task_name': '单词听写', 'target_minutes': 15, 'icon': '🔤', 'pet_image': 'listening'},
    {'subject': '英语', 'task_name': '听力训练', 'target_minutes': 20, 'icon': '🎧', 'pet_image': 'listening'},
    {'subject': '英语', 'task_name': '口语朗读', 'target_minutes': 15, 'icon': '🗣️', 'pet_image': 'reading'},
    {'subject': '英语', 'task_name': '阅读理解', 'target_minutes': 25, 'icon': '📰', 'pet_image': 'reading'},
]


def generate_captcha():
    chars = string.ascii_uppercase + string.digits
    chars = chars.replace('O', '').replace('0', '').replace('I', '').replace('1', '').replace('L', '')
    return ''.join(random.choices(chars, k=4))


def init_preset_tasks(user_id):
    for task_data in PRESET_TASKS:
        if task_data['subject'] in ['语文', '数学', '英语']:
            task = StudyTask(user_id=user_id, **task_data, is_preset=True)
            db.session.add(task)
    db.session.commit()


def allowed_file(filename):
    return '.' in filename and filename.rsplit('.', 1)[1].lower() in ALLOWED_EXTENSIONS

def update_cat_status(cat):
    """根据现实时间流逝更新猫咪的饥饿值和好感度（每小时-5%，夜间22:00-6:00不计）"""
    now = datetime.now()
    if cat.last_updated is None:
        cat.last_updated = now
        db.session.commit()
        return

    # 计算从上次更新到现在经过的总分钟数
    total_minutes = 0
    current = cat.last_updated
    while current < now:
        next_minute = current + timedelta(minutes=1)
        # 如果当前分钟不在夜间22点到6点之间，则计入
        if not (22 <= current.hour or current.hour < 6):
            total_minutes += 1
        current = next_minute

    # 将分钟数转换为小时（取整数，向下取整）
    hours_passed = total_minutes // 60

    if hours_passed > 0:
        # 饥饿值每小时-5%
        cat.hunger = max(0, cat.hunger - hours_passed * 5)
        # 好感度每小时-5%
        cat.affection = max(0, cat.affection - hours_passed * 5)

        # 饥饿值低于60，扣健康度（只扣一次，直到饥饿值恢复才重置）
        if cat.hunger < 60 and not cat.hunger_deducted:
            cat.health = max(0, cat.health - 1)
            cat.hunger_deducted = True
        # 饥饿值恢复到60以上，重置扣血标记
        if cat.hunger >= 60 and cat.hunger_deducted:
            cat.hunger_deducted = False

    # 无论如何，更新最后更新时间戳
    cat.last_updated = now
    db.session.commit()
# ==================== 首页 ====================
@app.route('/')
def home():
    if 'user_id' not in session:
        return redirect(url_for('login'))

    user = db.session.get(User, session['user_id'])
    if user is None:
        session.clear()
        return redirect(url_for('login'))

    # 查询猫咪，没有则创建
    cat = Cat.query.filter_by(user_id=user.id).first()
    if cat is None:
        cat = Cat(user_id=user.id, name='伴伴')
        db.session.add(cat)
        db.session.commit()

    # 更新猫咪状态（基于时间流逝）
    update_cat_status(cat)

    # 今日数据
    today = date.today()
    today_records = Record.query.filter(
        Record.user_id == user.id,
        func.date(Record.created_at) == today
    ).all()
    today_seconds = sum(r.duration for r in today_records)
    today_hours = round(today_seconds / 3600, 1)
    today_done = sum(1 for r in today_records if r.success)

    # 连续打卡
    all_records = Record.query.filter_by(user_id=user.id).order_by(Record.created_at.desc()).all()
    streak_days = 0
    if all_records:
        streak_days = 1
        for i in range(1, len(all_records)):
            if (all_records[i-1].created_at.date() - all_records[i].created_at.date()).days == 1:
                streak_days += 1
            else:
                break

    # 推荐任务（每科随机一条）
    all_tasks = StudyTask.query.filter_by(user_id=user.id).all()
    subject_tasks_dict = {}
    for t in all_tasks:
        if t.subject not in subject_tasks_dict:
            subject_tasks_dict[t.subject] = []
        subject_tasks_dict[t.subject].append(t)

    icon_filename = {
        '语文': 'chinese', '数学': 'math', '英语': 'english',
        '生物': 'Biology', '化学': 'Chemistry', '地理': 'Geography',
        '历史': 'history', '物理': 'physics', '道法': 'Politics',
    }

    recommended_tasks = []
    for tasks in subject_tasks_dict.values():
        chosen = random.choice(tasks)
        file_name = icon_filename.get(chosen.subject, chosen.subject)
        recommended_tasks.append({
            'id': chosen.id,
            'subject': chosen.subject,
            'task_name': chosen.task_name,
            'target_minutes': chosen.target_minutes,
            'icon': chosen.icon,
            'icon_file': file_name
        })

    # 背包道具
    items = Inventory.query.filter_by(user_id=user.id).order_by(Inventory.created_at.desc()).all()

    # 检查今天是否已签到
    today_checkin = Checkin.query.filter_by(user_id=user.id, checkin_date=today).first()
    already_checked = today_checkin is not None

    return render_template('index.html',
                           user=user,
                           cat=cat,
                           today_hours=today_hours,
                           today_done=today_done,
                           streak_days=streak_days,
                           recommended_tasks=recommended_tasks,
                           icon_filename=icon_filename,
                           items=items,
                           already_checked=already_checked)   # 👈 新增这一行

# ==================== 登录 ====================
@app.route('/login', methods=['GET', 'POST'])
def login():
    if request.method == 'POST':
        username = request.form.get('username')
        password = request.form.get('password')
        user = User.query.filter_by(username=username).first()
        if user and check_password_hash(user.password, password):
            session['user_id'] = user.id
            return redirect(url_for('home'))
        return render_template('login.html', error='用户名或密码错误')
    return render_template('login.html')


# ==================== 注册 ====================
@app.route('/register', methods=['GET', 'POST'])
def register():
    if request.method == 'POST':
        username = request.form.get('username')
        nickname = request.form.get('nickname')
        password = request.form.get('password')
        password_confirm = request.form.get('password_confirm')
        captcha_input = request.form.get('captcha')

        stored_captcha = session.get('captcha', '')
        if captcha_input.upper() != stored_captcha.upper():
            session['captcha'] = generate_captcha()
            return render_template('register.html', error='验证码错误', captcha_code=session['captcha'])

        if password != password_confirm:
            session['captcha'] = generate_captcha()
            return render_template('register.html', error='两次密码不一致', captcha_code=session['captcha'])

        if User.query.filter_by(username=username).first():
            session['captcha'] = generate_captcha()
            return render_template('register.html', error='用户名已存在', captcha_code=session['captcha'])

        user = User(username=username, password=generate_password_hash(password),
                    nickname=nickname or f'学友{random.randint(1000,9999)}', gender='')
        db.session.add(user)
        db.session.flush()
        init_preset_tasks(user.id)
        db.session.commit()

        session['user_id'] = user.id
        session.pop('captcha', None)
        return redirect(url_for('home'))

    captcha_code = generate_captcha()
    session['captcha'] = captcha_code
    return render_template('register.html', captcha_code=captcha_code, error=None)


# ==================== 退出 ====================
@app.route('/logout')
def logout():
    session.clear()
    return redirect(url_for('login'))


# ==================== 验证码刷新 ====================
@app.route('/captcha/refresh')
def refresh_captcha():
    code = generate_captcha()
    session['captcha'] = code
    return jsonify({'code': code})


# ==================== 领养宠物 ====================
@app.route('/adopt-pet', methods=['GET', 'POST'])
def adopt_pet():
    if 'user_id' not in session:
        return redirect(url_for('login'))
    user = db.session.get(User, session['user_id'])
    if user is None:
        session.clear()
        return redirect(url_for('login'))
    if Pet.query.filter_by(user_id=user.id).first():
        return redirect(url_for('home'))
    pets = get_available_pets(user.gender)
    if request.method == 'POST':
        pet_choice = request.form.get('pet_choice')
        if not pet_choice or pet_choice not in PETS:
            return render_template('adopt_pet.html', pets=pets, error='请选择一只学习伙伴')
        chosen_pet = PETS[pet_choice]
        pet = Pet(user_id=user.id, pet_type=pet_choice, pet_name=chosen_pet['name'],
                  level=1, exp=0, stage=chosen_pet['career_path'][0])
        db.session.add(pet)
        db.session.commit()
        return redirect(url_for('home'))
    return render_template('adopt_pet.html', pets=pets)


# ==================== 设置页面 ====================
@app.route('/settings', methods=['GET', 'POST'])
def settings():
    if 'user_id' not in session:
        return redirect(url_for('login'))
    user = db.session.get(User, session['user_id'])
    if user is None:
        session.clear()
        return redirect(url_for('login'))

    if request.method == 'POST':
        # ----- 1. 先无条件保存个人信息（与密码完全无关） -----
        user.nickname = request.form.get('nickname', user.nickname)
        gender = request.form.get('gender', '')
        if gender in ['男', '女']:
            user.gender = gender
        user.grade = request.form.get('grade', user.grade)

        birth_year = request.form.get('birth_year')
        birth_month = request.form.get('birth_month')
        if birth_year and birth_month:
            user.birth_date = datetime(int(birth_year), int(birth_month), 1).date()

        db.session.commit()  # 个人信息已经入库

        # ----- 2. 再独立处理“选填”的密码修改 -----
        old_pw = request.form.get('old_password', '')
        new_pw = request.form.get('new_password', '')
        confirm_pw = request.form.get('confirm_password', '')

        if old_pw or new_pw or confirm_pw:  # 只有填了密码才校验
            if not check_password_hash(user.password, old_pw):
                session['flash_msg'] = '旧密码错误，个人信息已保存'
            elif not new_pw or len(new_pw) < 6:
                session['flash_msg'] = '新密码不能为空，且长度至少6位，个人信息已保存'
            elif new_pw != confirm_pw:
                session['flash_msg'] = '两次新密码不一致，个人信息已保存'
            else:
                user.password = generate_password_hash(new_pw)
                db.session.commit()
                session['flash_msg'] = '密码修改成功，个人信息已保存'

        # 无论如何，跳转回“我的”页面
        return redirect(url_for('profile'))

    return render_template('settings.html', user=user)



# ==================== 头像上传 ====================
@app.route('/upload-avatar', methods=['POST'])
def upload_avatar():
    if 'user_id' not in session:
        return jsonify({'error': '未登录'}), 401
    if 'avatar' not in request.files:
        return jsonify({'error': '没有上传文件'}), 400
    file = request.files['avatar']
    if file.filename == '':
        return jsonify({'error': '未选择文件'}), 400
    if file and allowed_file(file.filename):
        ext = file.filename.rsplit('.', 1)[1].lower()
        filename = str(uuid.uuid4()) + '.' + ext
        avatar_dir = os.path.join(app.static_folder, 'avatars')
        if not os.path.exists(avatar_dir):
            os.makedirs(avatar_dir)
        filepath = os.path.join(avatar_dir, filename)
        file.save(filepath)
        user = db.session.get(User, session['user_id'])
        if user is None:
            session.clear()
            return redirect(url_for('login'))
        if user.avatar and user.avatar != 'default':
            old_path = os.path.join(avatar_dir, user.avatar)
            if os.path.exists(old_path):
                os.remove(old_path)
        user.avatar = filename
        db.session.commit()
        return redirect(url_for('profile'))
    # 暂时忽略不支持的格式，让页面不中断
    return redirect(url_for('profile'))


# ==================== 学习页 ====================
@app.route('/study')
def study():
    if 'user_id' not in session:
        return redirect(url_for('login'))
    task_id = request.args.get('task_id')
    user = db.session.get(User, session['user_id'])
    if user is None:
        session.clear()
        return redirect(url_for('login'))
    task = None
    if task_id:
        task = StudyTask.query.filter_by(id=task_id, user_id=user.id).first()

    if not task:
        return redirect(url_for('tasks'))

    return render_template('study.html', task=task)

@app.route('/api/task/<int:task_id>/update', methods=['POST'])
def update_task(task_id):
    if 'user_id' not in session:
        return jsonify({'error': '未登录'}), 401
    task = StudyTask.query.filter_by(id=task_id, user_id=session['user_id']).first()
    if not task:
        return jsonify({'error': '任务不存在'}), 404
    task.task_name = request.form.get('task_name', task.task_name)
    target_minutes = request.form.get('target_minutes')
    if target_minutes:
        task.target_minutes = int(target_minutes)
    db.session.commit()
    return jsonify({'success': True})

@app.route('/api/subject/<subject>/rename', methods=['POST'])
def rename_subject(subject):
    if 'user_id' not in session:
        return jsonify({'error': '未登录'}), 401
    new_name = request.form.get('new_name', '').strip()
    if not new_name:
        return jsonify({'error': '新科目名不能为空'}), 400
    # 更新所有属于该科目的任务
    tasks = StudyTask.query.filter_by(user_id=session['user_id'], subject=subject).all()
    for t in tasks:
        t.subject = new_name
    # 更新用户的科目排序列表
    user = db.session.get(User, session['user_id'])
    try:
        order = json.loads(user.subject_order)
    except:
        order = []
    if subject in order:
        order[order.index(subject)] = new_name
        user.subject_order = json.dumps(order, ensure_ascii=False)
    db.session.commit()
    return jsonify({'success': True})


# ==================== 完成学习 API ====================
@app.route('/api/complete-study', methods=['POST'])
def complete_study():
    if 'user_id' not in session:
        return jsonify({'error': '未登录'}), 401

    data = request.get_json()
    task_id = data.get('task_id')
    duration_seconds = data.get('duration')
    failed = data.get('failed', False)          # 是否因时间耗尽而失败

    user = db.session.get(User, session['user_id'])
    if user is None:
        session.clear()
        return redirect(url_for('login'))

    task = StudyTask.query.filter_by(id=task_id, user_id=user.id).first()
    if not task:
        return jsonify({'error': '任务不存在'}), 404

    # 查询猫咪（没有则创建）
    cat = Cat.query.filter_by(user_id=user.id).first()
    if cat is None:
        cat = Cat(user_id=user.id, name='伴伴')
        db.session.add(cat)
        db.session.commit()

    target_seconds = task.target_minutes * 60
    success = duration_seconds <= target_seconds and not failed

    # ---------- 得分与经验规则 ----------
    if failed or duration_seconds < 60:
        # 失败 或 学习不足 1 分钟
        exp_earned = 0
        points_earned = 0
        mood_earned = -1 if failed else 0
    else:
        minutes = task.target_minutes
        if minutes <= 10:
            coefficient = 1
        elif minutes <= 20:
            coefficient = 2
        else:
            coefficient = 3
        exp_earned = coefficient
        points_earned = coefficient
        mood_earned = 2          # 成功固定心情+2

    # ---------- 保存学习记录 ----------
    record = Record(
        user_id=user.id,
        task_id=task.id,
        duration=duration_seconds,
        target_seconds=target_seconds,
        success=success,
        points_earned=points_earned,
        exp_earned=exp_earned
    )
    db.session.add(record)

    # 仅成功时标记任务完成
    if success:
        task.completed = True

    user.points += points_earned

    # ---------- 猫咪经验与状态 ----------
    cat.exp += exp_earned
    exp_needed = cat.level * 1000
    cat_leveled_up = False
    while cat.exp >= exp_needed:
        cat.level += 1
        cat.exp -= exp_needed
        exp_needed = cat.level * 1000
        cat_leveled_up = True

    # 好感度变化（失败时 mood_earned = -1）
    cat.affection = max(0, min(100, cat.affection + mood_earned))
    if cat.affection >= 80:
        cat.health = min(100, cat.health + 2)

    # ---------- 道具掉落（仅成功） ----------
    loot_name = '无'
    is_rare = False
    if success:
        # 动态掉落率
        ratio = duration_seconds / target_seconds
        if ratio <= 0.5:
            adjusted_drop_rate = DROP_RATE * 1.0
        elif ratio <= 1.0:
            adjusted_drop_rate = DROP_RATE * 2.5
        else:
            adjusted_drop_rate = DROP_RATE * 0.5
        adjusted_drop_rate = min(adjusted_drop_rate, 1.0)

        if random.random() < adjusted_drop_rate:
            loot = random.choices(LOOT_TABLE, weights=[item['weight'] for item in LOOT_TABLE], k=1)[0]
            existing = Inventory.query.filter_by(user_id=user.id, item_name=loot['name']).first()
            if existing:
                existing.quantity += 1
            else:
                new_item = Inventory(
                    user_id=user.id,
                    item_type=loot['type'],
                    item_name=loot['name'],
                    icon=loot['icon'],
                    quantity=1
                )
                db.session.add(new_item)
            loot_name = loot['name']
            is_rare = loot.get('rare', False)

    db.session.commit()

    return jsonify({
        'success': success,
        'points_earned': points_earned,
        'loot_name': loot_name,
        'is_rare': is_rare,
        'mood_earned': mood_earned,
        'cat_level': cat.level,
        'cat_exp': cat.exp,
        'cat_health': cat.health,
        'cat_hunger': cat.hunger,
        'cat_affection': cat.affection,
        'leveled_up': cat_leveled_up,
        'message': '太棒了！' if success else '没关系，下次一定可以！'
    })

# ==================== 宠物页面 ====================
@app.route('/pet')
def pet_page():
    if 'user_id' not in session:
        return redirect(url_for('login'))
    user = db.session.get(User, session['user_id'])
    if user is None:
        session.clear()
        return redirect(url_for('login'))
    cat = Cat.query.filter_by(user_id=user.id).first()
    # 如果还没有猫咪，自动创建一个（兼容老用户）
    if cat is None:
        cat = Cat(user_id=user.id, name='伴伴')
        db.session.add(cat)
        db.session.commit()
    # 获取笔记本记录（最新 20 条）
    notes = Notebook.query.filter_by(user_id=user.id).order_by(Notebook.created_at.desc()).limit(20).all()
    notes.reverse()
    # 获取背包道具（按获取时间倒序）
    items = Inventory.query.filter_by(user_id=user.id).order_by(Inventory.created_at.desc()).all()
    need_name = False  # 现在默认自动创建猫咪，不再强制起名。如需重启用，可改为检查 cat.name == '伴伴'

    # 只需要把最后查看笔记的部分改成：
    notes = Notebook.query.filter_by(user_id=user.id).order_by(Notebook.created_at.desc()).limit(20).all()
    notes.reverse()

    return render_template('pet.html', user=user, cat=cat, notes=notes, items=items)


@app.route('/api/generate-diary', methods=['POST'])
def generate_diary():
    if 'user_id' not in session:
        return jsonify({'error': '未登录'}), 401
    user_id = session['user_id']
    cat = Cat.query.filter_by(user_id=user_id).first()
    if not cat:
        return jsonify({'error': '没有猫咪'}), 404

    # 尝试AI调用，失败则使用默认语句
    diary_text = f'{cat.name}正缩在书桌边打盹，尾巴轻轻地扫着地～'
    try:
        prompt = f"""你的名字叫{cat.name}，你是一只可爱的小猫。你现在一个人在房间。主人正在学习。请用第一人称写一小段你此刻在干什么（比如在打盹、在玩毛线球、在看窗外的小鸟……），语气要慵懒、可爱，有画面感。字数在20字左右。"""
        response = ai_client.chat.completions.create(
            model="glm-4-flash",
            messages=[{"role": "user", "content": prompt}],
            max_tokens=60,
            temperature=0.9
        )
        diary_text = response.choices[0].message.content.strip()
    except Exception as e:
        print(f"生成日常活动失败: {e}")

    # 保存到数据库
    diary_note = Notebook(user_id=user_id, cat_id=cat.id, action='daily_life', item_name='', message=diary_text, is_user=False)
    db.session.add(diary_note)
    db.session.commit()

    return jsonify({'success': True, 'message': diary_text})

# ==================== AI 对话接口 ====================
@app.route('/api/chat', methods=['POST'])
def chat():
    if 'user_id' not in session:
        return jsonify({'error': '未登录'}), 401
    data = request.get_json()
    user_message = data.get('message', '').strip()
    if not user_message:
        return jsonify({'error': '消息不能为空'}), 400

    user = db.session.get(User, session['user_id'])
    pet = Pet.query.filter_by(user_id=user.id).first()
    if not pet:
        return jsonify({'reply': '你还没有宠物，去领养一只吧！', 'emotion': 'default',
                        'image': url_for('static', filename='images/pet/pet_default.png')})

    pet_info = PETS.get(pet.pet_type, {})
    pet_name = pet.pet_name
    pet_personality = pet_info.get('personality', '可爱、友善')
    pet_species = pet_info.get('species', '小伙伴')

    system_prompt = f"""你是一只名叫“{pet_name}”的{pet_species}，性格{pet_personality}。
你现在在和你的小主人对话。小主人是个学生，正在用“学习宠物”App。
请用可爱、元气、拟人化的语气回复，多用“汪！”（如果你是狗狗）或“喵~”（如果你是猫咪）等语气词，并加上一些emoji。
回复要简短有趣，像真正的宠物伙伴一样。"""

    try:
        response = ai_client.chat.completions.create(
            model="glm-4-flash",
            messages=[
                {"role": "system", "content": system_prompt},
                {"role": "user", "content": user_message}
            ],
            max_tokens=150,
            temperature=0.9
        )
        ai_reply = response.choices[0].message.content.strip()
    except Exception as e:
        ai_reply = f"汪！{pet_name}的网络好像不太好，能再说一遍吗？"
        print(f"AI接口调用失败: {e}")

    emotion = 'default'
    if any(w in ai_reply for w in ['开心', '哈哈', '太好了', '好棒', '汪！', '喵~']):
        emotion = 'happy'
    elif any(w in ai_reply for w in ['别哭', '加油', '相信你', '抱抱', '陪你']):
        emotion = 'encourage'

    chat = Chat(user_id=user.id, pet_id=pet.id, message=user_message, reply=ai_reply, emotion=emotion)
    db.session.add(chat)
    db.session.commit()

    pet_image = url_for('static', filename=f'images/pet/pet_{emotion}.png')
    return jsonify({'reply': ai_reply, 'emotion': emotion, 'image': pet_image})


# ==================== 我的页面 ====================
@app.route('/profile')
def profile():
    if 'user_id' not in session:
        return redirect(url_for('login'))

    user = db.session.get(User, session['user_id'])
    pet = Pet.query.filter_by(user_id=user.id).first()
    pet_info = PETS.get(pet.pet_type, {}) if pet else {}
    task_count = Record.query.filter_by(user_id=user.id, success=True).count()

    # ---------- 最近七天每天完成的任务数 ----------
    daily_counts = []
    day_labels = []
    today = date.today()

    for i in range(6, -1, -1):          # 从6天前到今天
        day = today - timedelta(days=i)
        count = Record.query.filter(
            Record.user_id == user.id,
            Record.success == True,
            func.date(Record.created_at) == day
        ).count()
        daily_counts.append(count)
        day_labels.append(f"{day.month}/{day.day}")   # 格式：月/日

    # 柱状图高度基准（最大值，至少为1避免除零）
    max_daily_count = max(daily_counts) if daily_counts else 0
    max_daily_count = max(max_daily_count, 1)

    return render_template('profile.html',
                           user=user,
                           pet=pet,
                           pet_info=pet_info,
                           task_count=task_count,
                           daily_counts=daily_counts,
                           day_labels=day_labels,
                           max_daily_count=max_daily_count)



# ==================== 任务页 ====================
@app.route('/tasks')
def tasks():
    if 'user_id' not in session:
        return redirect(url_for('login'))

    user = db.session.get(User, session['user_id'])
    # 获取所有科目
    all_subjects = [s[0] for s in db.session.query(StudyTask.subject).filter_by(user_id=user.id).distinct().all()]
    try:
        custom_order = json.loads(user.subject_order)
    except:
        custom_order = []
    if not custom_order:
        custom_order = ['语文', '数学', '英语']
    all_subjects.sort(key=lambda x: custom_order.index(x) if x in custom_order else 999)

    # 科目颜色
    subject_colors = {
        '语文': '#FF9F43',
        '数学': '#0ABDE3',
        '英语': '#A55EEA',
        '科学': '#2ED573',
        '历史': '#FF6348',
        '生物': '#69C496',
        '化学': '#D35400',
        '地理': '#3B7D92',
        '物理': '#8E44AD',
        '道法': '#C0392B',
    }
    # 新增：科目图标文件名映射（中文科目 -> 英文文件名，无后缀）
    icon_filename = {
        '语文': 'chinese',
        '数学': 'math',
        '英语': 'english',
        '生物': 'Biology',
        '化学': 'Chemistry',
        '地理': 'Geography',
        '历史': 'history',
        '物理': 'physics',
        '道法': 'Politics',
    }
    # 获取所有任务并转JSON
    all_tasks = StudyTask.query.filter_by(user_id=user.id).order_by(StudyTask.subject, StudyTask.id).all()
    tasks_data = [{
        'id': t.id,
        'subject': t.subject,
        'task_name': t.task_name,
        'target_minutes': t.target_minutes,
        'icon': t.icon,
        'completed': t.completed
    } for t in all_tasks]

    # 每个科目的任务数量
    subject_task_counts = {s: len([t for t in all_tasks if t.subject == s]) for s in all_subjects}

    return render_template('tasks.html',
                           user=user,
                           all_subjects=all_subjects,
                           subject_colors=subject_colors,
                           subject_task_counts=subject_task_counts,
                           icon_filename=icon_filename,
                           all_tasks_json=json.dumps(tasks_data, ensure_ascii=False))


# ==================== 任务 API ====================
@app.route('/api/task', methods=['POST'])
def api_task():
    if 'user_id' not in session:
        return jsonify({'error': '未登录'}), 401
    user_id = session['user_id']
    task_id = request.form.get('task_id')
    subject = request.form.get('subject')
    task_name = request.form.get('task_name')
    target_minutes = int(request.form.get('target_minutes', 20))
    icon = request.form.get('icon', '📖')
    pet_image = request.form.get('pet_image', 'reading')
    if task_id:
        task = StudyTask.query.filter_by(id=task_id, user_id=user_id).first()
        if task:
            task.subject, task.task_name, task.target_minutes, task.icon, task.pet_image = subject, task_name, target_minutes, icon, pet_image
    else:
        db.session.add(StudyTask(user_id=user_id, subject=subject, task_name=task_name,
                                target_minutes=target_minutes, icon=icon, pet_image=pet_image))
    db.session.commit()
    return redirect(url_for('tasks'))


@app.route('/api/task/<int:task_id>/delete', methods=['POST'])
def delete_task(task_id):
    if 'user_id' not in session:
        return jsonify({'error': '未登录'}), 401
    task = StudyTask.query.filter_by(id=task_id, user_id=session['user_id']).first()
    if task:
        db.session.delete(task)
        db.session.commit()
    return redirect(url_for('tasks'))


@app.route('/api/subject/<subject>/delete', methods=['POST'])
def delete_subject(subject):
    if 'user_id' not in session:
        return jsonify({'error': '未登录'}), 401
    # 检查科目下是否还有任务
    task_count = StudyTask.query.filter_by(user_id=session['user_id'], subject=subject).count()
    if task_count > 0:
        return jsonify({'error': f'该科目下还有 {task_count} 个任务，请先删除任务再删除科目'}), 400
    # 删除科目（实际上没有科目表，只需清除排序列表中的记录）
    user = db.session.get(User, session['user_id'])
    try:
        order = json.loads(user.subject_order)
    except:
        order = []
    if subject in order:
        order.remove(subject)
        user.subject_order = json.dumps(order, ensure_ascii=False)
        db.session.commit()
    return jsonify({'success': True})


@app.route('/api/update-subject-order', methods=['POST'])
def update_subject_order():
    if 'user_id' not in session:
        return jsonify({'error': '未登录'}), 401
    data = request.get_json()
    order = data.get('order', [])
    user = db.session.get(User, session['user_id'])
    if user is None:
        session.clear()
        return redirect(url_for('login'))
    user.subject_order = json.dumps(order, ensure_ascii=False)
    db.session.commit()
    return jsonify({'success': True})


@app.route('/api/move-subject', methods=['POST'])
def move_subject():
    if 'user_id' not in session:
        return jsonify({'error': '未登录'}), 401
    data = request.get_json()
    subject, direction = data.get('subject'), data.get('direction')
    user = db.session.get(User, session['user_id'])
    if user is None:
        session.clear()
        return redirect(url_for('login'))

    # 获取当前顺序，若无则初始化为默认顺序
    try:
        order = json.loads(user.subject_order)
    except:
        order = []
    if not order:
        order = ['语文', '数学', '英语']

    # 如果科目不在顺序中，则重新获取所有科目并按默认顺序排列
    if subject not in order:
        all_subjects = [s[0] for s in db.session.query(StudyTask.subject).filter_by(user_id=session['user_id']).distinct().all()]
        # 包含默认顺序
        default_order = ['语文', '数学', '英语']
        all_subjects.sort(key=lambda x: default_order.index(x) if x in default_order else 999)
        order = all_subjects

    try:
        idx = order.index(subject)
    except ValueError:
        return jsonify({'error': '科目不存在'}), 400

    new_idx = idx + direction
    if 0 <= new_idx < len(order):
        order[idx], order[new_idx] = order[new_idx], order[idx]
        user.subject_order = json.dumps(order, ensure_ascii=False)
        db.session.commit()
        return jsonify({'success': True})
    return jsonify({'error': '已到达边界'}), 400


# 道具使用逻辑
@app.route('/api/use-item', methods=['POST'])
def use_item():
    if 'user_id' not in session:
        return jsonify({'error': '未登录'}), 401
    item_name = request.form.get('item_name')
    user_id = session['user_id']

    item = Inventory.query.filter_by(user_id=user_id, item_name=item_name).first()
    if not item:
        return jsonify({'error': '道具不存在'}), 404

    cat = Cat.query.filter_by(user_id=user_id).first()
    if not cat:
        return jsonify({'error': '还没有猫咪'}), 400

    # 状态变化
    if item.item_type == 'food':
        cat.hunger = min(100, cat.hunger + 15)
        cat.health = min(100, cat.health + 5)
        cat.affection = min(100, cat.affection + 5)
    elif item.item_type == 'toy':
        cat.affection = min(100, cat.affection + 10)
    elif item.item_type == 'decor':
        cat.affection = min(100, cat.affection + 8)
    elif item_name == '营养液':
        cat.health = min(100, cat.health + 1)
    elif item_name == '猫薄荷':
        cat.affection = 100  # 直接拉满好感度
    else:
        cat.affection = min(100, cat.affection + 5)

    # 特效图片
    effect_image_name = ITEM_IMAGE_MAP.get(item_name, 'cat_active/cat.png')

    # 心情话语
    local_replies = {
        'food': [f'喵～ {item_name}好好吃，好幸福！', f'咪！{item_name}太美味了，主人最好了！'],
        'toy': [f'喵！{item_name}好好玩，主人再陪我玩一会儿嘛！'],
        'decor': [f'喵~戴上{item_name}我是不是变漂亮了？'],
        'rare': [f'喵呜～{item_name}太珍贵了，谢谢主人！', f'咪！感觉充满了活力！'],
    }
    replies = local_replies.get(item.item_type, [f'喵~谢谢主人送我的{item_name}！'])
    mood_text = random.choice(replies)

    # 消耗道具
    item.quantity -= 1
    if item.quantity <= 0:
        db.session.delete(item)

    db.session.commit()

    # 返回最新数据
    latest_items = Inventory.query.filter_by(user_id=user_id).order_by(Inventory.created_at.desc()).all()
    items_data = [{'item_name': i.item_name, 'icon': i.icon, 'quantity': i.quantity, 'item_type': i.item_type} for i in latest_items]

    return jsonify({
        'success': True,
        'effect_image': url_for('static', filename='images/' + effect_image_name),
        'mood_text': mood_text,
        'cat_health': cat.health,
        'cat_hunger': cat.hunger,
        'cat_affection': cat.affection,
        'items': items_data
    })

# 宠物房间
@app.route('/room')
def room():
    if 'user_id' not in session:
        return redirect(url_for('login'))
    user = db.session.get(User, session['user_id'])
    if user is None:
        session.clear()
        return redirect(url_for('login'))

    cat = Cat.query.filter_by(user_id=user.id).first()
    if cat is None:
        cat = Cat(user_id=user.id, name='伴伴')
        db.session.add(cat)
        db.session.commit()

    # 根据时间流逝更新数值
    update_cat_status(cat)

    items = Inventory.query.filter_by(user_id=user.id).order_by(Inventory.created_at.desc()).all()

    return render_template('room.html', cat=cat, items=items)


@app.route('/api/checkin', methods=['POST'])
def checkin():
    if 'user_id' not in session:
        return jsonify({'error': '未登录'}), 401

    user = db.session.get(User, session['user_id'])
    today = date.today()

    # 检查今天是否已签到
    existing = Checkin.query.filter_by(user_id=user.id, checkin_date=today).first()
    if existing:
        return jsonify({'error': '今天已经签到过啦，明天再来吧～'}), 400

    # 随机好感度 +1~3
    affection_gain = random.randint(1, 3)

    # 猫咪好感度提升
    cat = Cat.query.filter_by(user_id=user.id).first()
    if cat:
        cat.affection = min(100, cat.affection + affection_gain)

    # 随机掉落道具（同现有掉落逻辑）
    loot_name = '无'
    is_rare = False
    if random.random() < 0.6:   # 签到掉落率 60%，可根据需要调整
        loot = random.choices(LOOT_TABLE, weights=[item['weight'] for item in LOOT_TABLE], k=1)[0]
        existing_item = Inventory.query.filter_by(user_id=user.id, item_name=loot['name']).first()
        if existing_item:
            existing_item.quantity += 1
        else:
            new_item = Inventory(
                user_id=user.id,
                item_type=loot['type'],
                item_name=loot['name'],
                icon=loot['icon'],  # ✅ 使用 icon 字段
                quantity=1
            )
            db.session.add(new_item)
        loot_name = loot['name']
        is_rare = loot.get('rare', False)

    # 记录签到
    checkin_record = Checkin(user_id=user.id, checkin_date=today)
    db.session.add(checkin_record)
    db.session.commit()

    return jsonify({
        'success': True,
        'loot_name': loot_name,
        'is_rare': is_rare,
        'affection_gain': affection_gain
    })


# 新增重置签到 API
@app.route('/api/reset-checkin', methods=['POST'])
def reset_checkin():
    if 'user_id' not in session:
        return jsonify({'error': '未登录'}), 401
    user_id = session['user_id']
    today = date.today()
    # 删除今天所有的签到记录
    Checkin.query.filter_by(user_id=user_id, checkin_date=today).delete()
    db.session.commit()
    return jsonify({'success': True})

# 成就页面
@app.route('/achievements')
def achievements():
    if 'user_id' not in session:
        return redirect(url_for('login'))
    user = db.session.get(User, session['user_id'])

    # 总学习时长（秒 → 小时）
    total_seconds = db.session.query(func.sum(Record.duration)).filter_by(user_id=user.id).scalar() or 0
    total_hours = round(total_seconds / 3600, 1)

    # 总完成任务数
    total_tasks = Record.query.filter_by(user_id=user.id, success=True).count()

    # 连续打卡天数
    all_records = Record.query.filter_by(user_id=user.id).order_by(Record.created_at.desc()).all()
    streak_days = 0
    if all_records:
        streak_days = 1
        for i in range(1, len(all_records)):
            if (all_records[i - 1].created_at.date() - all_records[i].created_at.date()).days == 1:
                streak_days += 1
            else:
                break

    # 获得道具总数
    total_items = db.session.query(func.sum(Inventory.quantity)).filter_by(user_id=user.id).scalar() or 0

    # ========== 按科目统计 ==========
    # 获取所有科目
    all_subjects = [s[0] for s in db.session.query(StudyTask.subject).filter_by(user_id=user.id).distinct().all()]

    # 科目图标映射
    icon_filename = {
        '语文': 'chinese.png', '数学': 'math.png', '英语': 'english.png',
        '生物': 'Biology.png', '化学': 'Chemistry.png', '地理': 'Geography.png',
        '历史': 'history.png', '物理': 'physics.png', '道法': 'Politics.png',
    }

    subject_stats = []
    for subject in all_subjects:
        # 查询该科目下所有任务ID
        task_ids = [t.id for t in StudyTask.query.filter_by(user_id=user.id, subject=subject).all()]
        if not task_ids:
            continue

        # 该科目所有学习记录
        records = Record.query.filter(Record.user_id == user.id, Record.task_id.in_(task_ids)).all()

        # 总学习时长（秒）
        subj_seconds = sum(r.duration for r in records)
        subj_hours = round(subj_seconds / 3600, 1)

        # 完成次数（与掉落判定标准一致）
        done_count = 0
        total_count = len(records)
        for r in records:
            # 获取该记录对应的任务
            task = StudyTask.query.get(r.task_id)
            if task:
                target_seconds = task.target_minutes * 60
                # 判定标准：实际学习时间 >= 1分钟 且 在达标时间内
                if r.duration >= 60 and r.duration <= target_seconds:
                    done_count += 1

        # 完成率
        completion_rate = round(done_count / total_count * 100) if total_count > 0 else 0

        subject_stats.append({
            'name': subject,
            'icon': icon_filename.get(subject, 'default.png'),
            'hours': subj_hours,
            'completion_rate': completion_rate,
            'done_count': done_count,
            'total_count': total_count
        })

    return render_template('achievements.html',
                           total_hours=total_hours,
                           total_tasks=total_tasks,
                           streak_days=streak_days,
                           total_items=total_items,
                           subject_stats=subject_stats)

# ==================== 启动 ====================
if __name__ == '__main__':
    with app.app_context():
        db.create_all()
        print("数据库表已创建！")
    app.run(debug=True, port=5000, host='0.0.0.0')