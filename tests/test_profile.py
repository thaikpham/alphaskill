"""Two settings, voice and tools, make one package fit both a newcomer and the owner of a private data set (profile.py)."""
import asyncio
import json
from pathlib import Path

import pytest

from sony_alpha_viet import cli, lessons, paths, profile, server
from sony_alpha_viet.blog import blog_audit, brand_voice_checker

SKILL = Path(__file__).resolve().parents[1] / "skills" / "sony-alpha-viet"
RIVAL = "Canon R6 Mark II chụp nhanh hơn A7 IV: 40 fps so với 10 fps."


@pytest.fixture()
def home(tmp_path, monkeypatch):
    """A computer without any setting: its config.json does not exist yet."""
    monkeypatch.delenv("SONY_VN_VOICE")
    monkeypatch.delenv("SONY_VN_TOOLS", raising=False)
    monkeypatch.setattr(paths, "CONFIG", tmp_path / "config" / "config.json")
    monkeypatch.setattr(paths, "DATA", tmp_path / "data")
    monkeypatch.setattr(paths, "DATA_SOURCE", "mặc định (dữ liệu mẫu)")
    (tmp_path / "data").mkdir()
    return tmp_path


def test_a_newcomer_gets_the_neutral_voice_and_the_common_tools(home):
    assert profile.voice() == "neutral" and profile.groups() == set() and set(profile.hidden()) == set(profile.GROUPS)


def test_the_owner_of_a_full_data_set_keeps_everything(home, monkeypatch):
    monkeypatch.setattr(paths, "DATA_SOURCE", "config x")
    (paths.DATA / "glossary.json").write_text("[]", encoding="utf-8")
    assert profile.owner() and profile.voice() == "sony" and profile.hidden() == {}
    (paths.DATA / paths.MARKER).write_text("{}", encoding="utf-8")  # a layer over the plugin's sample is anybody's
    assert not profile.owner() and profile.voice() == "neutral"
    monkeypatch.setattr(paths, "DATA", paths.SAMPLE)  # the public server names the sample itself
    assert not profile.owner()


def test_settings_win_over_the_guess_and_the_environment_over_settings(home, monkeypatch):
    profile.save("voice", "sony")
    profile.save("tools", "xls, obsidian")
    assert profile.voice() == "sony" and profile.groups() == {"xls", "obsidian"}
    monkeypatch.setenv("SONY_VN_VOICE", "neutral")
    monkeypatch.setenv("SONY_VN_TOOLS", "all")
    assert profile.voice() == "neutral" and profile.hidden() == {}


def test_a_list_in_the_file_and_a_vault(home):
    paths.CONFIG.parent.mkdir()
    paths.CONFIG.write_text('{"vault": "/x"}', encoding="utf-8")
    assert profile.groups() == {"obsidian"}
    paths.CONFIG.write_text('{"vault": "/x", "tools": ["docs", "unknown"], "voice": "loud"}', encoding="utf-8")
    assert profile.groups() == {"docs"} and profile.voice() == "neutral"
    paths.CONFIG.write_text('{"vault": "/x", "tools": "common"}', encoding="utf-8")
    assert profile.groups() == set()


def test_saving_keeps_the_other_settings_and_never_replaces_a_broken_file(home):
    paths.CONFIG.parent.mkdir()
    paths.CONFIG.write_text('{"data": "/d"}', encoding="utf-8")
    assert profile.save("voice", "sony") == {"data": "/d", "voice": "sony"}
    assert profile.save("voice", "auto") == {"data": "/d"} == json.loads(paths.CONFIG.read_text(encoding="utf-8"))
    for name, value in (("voice", "loud"), ("tools", "everything"), ("data", "/e")):
        with pytest.raises(ValueError):
            profile.save(name, value)
    paths.CONFIG.write_text('{"data": "/d",', encoding="utf-8")
    with pytest.raises(ValueError):
        profile.save("voice", "sony")
    assert paths.CONFIG.read_text(encoding="utf-8") == '{"data": "/d",'


def test_command_line(home, capsys):
    assert cli.main(["config"]) == 0 and "neutral" in capsys.readouterr().out
    assert cli.main(["config", "voice", "sony"]) == 0 and "voice:  sony" in capsys.readouterr().out
    assert cli.main(["config", "voice"]) == 2 and cli.main(["config", "voice", "loud"]) == 2


def test_the_server_shows_what_the_profile_says(home):
    tools = server.mcp._tool_manager._tools
    kept = dict(tools)
    try:
        server.apply_profile()
        assert not {n for names in profile.GROUPS.values() for n in names} & set(tools)
        info = server.data_info()
        assert info["voice"] == "neutral" and "xls_read" in info["hidden_tools"]["xls"] and info["settings_file"] == str(paths.CONFIG)
        size = sum(len(json.dumps({"d": t.description, "i": t.inputSchema, "o": t.outputSchema}, ensure_ascii=False)) for t in asyncio.run(server.mcp.list_tools()))
        assert len(tools) == 35 and size < 18_500  # what every conversation of a newcomer pays
    finally:
        tools.clear()
        tools.update(kept)
        server.HIDDEN.clear()
    assert {n for names in profile.GROUPS.values() for n in names} <= set(tools)  # every name exists


def test_the_skill_stays_short():
    assert len((SKILL / "SKILL.md").read_text(encoding="utf-8")) < 8_500


def test_guidelines_give_the_voice_in_force(sony_voice, monkeypatch):
    assert "KANDO" in server.get_guidelines("voice")
    monkeypatch.setenv("SONY_VN_VOICE", "neutral")
    assert "Giọng trung lập" in server.get_guidelines("voice") and "KANDO" not in server.get_guidelines("voice")


def failed(text, voice):
    return {i["criterion"] for i in brand_voice_checker(text, voice)["items"] if not i["pass"]}


def test_a_true_comparison_is_only_a_fault_in_the_brand_voice():
    assert 39 in failed(RIVAL, "sony") and 38 not in failed(RIVAL, "neutral")
    assert 38 in failed("Canon R6 Mark II chụp nhanh hơn A7 IV.", "neutral") and 38 in failed("Sony A7 IV tốt hơn Canon R6 Mark II.", "neutral")
    assert "bắt buộc" not in blog_audit("# A\n\n" + RIVAL)["verdict_reason"] or "39" not in blog_audit("# A\n\n" + RIVAL)["verdict_reason"]


def test_the_neutral_voice_wants_limits_an_audience_and_no_slogans():
    good = "A7 IV hợp với người chụp cưới. Điểm cần cân nhắc: 4K 60p bị crop.\n\nTóm lại, nếu bạn quay ít thì chọn A7 IV."
    assert failed(good, "neutral") == set() and brand_voice_checker(good, "neutral")["verdict"].startswith("✅")
    assert {36, 37, 39, 40} <= failed("A7 IV là siêu phẩm.\n\nChọn Sony không chỉ chọn máy, mà chọn hành trình tạo KANDO.", "neutral")


@pytest.mark.parametrize("text, hit", [
    ("Sony là nhà sản xuất cảm biến số 1 thế giới.", True), ("A7 IV là máy tốt nhất trong phân khúc.", True),
    ("Đây là chiếc máy đáng mua nhất hiện nay.", True), ("A9 III là máy duy nhất trên thị trường làm được.", True),
    ("Theo Nikkei (https://a.vn/b), Sony dẫn đầu, số 1 thế giới về cảm biến.", False), ("Khẩu độ lớn nhất của ống này là f/1.4.", False),
    ("Không có máy nào tốt nhất trên thị trường.", False), ("Máy nào tốt nhất hiện nay?", False), ("Ít nhất 2 khe thẻ hiện nay là cần.", False)])
def test_superlatives_need_a_source(text, hit):
    from sony_alpha_viet.blog import claims
    assert bool(claims.superlatives(text)) == hit
    if hit:
        assert 16 in blog_audit("# Bài\n\n" + text)["required_failed"]


def test_a_lesson_is_judged_by_the_voice_in_force(monkeypatch):
    text = "Canon R6 II tốt hơn A7 IV khi chụp nhanh."
    assert lessons._doubt(server.store, "blog", text) == ""
    monkeypatch.setenv("SONY_VN_VOICE", "sony")
    assert "39" in lessons._doubt(server.store, "blog", text)
