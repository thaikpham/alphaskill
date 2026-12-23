"""
claims.py - Những câu làm hỏng một bài về Sony dù điểm tổng vẫn cao:
- rivals(a): câu kết luận đối thủ hơn Sony, nhận cả tên máy (A7 IV, R6 II, Z8), không chỉ tên hãng.
- resolutions(a): số megapixel trái với ghi chú "Độ phân giải ảnh tĩnh" trong kho kiến thức.
- testimonials(a): lời kể gán cho một người không tên, không link ("Thợ cưới ở HCM kể: …").
- performance(a): số liệu hiệu quả không nguồn ("chính xác 94%", "nhẹ hơn đối thủ 300g").
- superlatives(a): "số 1", "tốt nhất thị trường", "duy nhất" không nguồn. Bài quảng cáo cần tài liệu hợp pháp chứng minh những chữ này.
- verdicts(a): mọi câu xếp một hãng trên hãng khác mà không có số liệu hay nguồn trong câu (dùng cho giọng trung lập).
Mỗi hàm trả về [(dòng, trích đoạn, lý do)].
"""

import re

from ._doc import SOURCE_WORD_RX, as_article, fold, quote

ROMAN = r"(?:\s?(?:iii|ii|iv|vi|v))?"
SONY = (rf"\b(?:sony|ilce-?\w+|zv-?e?\d+{ROMAN}|a7\s?[rsc]{{0,2}}{ROMAN}\b|a9{ROMAN}|a1(?:\s?ii)?|a6\d{{3}}|a[67]\d{{3}}|fx\d{{1,2}}|alpha\s?\d+)\b")
RIVAL = (r"\b(?:canon|nikon|fuji\w*|panasonic|lumix|leica|olympus|om system|hasselblad|dji|doi thu|(?:cac )?hang khac|"
         rf"eos(?:\s?r\d*)?|r(?:3|5|6|7|8|10|50|100)(?:\s?(?:mark|c)\b)?{ROMAN}|z\s?(?:f|fc|\d{{1,2}}){ROMAN}|x-?(?:t|h|e|s|m)\d+{ROMAN}|x100\w*|gfx\s?\w*|gh\d{ROMAN})\b"
         .replace("{ROMAN}", ROMAN))
BRAND = re.compile(rf"(?P<sony>{SONY})|(?P<rival>{RIVAL})")
GOOD = r"(?:tot|nhanh|net|dep|manh|ben|chinh xac|tien tien|hien dai|xuat sac|muot|on dinh|nhay|ro|sang|trong|dang mua|dang chon|dang tien|hop|phu hop|tin cay|chuyen nghiep|hoan thien|chat luong|noi bat|uu viet|da dung|rong|lau|cao)"
BAD = r"(?:kem|cham|yeu|xau|te|thua|it|ngan|thap)"
MORE = r"hon\b(?!\s*\d)"  # "hơn 200 ống kính" is a count, not a comparison
WIN = re.compile(rf"\b(?:{GOOD}(?:\s+\w+)?\s+{MORE}|{MORE}\s+(?:han|xa)\b|vuot (?:troi|mat|xa|qua)|vuot(?= {BRAND.pattern.replace('?P<sony>', '?:').replace('?P<rival>', '?:')})|an dut|bo xa|dan truoc|danh bai)")
LOSE = re.compile(rf"\b(?:{BAD}(?:\s+\w+)?\s+{MORE}|kem xa|thua(?: xa| kem)?\b|tut hau|lep ve|khong (?:bang|sanh bang|bi kip)\b)")
NOT = re.compile(r"\b(?:khong|chua|chang|dau|kho)\b(?:\s+\w+){0,2}\s*$")
INSTEAD = re.compile(r"\b(?:chon|mua|dung|lay)\b(.{0,60}?)\bthay (?:vi|cho)\b(.{0,60})")
VERSUS = re.compile(r"\b(?:so voi|so sanh voi|canh)\s+(?:\w+\s+){0,3}?$")


ORDERS = {False: {("rival", "sony")}, True: {("rival", "sony"), ("sony", "rival")}}  # (the better one, the other)


def _sentences(a):
    for i, raw in enumerate(a.lines, 1):
        if raw.lstrip().startswith("#"):
            continue
        for s in re.split(r"(?<=[.!?])\s+", raw.strip()):
            if s:
                yield i, s[:3000]  # longer than any sentence: the comparison below looks back from every camera name


def _side(text: str, last: bool = False) -> str:
    """'sony', 'rival' or '' for the first (or last) camera or maker named in text; "so với X" names what is compared against, not the subject."""
    found = [m.lastgroup for m in BRAND.finditer(text) if not (last and VERSUS.search(text[max(0, m.start() - 80):m.start()]))]
    return (found[-1 if last else 0] if found else "") or ""


def _loses(sentence: str, either: bool = False) -> str:
    """The words that put a rival above Sony in one sentence (either=True: or Sony above a rival), or ''. Subject = the last name before the comparison (carried over a comma or "và")."""
    s = fold(sentence).replace("**", "")
    if s.rstrip().endswith("?") or not BRAND.search(s):
        return ""
    for m in INSTEAD.finditer(s):
        if (_side(m.group(1)), _side(m.group(2))) in ORDERS[either] and not NOT.search(s[:m.start()]):
            return m.group(0).strip()
    v = re.search(r"\bso voi\b(.{0,50})", s)
    against = _side(v.group(1)) if v else ""
    subject = ""
    for clause in re.split(r"[,;:|]|\s(?:va|nhung|con|trong khi)\s", s):
        hit = False
        for good, rx in ((True, WIN), (False, LOSE)):
            for m in rx.finditer(clause):
                before, after = clause[:m.start()], clause[m.end():]
                subj = _side(before, last=True) or subject
                obj = _side(after) or against
                if m.group(0).startswith("khong") or not NOT.search(before):
                    if ((subj, obj) if good else (obj, subj)) in ORDERS[either]:
                        return m.group(0)
                subject, hit = subj, True
        if not hit:
            subject = _side(clause, last=True) or subject
    return ""


def rivals(text) -> list[tuple]:
    return [(ln, quote(s), w) for ln, s in _sentences(as_article(text)) if (w := _loses(s))]


# ---------------- megapixels against the knowledge notes ----------------
MP = re.compile(r"(?<!\d)(\d+(?:[.,]\d+)?)\s?(?:mp\b|megapixels?\b|trieu diem anh\b)")
OTHER_SIZE = re.compile(r"aps-?c|\bcrop|super 35|cat (?:anh|khung|cup)|co [ms]\b|kinh ngam|man hinh|pixel shift|ghep")


def known_resolutions(data=None) -> dict:
    """{'a7 iv': 33.0} from the list lines "- 33 MP: [[A7C II]], [[A7 IV]]." of the notes: the trainer edits the note, the check follows."""
    from .. import knowledge

    out: dict = {}
    for n in knowledge.load(data):
        for m in re.finditer(r"^- (\d+(?:,\d+)?) MP: (.+)$", n["body"], re.M):
            for name in re.findall(r"\[\[([^\]|]+)", m.group(2)):
                out[fold(name)] = float(m.group(1).replace(",", "."))
    return out


def _models(text: str, known: dict) -> list[str]:
    """Known models named in folded text, longest name first so that "a7r v" is not read as another model."""
    found, rest = [], text
    for name in sorted(known, key=len, reverse=True):
        rx = r"\b" + re.escape(name).replace(r"\ ", r"\s?") + r"\b"
        if re.search(rx, rest):
            found.append(name)
            rest = re.sub(rx, " ", rest)
    return found if not BRAND.search(re.sub(r"\bsony\b|\balpha\b", " ", rest)) else []  # another camera in the sentence: cannot tell whose figure it is


def _wrong(figures: list[str], models: list[str], known: dict) -> str:
    for f in figures:
        if models and all(abs(float(f.replace(",", ".")) - known[m]) >= 1 for m in models):
            return f"{f} MP, kho kiến thức ghi " + ", ".join(f"{m.upper()} {known[m]:g} MP".replace(".", ",") for m in models)
    return ""


def resolutions(text, known: dict | None = None) -> list[tuple]:
    a = as_article(text)
    known = known_resolutions() if known is None else known
    out = []
    before = (0, "")
    for ln, s in _sentences(a):
        f = fold(s)
        context, before = (before[1] if before[0] == ln else "") + " " + f, (ln, f)
        if s.startswith("|") or OTHER_SIZE.search(context):  # "Chụp ở khổ APS-C thì ảnh nhỏ lại. A7C II còn 14 MP."
            continue
        if why := _wrong(MP.findall(f), _models(f, known), known):
            out.append((ln, quote(s), why))
    for t in a.tables():
        cols = [_models(fold(h), known) for h in t["header"]]
        for i in range(t["line"] + 1, t["line"] + 1 + t["rows"]):
            cells = [c.strip() for c in a.lines[i].strip().strip("|").split("|")]
            if OTHER_SIZE.search(fold(cells[0])):
                continue
            row_model = _models(fold(cells[0]), known)
            for c, m in zip(cells[1:], cols[1:]):
                if not OTHER_SIZE.search(fold(c)) and (why := _wrong(MP.findall(fold(c)), m or row_model, known)):
                    out.append((i + 1, quote(a.lines[i]), why))
    return sorted(out)


# ---------------- words and figures nobody can check ----------------
WHO = r"(?:thợ (?:cưới|ảnh|chụp|quay)|khách(?: hàng)?|nhiếp ảnh gia|photographer|videographer|học viên|người dùng|cô dâu|chú rể|chủ (?:tiệm|studio))"
NAME = r"[A-ZĐÀ-Ỹ][a-zà-ỹđ]+"
TOLD = re.compile(rf"(?i:\b{WHO})(?P<rest>[^.!?\n]{{0,60}}?)\s(?i:kể|chia sẻ|cho biết|tâm sự|nhận xét|nói)(?: lại| thêm)?\s*(?::|rằng\b|[“\"])")
CLAIM = re.compile(r"(?:chinh xac|ty le (?:net|thanh cong|anh net)|hieu qua|thi phan|(?:nhanh|nhe|nho|gon|tot|net|ben) hon)\b[^.!?|]{0,40}?\d+(?:[.,]\d+)?\s?(?:%|phan tram|kg\b|g\b)|\bnhanh hon\b[^.!?|]{0,40}?\d+(?:[.,]\d+)?\s?lan\b")


def _linked(line: str) -> bool:
    return bool(SOURCE_WORD_RX.search(fold(line)))


def testimonials(text) -> list[tuple]:
    out = []
    for ln, raw in enumerate(as_article(text).lines, 1):
        for m in TOLD.finditer(raw):
            named = re.match(rf"\s*,?\s*(?:(?:anh|chị|bạn)\s+)?{NAME}", m.group("rest"))
            if not named and not re.search(r"https?://", raw):
                out.append((ln, quote(raw[m.start():]), "lời kể không rõ của ai"))
    return out


def performance(text) -> list[tuple]:
    return [(ln, quote(s), "số liệu hiệu quả không có nguồn") for ln, s in _sentences(as_article(text)) if CLAIM.search(fold(s)) and not _linked(s)]


PRAISE = r"(?:tot|dep|manh|hien dai|tien tien|chinh xac|nhanh|nhe|nho gon|ben|re|dang mua|dang tien|hoan hao|ban chay|pho bien|uy tin|chat luong|cao cap|an toan)"
FIELD = r"(?:the gioi|toan cau|viet nam|thi truong|phan khuc|tam gia|nganh|hien nay|hien tai|moi thoi dai|trong tam tien)"
SUPERLATIVE = re.compile(rf"\b(?:so (?:1|mot)|hang dau|duy nhat|dau tien|{PRAISE} nhat)\b(?:\s+\w+){{0,4}}?\s+{FIELD}\b")


def superlatives(text) -> list[tuple]:
    out = []
    for ln, s in _sentences(as_article(text)):
        f = fold(s)
        m = SUPERLATIVE.search(f)
        if m and not _linked(s) and not re.search(r"\b(?:khong|chua|chang)\b(?:\s+\w+){0,4}\s*$", f[:m.start()]) and not f.rstrip().endswith("?"):
            out.append((ln, quote(s), f'"{m.group(0)}" không có nguồn chứng minh'))
    return out


def verdicts(text) -> list[tuple]:
    return [(ln, quote(s), w) for ln, s in _sentences(as_article(text)) if (w := _loses(s, either=True)) and not _linked(s) and not re.search(r"\d+(?:[.,]\d+)?\s?(?:fps|mp|g|gam|kg|mm|stop|diem|anh|hinh|phut|%|x|m|trieu|p)\b", fold(s))]


def problems(text) -> list[tuple]:
    """Everything above in one list, for a report that does not go through blog_audit."""
    from .. import profile
    a = as_article(text)
    above = [(ln, q, f"đặt đối thủ trên Sony ({w})") for ln, q, w in rivals(a)] if profile.voice() == "sony" else []
    return sorted(above + superlatives(a) + resolutions(a) + testimonials(a) + performance(a))
