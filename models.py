from flask_sqlalchemy import SQLAlchemy
from datetime import datetime, date

db = SQLAlchemy()


class User(db.Model):
    __tablename__ = 'users'

    id = db.Column(db.Integer, primary_key=True, autoincrement=True)
    username = db.Column(db.String(50), unique=True, nullable=False)
    password = db.Column(db.String(255), nullable=False)
    nickname = db.Column(db.String(50), default='')
    gender = db.Column(db.String(2), default='')
    birth_date = db.Column(db.Date, nullable=True)
    grade = db.Column(db.String(20), default='')        # 新增：年级
    avatar = db.Column(db.String(50), default='default') # 新增：头像标识
    points = db.Column(db.Integer, default=0)
    subject_order = db.Column(db.Text, default='[]')
    created_at = db.Column(db.DateTime, default=datetime.now)

    pet = db.relationship('Pet', backref='owner', uselist=False)


class Pet(db.Model):
    __tablename__ = 'pets'

    id = db.Column(db.Integer, primary_key=True, autoincrement=True)
    user_id = db.Column(db.Integer, db.ForeignKey('users.id'), unique=True, nullable=False)
    pet_type = db.Column(db.String(20), nullable=False)
    pet_name = db.Column(db.String(50), nullable=False)
    level = db.Column(db.Integer, default=1)
    exp = db.Column(db.Integer, default=0)
    stage = db.Column(db.String(50), default='初级')
    created_at = db.Column(db.DateTime, default=datetime.now)


class StudyTask(db.Model):
    __tablename__ = 'study_tasks'

    id = db.Column(db.Integer, primary_key=True, autoincrement=True)
    user_id = db.Column(db.Integer, db.ForeignKey('users.id'), nullable=False)
    subject = db.Column(db.String(50), nullable=False)
    task_name = db.Column(db.String(100), nullable=False)
    target_minutes = db.Column(db.Integer, default=20)
    icon = db.Column(db.String(10), default='📖')
    pet_image = db.Column(db.String(20), default='reading')
    is_preset = db.Column(db.Boolean, default=False)
    completed = db.Column(db.Boolean, default=False)  # 👈 新增


class Record(db.Model):
    __tablename__ = 'records'

    id = db.Column(db.Integer, primary_key=True, autoincrement=True)
    user_id = db.Column(db.Integer, db.ForeignKey('users.id'), nullable=False)
    task_id = db.Column(db.Integer, db.ForeignKey('study_tasks.id'), nullable=False)
    duration = db.Column(db.Integer, nullable=False)
    target_seconds = db.Column(db.Integer, nullable=False)
    success = db.Column(db.Boolean, default=False)
    points_earned = db.Column(db.Integer, default=0)
    exp_earned = db.Column(db.Integer, default=0)
    created_at = db.Column(db.DateTime, default=datetime.now)


class Notebook(db.Model):
    __tablename__ = 'notebook'
    id = db.Column(db.Integer, primary_key=True, autoincrement=True)
    user_id = db.Column(db.Integer, db.ForeignKey('users.id'), nullable=False)
    cat_id = db.Column(db.Integer, db.ForeignKey('cats.id'), nullable=True)
    action = db.Column(db.String(20), nullable=False)      # 'feed' / 'use_item'
    item_name = db.Column(db.String(50), nullable=False)   # 道具或食物名称
    message = db.Column(db.Text, nullable=False)           # 小猫的反馈话语
    created_at = db.Column(db.DateTime, default=datetime.now)
    is_user = db.Column(db.Boolean, default=False)  # True 为用户操作，False 为猫咪反馈


class Inventory(db.Model):
    __tablename__ = 'inventory'
    id = db.Column(db.Integer, primary_key=True, autoincrement=True)
    user_id = db.Column(db.Integer, db.ForeignKey('users.id'), nullable=False)
    item_type = db.Column(db.String(20), nullable=False)
    item_name = db.Column(db.String(50), nullable=False)
    icon = db.Column(db.String(100), nullable=False, default='default.png')   # 改这里
    quantity = db.Column(db.Integer, default=1)
    created_at = db.Column(db.DateTime, default=datetime.now)

class Cat(db.Model):
    __tablename__ = 'cats'

    id = db.Column(db.Integer, primary_key=True, autoincrement=True)
    user_id = db.Column(db.Integer, db.ForeignKey('users.id'), unique=True, nullable=False)
    name = db.Column(db.String(50), default='茉莉')
    level = db.Column(db.Integer, default=1)
    exp = db.Column(db.Integer, default=0)
    health = db.Column(db.Integer, default=100)
    hunger = db.Column(db.Integer, default=100)
    affection = db.Column(db.Integer, default=50)
    last_updated = db.Column(db.DateTime, default=datetime.now)        # 新增：上次更新时间
    hunger_deducted = db.Column(db.Boolean, default=False)             # 新增：是否已因低饥饿扣过健康度
    created_at = db.Column(db.DateTime, default=datetime.now)


class Checkin(db.Model):
    __tablename__ = 'checkins'

    id = db.Column(db.Integer, primary_key=True, autoincrement=True)
    user_id = db.Column(db.Integer, db.ForeignKey('users.id'), nullable=False)
    checkin_date = db.Column(db.Date, nullable=False, default=date.today)
    created_at = db.Column(db.DateTime, default=datetime.now)