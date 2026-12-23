"""Does the Vietnamese say what the English says? The checks a glossary cannot do: numbers, negation, opposites, missing accents, text left in
English. Plain word lists, no model, so they only catch clear cases; `error` is kept for findings that were almost always right on 19,500
human translations of desktop software, the rest is `warn`."""
from __future__ import annotations

import re

VI_CHARS = re.compile(r"[àáạảãâầấậẩẫăằắặẳẵèéẹẻẽêềếệểễìíịỉĩòóọỏõôồốộổỗơờớợởỡùúụủũưừứựửữỳýỵỷỹđ]", re.I)  # core.py has the same; it imports this module

# ---------------- numbers ----------------
NUM = re.compile(r"\d+(?:[.,]\d+)*")
EN_WORDS = {0: "zero|no", 1: "one|once|single|first|an?|each|per", 2: "two|twice|second|double|dual|both|pair|half", 3: "three|third|triple", 4: "four|fourth|quarter|quad",
            5: "five|fifth", 6: "six|sixth", 7: "seven|seventh", 8: "eight|eighth", 9: "nine|ninth", 10: "ten|tenth", 12: "twelve|dozen"}
VI_WORDS = {0: "không", 1: "một|nhất|đầu", 2: "hai|nhì|đôi|kép|nửa", 3: "ba", 4: "bốn|tư", 5: "năm", 6: "sáu", 7: "bảy", 8: "tám", 9: "chín", 10: "mười", 100: "trăm", 1000: "nghìn|ngàn"}


def _values(s: str) -> set[float]:
    """What "1.000" may mean: 1 or 1000. Both spellings of decimals and thousands occur in Vietnamese."""
    out = {float(re.sub(r"[.,]", "", s))} if re.fullmatch(r"\d{1,3}([.,]\d{3})+", s) else set()
    if re.fullmatch(r"\d+([.,]\d+)?", s):
        out.add(float(s.replace(",", ".")))
    return out or {hash(s) * 1.0}  # 192.168.0.1: only equal to itself


def _numbers(en: str, vi: str) -> dict | None:
    en, vi = (x.translate({178: "2", 179: "3"}) for x in (en, vi))  # m²
    a, b = [(x, _values(x)) for x in NUM.findall(en)], [(x, _values(x)) for x in NUM.findall(vi)]
    said = lambda values, words, text: any(re.search(rf"(?<!\w)(?:{words[int(v)]})(?!\w)", text, re.I) for v in values if v in words)
    lost = [x for x, v in a if not any(v & w for _, w in b) and not said(v, VI_WORDS, vi)]
    new = [x for x, v in b if not any(v & w for _, w in a) and not said(v, EN_WORDS, en)]
    if not lost and not new:
        return None
    return {"type": "number", **({} if lost else {"severity": "warn"}), "en": lost, "vi": new, "why": "số trong bản dịch khác bản gốc"}


# ---------------- negation ----------------
NOT_EN = re.compile(r"\b(?:not|cannot|never|without|w/o|unable|none|neither|nor|no)\b|n['’]t\b", re.I)
NOT_ONLY = re.compile(r"\bnot only\b|\bor not\b|\bwhy not\b|\bno\.?\s*\d|\bif not\b|\bno problem\b|\bnot? ?later\b", re.I)
FORBID = re.compile(r"^no [a-z]{3}|^(?:please )?(?:do not|don['’]t|never)\b|\b(?:must|should|can|could|will|does|do) ?not\b|\bnot (?:possible|allowed|supported|available|compatible|recommended|recorded|saved|displayed|used|be)\b|\b(?:can|won|doesn|don|couldn|shouldn|mustn)['’]t\b|\bunable to\b", re.I)
DONT = re.compile(r"(?:^|[.!?]\s+)(?:please )?(?:do not|don['’]t|never)\b(?! \w+ (?:display|show|notif))", re.I)
DONT_VI = re.compile(r"(?<!\w)(?:không|đừng|chớ|cấm|chẳng|tránh|chưa)(?!\w)", re.I)
AVOID_EN = re.compile(r"\b(?:avoid|prevent|refrain|prohibit|forbid|disallow|ban|stop|only|unless|deny|exclude|skip|ignore|disable)\w*|\boff\b", re.I)
FORBIDS_VI = re.compile(r"^(?:vui lòng |xin |hãy )?(?:đừng|không được|không nên|cấm)(?!\w)", re.I)
NOT_VI = re.compile(r"(?<!\w)(?:không|chưa|đừng|chớ|cấm|chẳng|vô|miễn|thiếu|hết|mất|trừ|khỏi|tránh|phi|lỗi|hỏng|thất bại|bỏ|tắt|ngoài|khó|bất|ngừng|dừng|từ chối|ngăn|hủy|ngưng|ẩn|trống|rỗng)(?!\w)", re.I)
SOFT_EN = re.compile(r"\b(?:un|in|im|ir|il|non|dis|mis|ab)-?\w{3,}|less\b|\b(?:fail\w*|error|wrong|bad|bare|missing|off|empty|avoid\w*|prevent\w*|stop\w*|lost|lose|expired|only|unless|until|before|yet|space|air\w*|aero\w*|else|otherwise"
                     r"|instead|hard|blank|zero|lack\w*|ignor\w*|skip\w*|cancel\w*|mut\w+|silen\w+|quiet\w*|refus\w*|reject\w*|den\w+|den(?:y|ied)|free|raw|whether|if|too|exceed\w*|leave|exclud\w*|except\w*|clear|remove\w*|drop\w*|cord\w*|broken|corrupt\w*|out of|keep|void|null|other|hidden|hide|still|rather|loose|orphan\w*|stale|vacuum|anonym\w*|plain|lossy|sync\w*|any)\b", re.I)
NOT_THERE = re.compile(r"(?<!\w)(?:không|chưa|đừng)(?!\w)(?! (?:gian|dây|khí|quân|trung|kích|giới hạn))", re.I)


def _negation(en: str, vi: str) -> dict | None:
    if NOT_EN.search(NOT_ONLY.sub(" ", en)):
        if not (NOT_VI if not DONT.search(en) else DONT_VI).search(vi):
            return {"type": "negation", **({} if FORBID.search(en) else {"severity": "warn"}), "why": "bản gốc phủ định, bản dịch thì không"}
    elif FORBIDS_VI.search(vi) and not AVOID_EN.search(en):
        return {"type": "negation", "why": "bản dịch cấm, bản gốc thì không"}
    elif not SOFT_EN.search(en) and not en.rstrip().endswith("?") and NOT_THERE.search(vi) and not re.search(r"(?<!\w)(?:hay|hoặc) không|hàng không|trên không", vi, re.I):
        return {"type": "negation", "severity": "warn", "why": "bản dịch phủ định, bản gốc thì không"}
    return None


# ---------------- opposites ----------------
# One line per side: English | Vietnamese that says so | more Vietnamese that is fine for it. A finding needs the English of one side only,
# none of its Vietnamese, and the second column of the other side.
PAIRS = """
enabl(e|ed|es|ing)|activat(e|ed|es|ing)|(turn|switch|power)(ed|s|ing)? (\\w+ ){0,3}on | bật|kích hoạt|cho phép | mở|khởi động|dùng|sử dụng|hiệu lực|có thể|hoạt động|được|cho
disabl(e|ed|es|ing)|deactivat(e|ed|es|ing)|(turn|switch|power|shut)(ed|s|ing)? (\\w+ ){0,3}(off|down) | tắt|vô hiệu | ngừng|dừng|không|đừng|chưa|ngắt|khóa|cấm|hủy|huỷ|bỏ

full|charged | đầy | toàn|đủ|kín|hết|trọn|cả|hoàn|tối đa
empty|exhausted|depleted | trống|rỗng|cạn|kiệt | hết|không|chưa

delet(e|ed|es|ing)|eras(e|ed|es|ing) | xóa|xoá | bỏ|gỡ|loại|hủy|huỷ
keep|kept|retain(ed)?|preserve[ds]? | giữ | bảo|luôn|vẫn|để|còn|đừng|không|lưu

remov(e|ed|es|ing) | xóa|xoá|gỡ|tháo | bỏ|rút|loại|hủy|huỷ|khử|lấy|trừ|cắt|dỡ|dời|đã được
add(ed|s|ing)?|insert(ed|s|ing)? | thêm|lắp|cắm | chèn|gắn|đưa|cho|bổ sung|đặt|cộng|nhập|lồng

unlock(ed|s|ing)? | mở khóa|mở khoá | bỏ|mở|không|tháo
lock(ed|s|ing)? | khóa|khoá | chốt|giữ|cố định

connect(ed|s|ing|ion)? | kết nối | nối|gắn|cắm|mạng
disconnect(ed|s|ing|ion)?|lost|losing|interrupt(ed|ion)?|error|fail(ed|s|ure)?|drop(ped)? | ngắt|mất kết nối | bỏ|hủy|huỷ|tháo|rút|không|chưa|dừng|thôi

increas(e|ed|es|ing) | tăng | nâng|thêm|lớn|cao|hơn
decreas(e|ed|es|ing)|reduc(e|ed|es|ing|tion) | giảm | hạ|bớt|thấp|khử|ít|nhỏ|thu|rút|chống

start(ed|s|ing)?|begin(s|ning)? | bắt đầu | khởi|chạy|mở|đầu|vào|bật|từ|lúc|tiếp
stop(ped|ping)?|finish(ed|es|ing)?|paus(e|ed|es|ing) | dừng|ngừng|kết thúc | hoàn|xong|cuối|ngưng|đã|thôi|tắt|hết|khẩu|nấc|bước

open(ed|s|ing)? | mở | hở|đang|vào
clos(e|ed|es|ing) | đóng | khép|tắt|gần|kín|thoát|đang

left | trái | còn|bỏ|để|rời|lại|l
right | phải | đúng|quyền|r|ngay|bản quyền

before | trước | chưa|đến
after | sau | rồi|xong|tiếp

max(imum|\\.)?|highest|largest | tối đa|lớn nhất|cao nhất | cực|nhiều nhất|đa|tận|hết|nhất|max
min(imum|\\.)?|lowest|smallest | tối thiểu|nhỏ nhất|thấp nhất | cực|ít nhất|nhất|phút|min|thiểu

white | trắng | w|giấy|wb
black | đen | tối|b

bright(er|est|ness)?|lighter | sáng | chói|rực|tươi
dark(er|est|ness)?|dim(mer|med)? | tối | mờ|đậm|sẫm|giảm|đen|thẫm

internal | trong|nội bộ | bên|gắn|máy
external | ngoài | rời|ngoại

front | trước | mặt|đầu
rear | sau | cuối|lưng

next | tiếp|kế|sau | tới|cạnh|gần|dưới|bên
previous | trước | vừa|cũ|lùi|rồi

upload(ed|s|ing)? | tải lên | lên|gửi|tải
download(ed|s|ing)? | tải về|tải xuống | về|xuống|tải|nạp

send(s|ing)?|sent | gửi|gởi | phát|truyền|chuyển|đưa
receiv(e|ed|es|ing) | nhận | thu|được

show(n|s|ing|ed)?|display(ed|s|ing)? | hiện|hiển thị | xem|trình|màn|chiếu|bày|cho|chỉ|bật|thấy
hid(e|es|ing|den) | ẩn|giấu | che|không|tắt

allow(ed|s|ing)?|permit(ted|s)? | cho phép | cho|được|phép|có thể
den(y|ied|ies)|reject(ed|s)?|prohibit(ed|s)?|forbid(den)? | từ chối|cấm | không|chặn|bác|bị

horizontal(ly)?|landscape | ngang | phong cảnh|hoành|nằm
vertical(ly)?|portrait | dọc|đứng | chân dung|tung

fast(er|est)? | nhanh | tốc|mau|cao
slow(er|est|ly)? | chậm | lâu|thấp

high(er|est)? | cao | lớn|nhiều|mạnh|hơn|tốt|rất|nặng
low(er|est)? | thấp | nhỏ|ít|yếu|dưới|kém|hạ|giảm|hết|sắp|nhẹ

success(ful|fully)?|succeeded | thành công | được|đã|xong|tốt
fail(ed|s|ure|ing)?|unsuccessful | thất bại | lỗi|không|hỏng|chưa|sai|bị|gặp

manual(ly)? | thủ công | tay|tự|hướng dẫn|sổ|riêng|mf
auto(matic|matically)? | tự động | tự|auto|af

daylight|daytime | ban ngày | ngày|trời|nắng
night | đêm|ban đêm | tối

faces?|humans?|person|people | khuôn mặt|người | mặt|dân|ai
animals?|birds?|insects?|pets? | động vật|chim|côn trùng | thú|chó|mèo|vật nuôi|con
"""
_rx = lambda s: re.compile(rf"(?<![\w-])(?:{s})(?![\w-])", re.I)


def _sides() -> list[tuple]:
    out = []
    for pair in PAIRS.strip().split("\n\n"):
        two = []
        for line in pair.splitlines():
            en, clear, fine = line.split(" | ")
            two.append((_rx(en), _rx(clear), _rx(f"{clear}|{fine}")))
        out += [(two[0], two[1]), (two[1], two[0])]
    return out


SIDES = _sides()
ON_OFF = re.compile(r"\bon\s*(?:/|and|or|&)\s*off\b|\boff\s*(?:/|and|or|&|then)\s*(?:back )?on\b", re.I)


def _opposite(en: str, vi: str) -> dict | None:
    if ON_OFF.search(en):
        gone = [w for w, rx in (("bật", "bật|mở|khởi động|on"), ("tắt", "tắt|đóng|ngắt|off")) if not _rx(rx).search(vi)]
        return {"type": "opposite", "en": "on/off", "missing": gone, "why": "bản gốc nói cả bật lẫn tắt"} if len(gone) == 1 else None
    if NOT_EN.search(en):  # "cannot connect" may well be "mất kết nối"
        return None
    for mine, other in SIDES:
        m = mine[0].search(en)
        if m and not other[0].search(en):
            o = other[1].search(vi)
            if o and not mine[2].search(other[1].sub(" ", vi)):  # "mở khóa" does not say "khóa"
                return {"type": "opposite", "en": m.group(0), "vi": o.group(0), "why": f"\"{o.group(0)}\" trái nghĩa với \"{m.group(0)}\""}
    return None


# ---------------- accents ----------------
SYLLABLE = re.compile(r"(?:b|c|ch|d|g|gh|gi|h|k|kh|l|m|n|ng|ngh|nh|p|ph|qu|r|s|t|th|tr|v|x)?(?:a|ai|ao|au|ay|e|eo|i|ia|ie|ieu|iu|o|oa|oai|oay|oe|oi|u|ua|ue|ui|uo|uoi|uu|uy|uya|uye|uyu|y|ye|yeu)(?:c|ch|m|n|ng|nh|p|t)?")
# Vietnamese spelling never leaves these without a mark: a syllable ending in c, ch, p, t has a tone; iê, yê, uô, ươ, uê, ưu have their hats.
NEVER = re.compile(r".*(?:[aeiouy](?:c|ch|p|t)|(?<!q)u[oeu](?:i|n|ng|m)?|(?<!g)ie(?:u|n|ng|m)?|uye(?:n)?|ye(?:u|n|m)?)")
LOAN = set("bit net set sec pit top lot tap stop step pop clip chip chat web fax box pic pet tip mic mac pat hip hop rap cat cup cut dot hot pat pit pot rap rep sip sit tip".split())
# Of the others, these are words as they stand
PLAIN = set("""a ai am an anh ao au ba bai ban bang bao bay be bi bia binh bo bom bon bong bu bung buon ca cai cam can cang canh cao cau cay cen cha chai chan chang chanh chao che chen cheo chi chia
chim cho choi chu chua chui chung co coi com con cong cu cua cung da dai dan danh dao dao day di do doanh dong du dung duy e em en eo ga gai gam gan gang ganh gau gay ghen ghi ghim gia giam gian giai
giang giao gieo gio gioi go gom gu ha hai ham han hang hao hay he hen heo hi him hinh ho hoa hoai hoan hoang hoe hoi hom hon hong hu hun hung huy huynh hy i ia im in inh kem keo kha khai kham khan khang
khao khay khe khen kheo khi khinh kho khoa khoai khoan khoang khoe khom khu khua khui khung khuya khuynh kia kim kinh ki ky la lai lam lan lang lanh lao lau lay le len leo li lia lim linh lo loa loan
loang loay loe loi lom long lu lua lui lun lung ly ma mai man mang manh mao mau may me men meo mi minh mo moi mon mong mu mua mui mun nam nan nanh nao nay ne nem nen neo nga ngai ngan ngang nganh ngao
ngay nghe nghi nghinh ngo ngoan ngoi ngon ngu nguy nha nhai nham nhan nhang nhanh nhao nhau nhay nhe nhen nheo nhi nho nhoi nhu nhung ni nia ninh no noi non nong nung o oai oan oi om on ong pha phai
phan phang phanh phao phe phi phim pho phoi phong phu phun phung pin qua quai quan quang quanh quay que quen quy qui ra rai ran rang ranh rao rau ray re ren reo ri ria rim rin rinh ro roi rom ron rong ru
run rung sa sai sam san sang sao sau say se sen si sim sin sinh so soi som son song su sui sum sun sung suy ta tai tam tan tang tanh tao tay te tem ten teo tha thai tham than thang thanh thao thau thay
the then theo thi thia thiu tho thoa thoai thoi thon thong thu thua thui thung thuy ti tia tim tin tinh to toa toan toi tom ton tong tra trai tran trang tranh trao trau treo tri trinh tro trong tru trung
truy tu tua tui tung tuy ty u ui um ung uy va vai van vang vanh vay ve ven vi vinh vo voi von vong vu vua vui vung xa xam xanh xao xay xe xem xen xi xin xinh xo xoa xoan xoang xoay xoe xoi xong xu xua xui
xung y""".split())


def _accents(en: str, vi: str, allowed) -> dict | None:
    known = {w.lower() for w in re.findall(r"[^\W\d_]+", en)}
    words = [w for w in re.findall(r"(?<![\w'’-])[^\W\d_]+(?![\w'’-])", vi) if w.lower() not in known and w not in allowed and not (w.isupper() and len(w) > 1)]
    bare = [w for w in words if not VI_CHARS.search(w) and w.lower() not in PLAIN | LOAN and SYLLABLE.fullmatch(w.lower())]
    sure = [w for w in bare if NEVER.fullmatch(w.lower())]
    if any(VI_CHARS.search(w) for w in words):
        return {"type": "missing_accent", **({} if sure else {"severity": "warn"}), "words": (sure or bare)[:5], "why": "có từ thiếu dấu"} if bare else None
    if len(words) >= 3 or bare:  # not one of 14,000 real strings of three words or more had no mark at all; "quay tua nhanh" is an exception
        return {"type": "missing_accent", **({"severity": "warn"} if len(words) < 4 and not bare else {}), "words": (bare or words)[:5], "why": "bản dịch không có dấu tiếng Việt"}
    return None


def check(en: str, vi: str, allowed=frozenset()) -> list[dict]:
    """Findings in the shape core.audit uses. Tokens (<cE660>, ${v1}) must be taken out before."""
    if not en.strip() or not vi.strip():
        return []
    return [x for x in (_numbers(en, vi), _negation(en, vi), _opposite(en, vi), _accents(en, vi, allowed)) if x]
