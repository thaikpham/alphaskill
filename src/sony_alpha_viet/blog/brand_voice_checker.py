"""
brand_voice_checker.py - Chấm 5 tiêu chí giọng viết (36-40) trong seo-aio-checklist.md, theo giọng đang dùng (profile.voice()):
"neutral" là người tư vấn công bằng (NEUTRAL), "sony" là giọng thương hiệu của references/sony-core-principles.md (SONY).
Máy chỉ kiểm từ khóa, cặp so sánh và vị trí câu; đúng/sai nội dung vẫn cần người đọc.
Mọi check nhận markdown (str) hoặc Article (xem _doc.py).

Cách dùng:
  brand_voice_checker(text) -> dict (brand_score, verdict, passed, items, table)
"""

import re

from . import claims
from ._doc import as_article, band, finding, fold, quote

# 36-38: hai vế phải nằm trong CÙNG một câu, không chấm theo từ khóa rời.
SENSOR_RX = r"sensor|cam bien|exmor"
SENSOR_CLAIM_RX = r"\bsony\b.*(?:tu phat trien|tu san xuat|so 1|so mot|hang dau|lon nhat|thi phan|50\s*%)|(?:tu phat trien|tu san xuat|so 1|so mot|hang dau|lon nhat|thi phan|50\s*%).*\bsony\b"
NGAM_RX = r"ngam e\b|e-mount"
NGAM_CLAIM_RX = r"nho gon|200|mot ngam|1 ngam|he sinh thai|18\s*mm|dung chung|chung ngam"
KANDO_RX = r"kando|can bang(?!\s+(?:trang|sang|mau))"
KANDO_CLAIM_RX = r"kando|triet ly|sony|diem ngot|tinh toan|giua"
WEAK_RX = (r"\bbi crop\b|\bcrop\s*\d[\d.,]*\s*x\s+khi\b|\bnang hon\b|\bdat (?:hon|tien|do)\b|\bgia dat\b"
           r"|\bnong\b|\bhan che\b|\bnhuoc diem\b")
SOLUTION_RX = r"e-mount|ngam e|giai phap|(?:lua chon|chon)[^.!?]{0,60}?trong[^.!?]{0,30}?\bhe\b"
CLOSE_RX = r"chon sony|kando"


def _presence(a, criterion: int, name: str, pattern: str, missing: str, fix: str, claim: str = "") -> dict:
    for ln, raw in a.grep(pattern):
        for sent in re.split(r"(?<=[.!?])\s+", raw):
            f = fold(sent)
            if re.search(pattern, f) and (not claim or re.search(claim, f)):
                return finding(criterion, name, True, f"Dòng {ln}: {quote(sent, 100)}")
    return finding(criterion, name, False, missing, fix)


def check_sensor(text) -> dict:
    """Criterion 36: có câu nêu sensor Sony (Exmor, cảm biến Sony, hoặc số 1 thế giới)."""
    return _presence(as_article(text), 36, "Sensor Sony số 1 TG", SENSOR_RX,
                     "Chưa có câu gắn cảm biến với Sony (tự phát triển hoặc vị thế dẫn đầu)",
                     "Thêm một câu trong ngữ cảnh bài: cảm biến do Sony tự phát triển, hoặc vị thế nhà sản xuất cảm biến của Sony kèm nguồn.",
                     SENSOR_CLAIM_RX)


def check_ngam_e(text) -> dict:
    """Criterion 37: có câu nêu ngàm E nhỏ gọn hoặc hơn 200 ống kính."""
    return _presence(as_article(text), 37, "Ngàm E nhỏ gọn >200 lens", NGAM_RX,
                     "Chưa có câu nêu lợi ích ngàm E (nhỏ gọn, dùng chung ống kính, hơn 200 ống kính)",
                     "Thêm một câu nêu lợi ích ngàm E cho người đọc: nhỏ gọn, dùng chung ống kính giữa các thân máy, hơn 200 ống kính.",
                     NGAM_CLAIM_RX)


def check_kando(text) -> dict:
    """Criterion 38: có KANDO, cân bằng hoặc trải nghiệm. 'Cân bằng trắng' (white balance) không tính."""
    return _presence(as_article(text), 38, "KANDO / cân bằng / trải nghiệm", KANDO_RX,
                     "Chưa có câu nêu KANDO hoặc triết lý cân bằng (cân bằng trắng không tính)",
                     "Thêm một câu nêu triết lý cân bằng của Sony hoặc KANDO gắn với nội dung bài.",
                     KANDO_CLAIM_RX)


def check_no_competitor_win(text) -> dict:
    """
    Criterion 39: fail khi kết luận đối thủ tốt hơn Sony hoặc Sony kém hơn đối thủ.
    Điểm yếu Sony (crop, nặng hơn, đắt hơn...) không có giải pháp E-mount trong cùng đoạn hoặc câu kế tiếp: người duyệt.
    """
    a = as_article(text)
    name = "Không kết luận đối thủ tốt hơn Sony"
    comp = [(ln, q) for ln, q, _ in claims.rivals(a)]
    weak = []
    for blk in a.blocks():
        joined = fold(" ".join(raw for _, raw in blk))
        if re.search(WEAK_RX, joined) and not re.search(SOLUTION_RX, joined):
            ln, raw = next(((ln, raw) for ln, raw in blk if re.search(WEAK_RX, fold(raw))), blk[0])
            weak.append((ln, quote(raw)))
    if comp:
        return finding(39, name, False, f"Vi phạm: dòng {comp[0][0]} kết luận đối thủ hơn Sony",
                       "Bỏ kết luận đó; nêu Sony phù hợp với nhu cầu nào, hoặc giải pháp trong hệ E-mount", comp)
    if weak:
        return finding(39, name, False,
                       f"Cần người duyệt: dòng {weak[0][0]} nêu điểm hạn chế của Sony, chưa thấy giải pháp E-mount "
                       "trong cùng đoạn hoặc câu kế tiếp",
                       "Nếu đây là điểm yếu, thêm bối cảnh và giải pháp trong hệ E-mount ngay trong đoạn, "
                       "ví dụ: 'Cần không crop, chọn A7S III trong cùng hệ E-mount'", weak, manual=True)
    return finding(39, name, True, "Không có kết luận đối thủ hơn Sony; điểm yếu (nếu có) đi kèm giải pháp E-mount")


def check_closing(text) -> dict:
    """Criterion 40: kết bài (500 ký tự cuối) có 'Chọn Sony...' hoặc KANDO."""
    a = as_article(text)
    name = "Kết bài có thông điệp Sony"
    tail = fold(a.prose)[-500:]
    if re.search(CLOSE_RX, tail):
        return finding(40, name, True, "Kết bài có 'Chọn Sony' hoặc KANDO")
    return finding(40, name, False, "Kết bài thiếu 'Chọn Sony' hoặc KANDO",
                   "Kết thúc: 'Chọn Sony không chỉ chọn máy, mà chọn hệ sinh thái E-mount nhỏ gọn, "
                   "triết lý cân bằng, và hành trình tạo KANDO.'")


# ---------------- giọng trung lập ----------------
LIMIT_RX = WEAK_RX + (r"|\bdiem (?:tru|yeu|can can nhac|can luu y)\b|\bcan can nhac\b|\bcan luu y\b|\bdanh doi\b|\bkhong (?:hop|phu hop|co|ho tro)\b|\bchua (?:co|ho tro|hop)\b"
                      r"|\bbat tien\b|\bthiet thoi\b|\bhoi (?:nang|to|cham|nho)\b|\bcrop\b")
FOR_WHOM_RX = r"\b(?:phu hop|hop) (?:voi|cho|hon)\b|\bdanh cho\b|\bneu ban\b|\bnen (?:chon|mua|dung)\b|\bkhong can\b|\bai nen\b"
HYPE_RX = (r"\bsieu pham\b|\bcuc pham\b|\bdinh cao\b|\bdang cap\b|\bhoan hao\b|\bvo doi\b|\bbat bai\b|\bhuy diet\b|\bkhong the bo lo\b|\bdung bo lo\b|\bnhat dinh phai mua\b"
           r"|\bthan thanh\b|\bkhong co doi thu\b|\bchon sony khong chi\b|\bnhanh tay\b|\bdat (?:mua|hang) ngay\b")


def check_limits(text) -> dict:
    return _presence(as_article(text), 36, "Nêu cả điểm cần cân nhắc", LIMIT_RX, "Chưa có câu nào nêu điểm hạn chế hoặc điều cần cân nhắc",
                     "Thêm ít nhất một hạn chế thật của sản phẩm hay cách làm, kèm cách xử lý nếu có.")


def check_for_whom(text) -> dict:
    return _presence(as_article(text), 37, "Nói rõ hợp với ai", FOR_WHOM_RX, "Chưa nói sản phẩm hay cách làm này hợp với ai",
                     "Thêm một câu: hợp với ai, ai không cần.")


def check_fair_comparison(text) -> dict:
    hits = claims.verdicts(text)
    return finding(38, "So sánh giữa các hãng có căn cứ", not hits, f"Dòng {hits[0][0]}: xếp hãng này trên hãng kia mà không kèm số liệu hay nguồn" if hits else "Không có câu xếp hạng thiếu căn cứ",
                   "Thêm số liệu hoặc nguồn trong câu, hoặc nói rõ hơn ở điểm nào và với ai. Bài dùng để quảng cáo thì hỏi người phụ trách pháp lý: Luật Quảng cáo có quy định riêng về quảng cáo so sánh.",
                   [(ln, q) for ln, q, _ in hits], manual=bool(hits))


def check_no_hype(text) -> dict:
    a = as_article(text)
    hits = [(ln, quote(raw)) for ln, raw in a.grep(HYPE_RX)]
    return finding(39, "Không nói quá", not hits, f"Dòng {hits[0][0]}: lời khen không kiểm được" if hits else "Không có lời khen quá mức",
                   "Thay lời khen bằng điều người đọc kiểm được: con số, tình huống, ảnh chụp.", hits)


def check_plain_closing(text) -> dict:
    tail = fold(as_article(text).prose)[-500:]
    ok = bool(re.search(FOR_WHOM_RX + r"|\btom lai\b|\bket luan\b|\bchon\b|\bbat dau\b|\bthu\b", tail)) and not re.search(HYPE_RX, tail)
    return finding(40, "Kết bài giúp người đọc quyết định", ok, "Kết bài có lời khuyên cụ thể" if ok else "Kết bài chưa có lời khuyên cụ thể, hoặc kết bằng khẩu hiệu",
                   "Kết bằng một câu người đọc dùng được: chọn gì trong trường hợp nào, hoặc bước tiếp theo.")


SONY = (check_sensor, check_ngam_e, check_kando, check_no_competitor_win, check_closing)
NEUTRAL = (check_limits, check_for_whom, check_fair_comparison, check_no_hype, check_plain_closing)
NEUTRAL_NAMES = {36: "Nêu cả điểm cần cân nhắc", 37: "Nói rõ hợp với ai", 38: "So sánh giữa các hãng có căn cứ", 39: "Không nói quá", 40: "Kết bài giúp người đọc quyết định"}


def brand_voice_checker(text, voice: str = "") -> dict:
    """
    Tool MCP: brand_voice_checker
    Input: text (markdown bài viết); voice: neutral | sony, trống = giọng đang dùng
    Output: brand_score (0-100, bước 20, mục cần người duyệt không tính mẫu số), verdict
            (không ghi "Chuẩn Sony" khi còn mục manual), passed, items, table
    """
    from .. import profile
    a = as_article(text)
    voice = voice or profile.voice()
    items = [check(a) for check in (SONY if voice == "sony" else NEUTRAL)]
    manual = [r for r in items if r.get("manual")]
    checked = [r for r in items if r["pass"] or not r.get("manual")]
    passed = sum(1 for r in checked if r["pass"])
    score = int(passed / len(checked) * 100) if checked else 0
    if score == 100 and not manual:
        verdict = "✅ Chuẩn Sony - Tự hào tiên phong" if voice == "sony" else "✅ Công bằng, rõ ràng"
    elif score == 100:
        verdict = f"{band(score)} - Còn {len(manual)} mục cần người duyệt"
    else:
        verdict = f"{band(score)} - Thiếu {len(checked) - passed} yếu tố giọng viết"
    table = [
        {
            "Mục": f"{r['criterion']} {r['item']}",
            "Kết quả": "✅" if r["pass"] else ("⚠" if r.get("manual") else "❌"),
            "Bằng chứng": r["evidence"],
            "Cách sửa": r["fix"],
        }
        for r in items
    ]
    return {"voice": voice, "brand_score": score, "verdict": verdict, "passed": f"{passed}/{len(checked)}",
            "items": items, "table": table}
