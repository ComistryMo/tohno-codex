"""Original, short Chinese lines for Hisui and Akiha. No account or clock access."""

_HISUI = {
    "starting": ("翡翠在此候命。", "请吩咐。", "我来为您引路。"),
    "thinking": ("请容我想一想。", "有一处细节……", "容我再斟酌。"),
    "working": ("正在处理。", "我会仔细核对。", "请交给我。"),
    "waiting": ("尚在等候。", "您可以先歇一会儿。", "我会留意动静。"),
    "ready": ("还有别的吩咐吗？", "我就在门外。", "需要我添茶吗？"),
    "quota": ("本周额度不足。", "请留意本周余量。"),
    "context": ("上下文快满了。", "上下文余量不多。"),
}
_HISUI_BLUSH = {
    "starting": ("……您早就到了？", "……失礼了。"),
    "thinking": ("……请容我静一静。", "……刚才想到一半。"),
    "working": ("……我会当心的。", "……请别盯着我看。"),
    "waiting": ("……陪您等一会儿。", "……我站这儿就好。"),
    "ready": ("……我脸上有东西吗？", "……您靠得太近了。", "……只是茶有点烫。"),
}
_AKIHA = {
    "starting": ("总算肯露面了？", "见了妹妹也不打招呼？", "今天可要守时哦。"),
    "thinking": ("别急着下结论。", "听听妹妹的想法如何？", "这回可别漏了细节。"),
    "working": ("这里就交给我吧。", "这处可不能马虎。", "我会逐项核对的。"),
    "waiting": ("等一等又何妨？", "陪我喝杯茶再等吧。", "别一直盯着看呀。"),
    "ready": ("还打算忙到几点？", "我可没特意等你。", "陪妹妹坐一会儿吧。"),
    "quota": ("这周的额度得省着点。", "周额度快用完了。"),
    "context": ("上下文快满了哦。", "上下文可没剩多少了。"),
}
_AKIHA_SOFT = {
    "starting": ("欢迎回来。", "今天也一起吧。"),
    "thinking": ("我们慢慢想吧。", "不用一个人发愁哦。"),
    "working": ("这次换我帮你。", "有我在，放心吧。"),
    "waiting": ("我陪你等吧。", "难得能多坐一会儿。"),
    "ready": ("今天辛苦了。", "能陪我去庭院走走吗？", "有你在，家里热闹多了。"),
}
_DAY = {
    "hisui": {
        "清晨": ("早安。该起身了。", "晨光有些刺眼。"),
        "上午": ("早安。要添茶吗？", "上午的茶还温着。"),
        "午间": ("到用午餐的时间了。", "请记得用餐。"),
        "午后": ("要用些茶点吗？", "要拉上纱帘吗？"),
        "夜晚": ("需要为您留灯吗？", "夜里有些凉。"),
        "深夜": ("夜深了，请早些歇息。", "该安寝了。"),
    },
    "akiha": {
        "清晨": ("早安，今天起得真早。", "早饭可不许省。"),
        "上午": ("上午可别只喝咖啡。", "今天也很有精神呢。"),
        "午间": ("该陪我吃午饭了吧？", "午饭要趁热吃。"),
        "午后": ("下午茶要我请几次呀？", "给你留了块点心。"),
        "夜晚": ("天都黑了，还在忙？", "晚饭可别又迟到。"),
        "深夜": ("这么晚了，还不睡？", "说好不熬夜的呢？"),
    },
}
_BREAKS = {
    "hisui": (
        "请到窗边透透气。", "您久坐了，请起来走走。", "请喝口水。", "请去趟洗手间吧。",
        "请看看窗外的远处。", "请起身舒展一下。", "不妨听一首曲子。", "要来杯咖啡吗？",
    ),
    "akiha": (
        "陪我去窗边透透气吧。", "坐了这么久，起来走走吧。", "喝口水再继续吧。", "去趟洗手间再回来吧。",
        "看看远处，歇歇眼睛吧。", "陪我起来伸个懒腰吧。", "陪我听首曲子，好吗？", "一起去喝杯咖啡吧？",
    ),
}


def _address(character, index, name):
    if character == "hisui":
        return name + "少爷"
    if character == "akiha":
        return name + "哥哥" if index % 3 == 0 else "哥哥"
    raise ValueError("Expected hisui or akiha")


def line(character, state, period, index, *, low_quota=False, high_context=False,
         blush=False, soft=False, name="Traveler"):
    """Choose by caller's rotation index. Resource warnings outrank small talk."""
    address = _address(character, index, name)
    standard, special = ((_HISUI, _HISUI_BLUSH if blush else None)
                         if character == "hisui" else (_AKIHA, _AKIHA_SOFT if soft else None))
    if low_quota or high_context:
        choices = standard["quota" if low_quota else "context"]
    elif special:
        choices = special.get(state, special["ready"])
    elif period in _DAY[character] and (state == "starting" or state == "ready") and index % 4 == 0:
        choices = _DAY[character][period]
        index //= 4
    else:
        choices = standard.get(state, standard["ready"])
    phrase = choices[index % len(choices)]
    return address + ("" if phrase.startswith("……") else "，") + phrase


def reminder(character, index, hour, name="Traveler"):
    """Use the existing clock's one-based break count. No coffee after lunch."""
    address = _address(character, index, name)
    choices = _BREAKS[character]
    action = choices[index % len(choices)]
    if "咖啡" in action and not 6 <= hour < 15:
        action = "请喝口温水。" if character == "hisui" else "喝点温水吧，我也陪你。"
    return address + "，" + action
