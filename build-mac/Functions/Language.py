"""中英文共用同一套界面。只翻译显式标记的文字，不改存档或游戏内部标识。"""
from Functions.GamePaths import SETTINGS


PREFERENCE = SETTINGS / "language.txt"


def load():
    try:
        return "zh" if PREFERENCE.read_text("utf8").strip() == "zh" else "en"
    except (OSError, UnicodeError):
        return "en"


current = load()


def toggle():
    global current
    current = "zh" if current == "en" else "en"
    try:
        PREFERENCE.parent.mkdir(exist_ok=True)
        PREFERENCE.write_text(current, "utf8")
    except OSError:
        # 只读目录仍可在本次运行中切换。
        pass


def tr(text, *values):
    # 旧的全大写翻译键对应自然大小写的英文文案，玩家输入与比分缩写不参与转换。
    if text == "GOAL":
        return "GOAL"
    if current == "zh":
        result = ZH[text]
    elif text in ("HT", "ET HT"):
        result = text
    elif text in ZH and text.isupper():
        result = text.title()
    else:
        result = text.replace("SET TO:", "Set to:")
    return result.format(*values) if values else result


def caption(page):
    title = "大头足球 7.2" if current == "zh" else "Big Head Football V7.2 by YuQirui"
    return f"{title} - {page}"


# 内置球员的初始中文名。中英文名字独立，两种语言共用一个简称。
ALIASES = {
    "Academician": "院士", "Akikawa": "明川", "Baogu": "包谷",
    "Bro.Xiang": "翔哥", "David": "大卫", "Haoyu": "浩宇",
    "Jinkai": "金凯", "Mukai": "穆凯", "Neigui": "内鬼",
    "Niupi": "牛皮", "Pengzi": "鹏仔", "Shaby": "沙比",
    "Su.0": "苏零", "Supia": "苏皮亚", "WeirdUncle": "怪叔叔",
}

ZH = {
    "Enable all": "全部启用", "Disable all": "全部禁用", "Undo all": "撤销全部",
    "Restore the players and lineup from when you opened Customs.": "恢复到本次进入自定义球员时的名单、资料和阵容。",
    "All changes undone.": "已撤销本次全部修改。",
    "Could not undo. Check the player files and folder permissions.": "撤销失败，请检查球员文件和文件夹权限。",
    "Delete “{}” now? You can undo changes until you leave Customs.": "再次确认删除“{}”？离开自定义球员页面前可撤销本次全部修改。",
    "Deep Pit": "深坑", "Bad Ground": "烂地", "Pond": "池塘",
    "Click a card to toggle it. Click one colored icon to toggle just that color.": "点击卡片启用或禁用道具，单击红绿图标可只切换该颜色。",
    "Click a card to toggle it.": "点击卡片启用或禁用道具。", "Click to toggle": "点击切换开关",
    "Off": "已禁用", "All items off": "所有道具均已禁用", "Penalty!": "点球！",
    "Reset after goal?": "进球后重置？",
    "English all caps": "英文字母全部大写",
    "Chinese font": "中文字体", "English font": "英文字体",
    "Quick pick": "快速选择", "Players": "球员", "Shirts": "球衣",
    "Settings not saved": "部分设置未能保存",
    "Reset all": "全部默认", "Defaults restored": "已恢复默认设置",
    "Double touch": "二次触球犯规",
    "Alphabet order": "按字母排序",
    "Goal size": "球门大小", "Small": "小", "Standard": "标准", "Large": "大",
    # 主界面、球衣、人物
    "Language": "切换语言", "Day / Night": "白天 / 夜晚",
    "A DJ YuQirui Product": "苞谷作品", "Big Head Football": "大头足球",
    "V7.2": "7.2 版", "Player 1": "玩家一", "Player 2": "玩家二",
    "Single game": "单场比赛", "Tournament": "锦标赛",
    "START": "开始比赛", "CUSTOMS": "自定义球员",
    "SETTINGS": "设置", "EXIT": "退出", "HELP": "帮助", "Menu": "主菜单",
    "+ ADD PLAYER": "+ 添加球员", "Barcelona": "巴塞罗那", "Brazil": "巴西",
    "Netherlands": "荷兰", "PSG_White": "巴黎圣日耳曼 · 白",
    "PSG_White_1": "巴黎圣日耳曼 · 白一", "PSG_White_2": "巴黎圣日耳曼 · 白二",
    "Man City": "曼城", "Bayern Munich": "拜仁慕尼黑", "Man United": "曼联",
    "Real Madrid": "皇家马德里", "Chelsea": "切尔西", "Juventus": "尤文图斯",
    "Inter Milan": "国际米兰", "Argentina": "阿根廷", "Spain": "西班牙",
    "PKU Women Red": "北大女足（红）", "PKU Women Black": "北大女足（黑）",
    "Li Cha Sheng": "理叉生", "Lichadi": "理叉地", "Zheng Xin She": "政信社",
    "Arsenal": "阿森纳",
    "In a match": "比赛中", "Move": "移动",
    "Kick the ball into the item to try it.": "用球击中道具，试试它的效果。",
    "Half-time break": "中场休息", "Extra time break": "加时赛中场休息",
    "First half": "上半场", "Second half": "下半场",
    "Extra time · 1st half": "加时赛上半场", "Extra time · 2nd half": "加时赛下半场",
    "Start second half": "进入下半场", "View half-time stats": "查看中场数据",
    "Half-time stats": "中场数据", "Back to half-time": "返回中场休息",
    "Played {} / {}": "已赛 {} / {}", "HT": "中场", "ET HT": "加时中场",
    "Time left": "剩余时间", "Half Time": "中场休息", "Kickoff": "开球倒计时",
    # 比赛与操作
    "MODE": "比赛模式", "Time": "计时赛", "First to {}": "先得 {} 分",
    "Free Game": "自由赛", "End match": "结束本局游戏",
    "No time or goal limit. Pause to end the match.": "不限时间和进球数，暂停后可结束本局游戏。",
    'Two legs of {}" each. Keep ends and swap venues.': '每回合 {}"，次回合保留站位，交换主客场。',
    'Two legs of {}" each. Keep the same ends.': '每回合 {}"，第二回合保持原有站位。',
    "Same ends · swap keys": "保持站位，交换按键", "Same ends · same keys": "站位和按键保持不变",
    "Swap ends in leg 2": "主客场次回合换边", "Background music": "背景音乐", "Sound effects": "音效",
    "8-key test": "八键测试", "End test": "结束测试", "Check": "按键异常",
    "Menu music, stadium ambience and Moonwalk": "菜单音乐、球场背景声和月球漫步音乐",
    "Kicks, whistles, cheers and item sounds": "击球声、哨声、欢呼与道具音效",
    "Hold all 8 keys. Red = missing or inconsistent.": "请同时按住 8 键，红色表示缺失或读数不一致。",
    "Penalty": "点球大战", "Penalties": "点球大战", "Golden Ball": "金球决胜",
    "Home & Away": "主客场比赛", "Leg {}": "第 {} 回合",
    "Venue": "主客场", "Home": "主场", "Away": "客场", "Neutral": "中立场地",
    "Home advantage": "主场优势",
    "Keep pickups after goals": "进球后保留未拾取道具",
    "Uncollected items keep their remaining time.": "未拾取的道具保留剩余时长，已生效的道具仍会重置。",
    "Away goals": "客场进球优先", "Away goals in extra time": "加时赛客场进球优先",
    "{} wins on away goals": "{}客场进球多胜利",
    "{} wins after extra time": "{}加时获胜", "{} wins on penalties": "{}点球获胜",
    "Pitch size": "球场大小", "Stadium": "球场背景",
    "P{} home": "P{} 主场", "Day {}": "日间 {}", "Night {}": "夜间 {}",
    "Center circle": "中央大圆", "Offset gates": "错位闸门", "Pinwheel": "风车",
    "Low wings": "低位双翼", "Low steps": "低位阶梯", "Low offset": "低位错落",
    "Obstacles": "场地障碍", "None": "无障碍",
    "Symmetric boards": "对称挡板", "Asymmetric boards": "不对称挡板",
    "Low ceiling · 30%": "降低顶棚 · 30%",
    "Open ceiling": "无顶场地",
    "Kick off if the ball goes out": "球出界后重新开球",
    "Out of play counts as a miss": "踢出界算罚失",
    "Ball out": "出界！",
    "Ball out · Kickoff": "球出界，重新开球",
    "Goal replay": "进球回放", "Continue": "继续", "Export video": "导出视频",
    "Click or press Enter to continue": "点击画面或按回车键继续",
    "Exporting…": "正在导出…", "Export failed": "导出失败",
    "Saved to Replays": "已保存至 Replays", "Close": "关闭",
    "Maximum": "最高",
    "Symmetric · Low": "对称 · 低密度", "Symmetric · High": "对称 · 高密度",
    "Asymmetric": "不对称",
    'Two legs of {}" each. Teams swap ends and venues.': '每回合 {}"，次回合换边并交换主客场。',
    "Best of five kicks, then sudden death.": "五轮点球后若战平，进入单轮决胜。",
    'Two legs of {}" each. Switch ends for the second leg.': '每回合 {}"，第二回合换边，按总比分决胜。',
    "The first goal wins the match.": "率先进球的一方直接获胜。",
    "First leg complete": "第一回合结束", "Start second leg": "开始第二回合",
    "Switch ends · same keys": "双方换边，按键不变",
    "Aggregate": "两回合总比分", "Agg": "总分", "Aggregate after extra time": "加时后总比分",
    "{} wins": "{}获胜", "Switch ends · swap keys": "双方换边，交换按键",
    "Swap keys in leg 2": "主客场次回合换键",
    "Extra Time": "加时赛", "Replay": "再来一局", "{} vs {}": "{} 对阵 {}",
    "Pause": "暂停", "Resume": "继续", "Jump": "跳跃",
    "Left": "左移", "Right": "右移", "Shoot": "射门",
    "Get ready!": "准备开球！",
    "Kick the ball to get items": "用球击中道具即可触发效果",
    "PAUSED": "已暂停", "Press ENTER to Resume": "按回车键继续",
    "GOAL": "GOAL", "{} scores!": "{} 进球！", "SAVED": "扑救成功！", "{}'s Turn": "轮到{}主罚",
    "Wind:>>>": "风向 >>>", "Wind:<<<": "风向 <<<",
    "FULL TIME": "全场结束", "FULL MATCH": "比赛结束",
    "{} Wins": "{}获胜", "It's a Draw": "双方战平",
    # 道具
    "Slope": "斜坡",
    "Hover to preview": "悬停预览效果",
    "Green helps your side": "绿色对本方有利",
    "Red helps your opponent": "红色对对方有利",
    "Blows right": "向右吹", "Blows left": "向左吹",
    "Preview": "效果预览", "Picked up by": "拾取方", "Back to Help": "返回帮助", "Back to Settings": "返回设置",
    "Hit an item with the ball. The last player to touch the ball gets it.": "用球击中道具，最后触球的玩家获得该道具。",
    "Ball": "足球", "Pitch": "全场",
    "P1 goal": "P1 球门", "P2 goal": "P2 球门",
    "About Items": "道具说明", "ITEMS": "道具", "OTHER ITEMS": "切换道具页",
    "BACK": "返回", "Big Goal": "球门升高", "High Jump": "跳跃增强",
    "Speed Up": "加速", "Power Shot": "强力射门", "Big Player": "球员变大",
    "Small Player": "球员缩小", "Freeze": "冰冻", "Injury": "受伤",
    "Wind": "起风", "Big Ball": "足球变大", "Bouncy Ball": "高弹球",
    "Dull Ball": "低弹球", "Rain": "下雨", "Slippery": "地面打滑",
    "Moonwalk": "月球漫步", "Moonwalk  |  1/3 gravity": "月球漫步  |  重力 1/3",
    "Sandstorm": "沙尘暴", "Streaker": "球迷闯入",
    # 设置
    "YES": "是", "NO": "否", "APPLY": "应用", "FULLSCREEN?": "全屏显示",
    "RESIZABLE WINDOW?": "允许调整窗口大小",
    "STOP TIMING WHEN GOAL?": "进球时暂停计时",
    "PAUSE WHEN MOUSE OUT OF PITCH?": "鼠标移出球场时暂停",
    'Kickoff delay (")': '开场倒计时（"）',
    "Game speed": "游戏速度", "FPS limit": "帧率上限",
    "Recommended 10–50": "建议范围 10 至 50",
    'Goal wait (")': '进球后等待（"）',
    "Display & controls": "显示与操作", "Match settings": "比赛设置",
    "Single-player keys": "单人键位",
    "Advanced settings": "高级设置", "Audio": "音频", "Fonts": "字体",
    "Keys & names": "键位与名称", "Back to settings": "返回设置",
    "Move and jump": "移动与跳跃", "Space": "空格",
    "Vs CPU   {} Move   {} Jump   {} Shoot": "对战电脑时   {} 移动   {} 跳跃   {} 射门",
    "Vs CPU   P1   A D W Space     P2   ← → ↑ P": "对战电脑时   P1   A D W 空格     P2   ← → ↑ P",
    "Choose a key to turn single-player controls back on.": "选择移动或射门键位即可重新开启单人键位。",
    "Two-player controls stay the same.": "双人对战时仍使用各自的双人键位。",
    "Matches & tournaments": "比赛与锦标赛",
    "Display names": "名称显示", "Player names": "人物名字", "Shirt names": "球衣名字",
    "Full names, short names and colors follow your choice.": "全称、简称和标志色随所选名称一起切换。",
    "Animations": "动画设置",
    "Item frequency": "道具频率", "Pickup limit": "可拾取上限",
    "Enable / disable items": "启用 / 禁用道具",
    "Very low": "极低", "Low": "低", "Medium": "中", "High": "高", "Very high": "极高",
    "Popup": "弹窗", "Banner": "横幅",
    "Goal animation": "进球动画", "End animation": "终场动画",
    # 统计
    "All periods": "全场合计",
    "Overview": "概览", "Ball in Opp's half": "球在对方半场",
    "Player in Opp's half": "球员在对方半场", "Ball's position": "球的位置",
    "Players' position": "球员的位置", "Shot map": "射门分布",
    "Penalty shot map": "点球大战射门图", "No kicks yet": "暂无点球记录",
    "Goals": "进球", "Goal": "进球", "Shot": "射门", "Kick {}": "第 {} 轮",
    "No shots yet": "暂无射门", "Hover over a shot to see its time.": "悬停在射门点上查看时间。",
    "Hover for kick details and goal replays.": "悬停查看主罚轮次与进球回放。",
    'Time (")': '时间（"）',
    "Midfield": "中线",
    "Back to break": "返回回合间休息", "Next leg": "换边", "Scroll for more": "滚轮查看更多",
    "Conversion": "命中率", "Kicks taken": "已罚点球", "Misses": "罚失次数",
    "Scored": "罚进", "Missed": "罚失", "Not taken": "未主罚",
    "No events yet": "暂无比赛事件",
    "Statistics": "比赛统计", "Penalty Shoot Out": "点球大战",
    "Game Span: {}": "比赛时长 {}", "(Extra time: {})": "（加时 {}）",
    "(R.T. {} - {})": "（常规时间 {} 比 {}）", "(P.K. {} - {})": "（点球 {} 比 {}）",
    "Score: First to {}": "抢分赛 · 先得 {} 分", "Score: Golden Ball": "抢分赛 · 金球决胜",
    "Events": "比赛事件", "Regular Time": "常规时间",
    "Ball in opp's half": "球在对方半场的时间占比",
    "Press to opp's half": "球员在对方半场的时间占比",
    "Distance Covered": "跑动距离", "Jumps": "跳跃次数",
    "Headers": "头球进球", "Header": "头球进球", "Shot goals": "射门进球",
    "Shot goal": "射门进球", "Shot conversion": "射门转化率",
    "Hover over a marker to see its time.": "悬停在标记上查看时间。",
    "Hover to replay. Click to enlarge.": "悬停回放进球，点击放大。",
    "Touches": "触球次数", "Attempts": "射门次数", "Hit Bars": "击中门框次数",
    # 球员编辑器与校验
    "LANGUAGE": "语言", "Chinese": "中文", "English": "英文",
    "Chinese name": "中文名", "English name": "英文名",
    "Short name (1–3)": "简称（1–3 位）",
    "Use 1–3 English letters for the short name.": "简称只能使用 1–3 个英文字母。",
    "English letters": "英文字母",
    "Team colors": "标志色",
    "Choose team color": "选择标志色",
    "Detect colors": "重新识别",
    "Click to edit. The two colors can match.": "点击色块可修改，两种颜色可以相同。",
    "Use 1–3 letters or digits for both languages.": "中英文共用简称，可输入 1–3 位英文字母或数字。",
    "Enter one or both names, up to 12 characters each.": "名字最多 12 个字，只填一个时会自动复制到另一栏。",
    "Use 1–3 letters (A–Z) or digits (0–9) for the short name.": "简称只能使用 1–3 位英文字母或数字。",
    "Wardrobe": "衣柜", "+ ADD OUTFIT": "+ 添加衣物",
    "A - Z": "按字母排序",
    "Click an outfit to edit it. Use the shirt arrows in the menu to wear it.":
        "点击衣物编辑，回到主菜单后用球衣两侧的箭头换装。",
    "Outfit Editor": "衣物编辑器", "Add Outfit": "添加衣物", "Edit Outfit": "编辑衣物",
    "Save Outfit": "保存衣物", "Delete Outfit": "删除衣物",
    "Cannot Save Outfit": "无法保存衣物", "Cannot Delete Outfit": "无法删除衣物",
    "One image · 72 × 64 pixels · Transparent PNG recommended":
        "只需一张图片，自动适配 72 × 64 像素，推荐透明背景。",
    "Keep at least one outfit in the wardrobe.": "衣柜中至少需要保留一件衣物。",
    "Remove “{}” from the wardrobe? The original image will be kept.":
        "确定从衣柜中删除“{}”吗？原始图片会保留。",
    "Enter both names, up to {} characters each.": "请填写中文名和英文名，每个名称最多 {} 个字。",
    "Choose an outfit image.": "请选择一张能看见衣物的图片。",
    "Player Editor": "球员编辑器", "Add Player": "添加自定义球员",
    "Click a card to edit. Choose Reorder to drag players.": "点击卡片编辑资料，点右上角「调整顺序」可拖动排序",
    "Reorder": "调整顺序", "Done": "完成", "Earlier": "前移", "Later": "后移",
    "Drag or use Earlier / Later. Order saves automatically.":
        "拖动卡片放到目标位置，或选中后点击前移、后移。顺序自动保存。",
    "Drop on a card. Scroll to change pages. Esc cancels.":
        "在目标卡片上松开，滚轮可翻页，按退出键取消拖动。",
    "Order not saved. Check folder permissions and disk space.":
        "顺序未保存，请检查游戏目录的写入权限和磁盘空间。",
    "Edit Player": "编辑球员资料", "Save Changes": "保存修改",
    "Delete Player": "删除球员", "Cannot Delete Player": "无法删除球员",
    "Keep at least one player on the roster.": "名单中至少需要保留一名球员。",
    "Remove “{}” from the roster?\nSaved data will be moved to the local Deleted folder.":
        "确定从名单中删除“{}”吗？\n已保存的资料将移至本地回收目录。",
    "Normal": "正常状态", "Goal Celebration": "进球庆祝", "Goal Conceded": "丢球状态",
    "Choose Photo": "选择照片", "+ Choose Photo": "＋ 选择照片", "Photos": "照片",
    "Flip horizontally": "水平翻转",
    "Preview shows 1P by default. Use right-facing photos. 2P is mirrored.":
        "默认1P（左侧），建议头像朝右。2P 自动镜像。",
    "All files": "所有文件", "Choose Player Color": "选择个性颜色",
    "Click a preview to change it. Photos fit within 320 × 360 pixels.":
        "点击预览可更换照片，图片将等比缩放至 320 × 360 像素的画布。",
    "Pick a Color": "点击色块选色", "Cancel": "取消", "Save Player": "保存球员",
    "Cannot Open Photo": "无法打开照片", "Cannot Save Player": "无法保存球员",
    "Choose an image under 50 megapixels.": "请选择不超过 5000 万像素的照片。",
    "Choose a valid JPG, PNG, WebP or BMP image.": "请选择有效的照片文件。",
    "Check the game folder's write permissions and available space.": "请检查游戏目录的写入权限和磁盘剩余空间。",
    "Name": "名字", "Short name": "简称",
    "{} must contain 1 to {} printable characters.": "{}需要 1 至 {} 个可显示字符。",
    "{} is already in use. Choose another.": "{}已被使用，请换一个。",
    "Choose a valid color.": "请选择有效的颜色。",
    "Choose all three photos: normal, goal celebration and goal conceded.":
        "请选择正常、进球庆祝和丢球三张照片。",
    "Keep the Resources folder next to the game.": "请将资源文件夹与游戏主程序放在同一目录。",
}
