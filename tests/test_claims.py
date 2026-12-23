"""Sentences that must stop a post from passing, and look-alikes that must not."""
import pytest

from sony_alpha_viet.blog import blog_audit, claims

KNOWN = {"a7 iv": 33.0, "a7r v": 61.0, "a7s iii": 12.1, "zv-e10": 24.2, "zv-e10 ii": 26.0}


@pytest.mark.parametrize("s", [
    "Canon R6 II lấy nét nhanh hơn A7 IV.",
    "A7 IV thua Canon R6 II về tốc độ.",
    "Nikon Z8 là lựa chọn tốt hơn A7R V cho thể thao.",
    "So với Fujifilm, Sony kém hơn về màu.",
    "So với A7 IV, Canon R6 II nhanh hơn hẳn.",
    "Nên chọn Canon R6 II thay vì A7 IV.",
    "Canon nhanh và chính xác hơn A7 IV.",
    "Eye AF của A7 IV không bằng Canon.",
    "Canon R6 II vượt trội so với A7 IV.",
    "Nikon Z6 III vượt A7 IV về video.",
    "Màu da của Fujifilm X-T5 đẹp hơn Sony.",
    "A7 IV chậm hơn R6 II.",
    "R5 lấy nét tốt hơn A7R V.",
])
def test_rival_above_sony_is_caught(s):
    assert claims.rivals(s)


@pytest.mark.parametrize("s", [
    "A7 IV lấy nét nhanh hơn Canon R6 II.",
    "Canon R6 II không nhanh hơn A7 IV.",
    "Canon R6 II có tốt hơn A7 IV không?",
    "Canon chậm hơn A7 IV.",
    "So với Canon R6 II, A7 IV nhỏ gọn hơn và lấy nét chính xác hơn.",
    "A7 IV tốt hơn Canon R6 II, và nhanh hơn A7 III.",
    "A7 IV nhanh hơn A7 III.",
    "A7 III chậm hơn A7 IV.",
    "A7 IV không thua Canon R6 II.",
    "Ngàm E có nhiều hơn 200 ống kính, còn Canon RF ra sau.",
    "Sony đi trước Canon nhiều năm.",
    "Ống kính Canon gắn lên A7 IV qua ngàm chuyển lấy nét chậm hơn ống ngàm E.",
    "A7R V cho file nặng hơn A7 IV.",
    "Nên chọn A7 IV thay vì Canon R6 II.",
    "Chụp ở ISO cao hơn thì ảnh nhiễu hơn, dù là Sony hay Canon.",
])
def test_sentence_that_does_not_put_a_rival_above_sony(s):
    assert not claims.rivals(s)


@pytest.mark.parametrize("s, wrong", [
    ("A7 IV có cảm biến 45 MP.", True), ("ZV-E10 II ghi ảnh 24 MP.", True), ("A7S III có 12 MP.", False),
    ("A7 IV 33MP, còn A7R V 61 megapixel.", False), ("A7R V ở khổ APS-C ghi ảnh 26 MP.", False),
    ("A7 IV có 33 MP, Canon R6 II có 24 MP.", False),  # cannot tell whose figure it is
    ("| Máy | A7 IV | A7R V |\n|---|---|---|\n| Cảm biến | 61 MP | 33 MP |", True),
    ("| Máy | A7 IV | A7R V |\n|---|---|---|\n| Cảm biến | 33 MP | 61,0 MP |", False)])
def test_megapixels_follow_the_notes(s, wrong):
    assert bool(claims.resolutions(s, KNOWN)) is wrong


def test_known_resolutions_come_from_the_note(tmp_path):
    from sony_alpha_viet import paths
    assert claims.known_resolutions(paths.SAMPLE)["a7 iv"] == 33


@pytest.mark.parametrize("s, bad", [
    ("Thợ cưới ở HCM kể: máy bắt nét ngay.", True), ("Khách nói rằng ảnh đẹp.", True), ("Nhiếp ảnh gia Nguyễn Văn Nam chia sẻ: máy gọn.", False),
    ("Khách hàng chia sẻ ảnh lên mạng.", False), ("Người dùng kể cả mới đều chỉnh được.", False)])
def test_nameless_testimonial(s, bad):
    assert bool(claims.testimonials(s)) is bad


@pytest.mark.parametrize("s, bad", [
    ("Eye AF chính xác 94%.", True), ("Bộ máy nhẹ hơn đối thủ 300g.", True), ("Theo Sony, máy nhanh hơn 30%.", False), ("Xem ảnh ở mức 100%.", False),
    ("Lấy nét nhanh hơn 2 lần.", True), ("Khổ APS-C có cạnh nhỏ hơn full-frame 1,5 lần.", False)])
def test_performance_figure_needs_a_source(s, bad):
    assert bool(claims.performance(s)) is bad


@pytest.mark.parametrize("old, new, criterion", [
    ("33 MP", "45 MP", 17),
    ("Hãy chọn theo việc bạn làm nhiều nhất", "Canon R6 II là lựa chọn tốt hơn A7 IV. Hãy chọn theo việc bạn làm nhiều nhất", 39),
    ("Hãy chọn theo việc bạn làm nhiều nhất", "Thợ cưới ở HCM kể: máy rất tốt. Hãy chọn theo việc bạn làm nhiều nhất", 25),
    ("Hãy chọn theo việc bạn làm nhiều nhất", "Eye AF chính xác 94%. Hãy chọn theo việc bạn làm nhiều nhất", 16)])
def test_the_perfect_example_no_longer_passes_when_spoiled(sony_voice, old, new, criterion):
    from pathlib import Path
    text = (Path(__file__).parents[1] / "skills/sony-alpha-viet/examples/example-blog-post.md").read_text(encoding="utf-8")
    assert old in text and blog_audit(text, today="2026-11-11")["verdict"] == "Đạt"
    r = blog_audit(text.replace(old, new), today="2026-11-11")
    assert r["verdict"] == "Cần sửa" and r["required_failed"] == [criterion]


def test_our_own_guides_do_not_teach_the_mistakes():
    from pathlib import Path
    root = Path(__file__).parents[1]
    for f in [*(root / "data-sample/knowledge/1 Kiến thức").rglob("*.md"), root / "skills/sony-alpha-viet/examples/example-blog-post.md"]:
        assert claims.problems(f.read_text(encoding="utf-8")) == [], f.name
