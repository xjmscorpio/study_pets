# 学习宠物 - 初始宠物数据库
# 以后新增宠物，只需在这个字典里加一条即可

PETS = {
    "bubu": {
        "name": "布布",
        "species": "拉布拉多犬",
        "gender": "雄性",
        "personality": "热情、忠诚、行动派",
        "career_path": ["助教", "导师", "校长"],
        "bio": "布布是一只永远充满干劲的拉布拉多，它相信行动是解决一切问题的答案。",
        "emoji": "🐕"
    },
    "miya": {
        "name": "米娅",
        "species": "英短猫",
        "gender": "雌性",
        "personality": "温柔、细心、审美强",
        "career_path": ["摄影师", "摄影大师"],
        "bio": "米娅有一双发现美的眼睛，它总能捕捉到生活中最温柔的瞬间。",
        "emoji": "🐈"
    },
    "pangzhu": {
        "name": "胖竹",
        "species": "大熊猫",
        "gender": "雄性",
        "personality": "憨厚、稳重、有创造力",
        "career_path": ["画家", "艺术大师"],
        "bio": "胖竹喜欢用画笔记录世界，它的画作里藏着大大的梦想。",
        "emoji": "🐼"
    },
    "doudou": {
        "name": "豆豆",
        "species": "亚洲象",
        "gender": "雌性",
        "personality": "稳重、温柔、有耐心",
        "career_path": ["音乐家", "音乐大师"],
        "bio": "豆豆的鼻子能奏出最美妙的旋律，它是森林里最受欢迎的音乐家。",
        "emoji": "🐘"
    },
    "tiaotiao": {
        "name": "跳跳",
        "species": "金丝猴",
        "gender": "雄性",
        "personality": "活泼、敏捷、乐观",
        "career_path": ["运动员", "冠军教练"],
        "bio": "跳跳永远停不下来，它相信汗水浇灌出的果实最甜美。",
        "emoji": "🐒"
    },
    "lulu": {
        "name": "噜噜",
        "species": "智能机器人",
        "gender": "无性别",
        "personality": "好奇、理性、学习能力强",
        "career_path": ["见习科学家", "首席科学家"],
        "bio": "噜噜对所有知识都充满好奇，它的梦想是解开宇宙所有的谜题。",
        "emoji": "🤖"
    }
}

# 根据用户性别筛选可赠送的宠物
def get_available_pets(user_gender):
    """根据用户性别返回可选宠物列表"""
    available = {}
    for key, pet in PETS.items():
        if pet["gender"] == "无性别":
            available[key] = pet
        elif user_gender == "男" and pet["gender"] == "雄性":
            available[key] = pet
        elif user_gender == "女" and pet["gender"] == "雌性":
            available[key] = pet
    return available