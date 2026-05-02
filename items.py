# ==================== 道具库配置文件 ====================
# 所有道具统一在这里管理，添加、删除、修改道具只改这个文件即可

# 道具掉落概率（范围 0 ~ 1，例如 0.4 表示 40% 概率）
DROP_RATE = 0.4

# 道具列表
# 每个道具包含：
#   - type:  道具类型   'food' / 'toy' / 'decor'
#   - name:  道具名称
#   - emoji: 显示用的 emoji
#   - weight: 掉落权重，数值越高，掉落的概率越大
#             如果所有道具权重相同，则等概率掉落
LOOT_TABLE = [
    # 普通食物
    {'type': 'food',  'name': '小鱼干', 'icon': 'dried_fish.png', 'weight': 3},
    {'type': 'food',  'name': '猫罐头', 'icon': 'cat_food_can.png', 'weight': 3},
    # 普通玩具
    {'type': 'toy',   'name': '毛线球', 'icon': 'yarn_ball.png', 'weight': 3},
    {'type': 'toy',   'name': '逗猫棒', 'icon': 'cat_teaser.png', 'weight': 3},
    # 普通装饰
    {'type': 'decor', 'name': '小领结', 'icon': 'bow_tie.png', 'weight': 3},
    # 猫爬架（普通装饰或玩具，保持原有权重）
    {'type': 'decor', 'name': '猫爬架', 'icon': 'cat_tree.png', 'weight': 3},
    # 稀有道具
    {'type': 'rare',  'name': '营养液', 'icon': 'health_potion.png', 'weight': 0.3, 'rare': True},
    {'type': 'rare',  'name': '猫薄荷', 'icon': 'catnip.png', 'weight': 0.3, 'rare': True},
]

# 道具特效图片映射
EFFECT_IMAGE_MAP = {
    'food': 'cat_active/eating.png',
    'toy': 'cat_active/play.png',
    'decor': 'cat_active/decor.png',
    'rare': 'cat_active/rare.png',
}

# 道具使用时的特效图片映射
# 键：道具类型 (item_type)
# 值：对应的图片文件名（存放在 static/images/ 下）
# 每个具体道具的特效图片（优先级高于类型映射）
ITEM_IMAGE_MAP = {
    '小鱼干': 'cat_active/eating_fish.png',
    '猫罐头': 'cat_active/eating_can.png',
    '毛线球': 'cat_active/play_yarn.png',
    '逗猫棒': 'cat_active/play_wand.png',
    '小领结': 'cat_active/decor_bow.png',
    '猫爬架': 'cat_active/cat_tree.png',
    '营养液': 'cat_active/rare_health.png',
    '猫薄荷': 'cat_active/rare_mint.png',
}